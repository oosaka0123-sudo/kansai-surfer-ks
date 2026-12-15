"""Offline checks for the Kansai local blog. No network, no secrets: python3 -E test_local_blog.py"""
from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import image  # noqa: E402
import localblog as lb  # noqa: E402
import publish  # noqa: E402

CFG = lb.load_config()
FAILS = []


def ok(cond, msg):
    if not cond:
        FAILS.append(msg)


def sample(date="2026-12-12", slug="kada-awashima-shrine-visit", area="isonoura", category="culture", **extra):
    para = "加太の淡嶋神社は人形供養で知られ、境内には全国から納められた人形が並んでいると和歌山市の観光案内で紹介されています。"
    post = {
        "schema_version": lb.POST_SCHEMA, "date": date, "slug": slug, "area": area, "category": category,
        "title": "加太・淡嶋神社へ、海上がりに寄る冬の参拝",
        "description": "和歌山市加太の淡嶋神社について、行き方や見どころを和歌山市の観光案内からまとめました。磯ノ浦から車ですぐです。",
        "lead": "磯ノ浦から車ですぐの加太には、海に面した淡嶋神社があります。公式の観光案内で確かめた内容をまとめます。",
        "facts": [{"label": "場所", "value": "和歌山市加太"}],
        "sections": [
            {"heading": "境内までの道", "paragraphs": [para * 3, para * 2]},
            {"heading": "回り方のこつ", "paragraphs": [para * 3, para * 2]},
        ],
        "sources": [{"title": "和歌山市観光協会", "publisher": "和歌山市観光協会", "url": "https://example.jp/kada",
                     "checked": date}],
        "art": {"scene": "sunset"},
    }
    post.update(extra)
    post["_id"] = f'{post["date"]}-{post["slug"]}'
    return post


def write_posts(folder: Path, *posts):
    folder.mkdir(parents=True, exist_ok=True)
    for p in posts:
        doc = {k: v for k, v in p.items() if k != "_id"}
        (folder / f'{p["_id"]}.json').write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


def test_config():
    ok(set(CFG["rotation"]) == set(CFG["areas"]) - {"kansai"}, "rotation should cover every area except the whole-Kansai one")
    ok(CFG["site"] == "https://kansai.rss7.net" and CFG["content_branch"] == "kansai-local-blog", "Kansai site and its own content branch")
    ok(len(CFG["weekday_categories"]) == 7, "seven weekday categories")
    ok(CFG["publish_hour_jst"] == 12, "publish hour is noon JST")


def test_validate():
    good = sample()
    ok(lb.validate_post(good, CFG) == [], "sample post should be valid: " + "; ".join(lb.validate_post(good, CFG)))
    bad = sample(title="詳しくは https://example.jp を見て")
    ok(any("no links" in e for e in lb.validate_post(bad, CFG)), "URL in a title must be refused")
    bad = sample(description="<b>太字</b>" + "あ" * 50)
    ok(any("no links" in e for e in lb.validate_post(bad, CFG)), "HTML in text must be refused")
    bad = sample(sources=[{"title": "x", "publisher": "y", "url": "http://example.jp", "checked": "2026-12-12"}])
    ok(any("https" in e for e in lb.validate_post(bad, CFG)), "plain http source must be refused")
    bad = sample(sources=[])
    ok(any("sources" in e for e in lb.validate_post(bad, CFG)), "a post needs a source")
    bad = sample(area="okinawa")
    ok(any("area" in e for e in lb.validate_post(bad, CFG)), "unknown area must be refused")
    bad = sample(area="kizakihama")
    ok(any("area" in e for e in lb.validate_post(bad, CFG)), "a Kyushu area must be refused")
    bad = sample(sections=[{"heading": "短い", "paragraphs": ["あ" * 30]}, {"heading": "短い", "paragraphs": ["い" * 30]}])
    ok(any("together" in e for e in lb.validate_post(bad, CFG)), "too short a post must be refused")
    bad = sample()
    bad["_id"] = "2026-12-12-other-name"
    ok(any("file name" in e for e in lb.validate_post(bad, CFG)), "file name must match date and slug")
    src = sample()["sources"][0] | {"checked": "2026-12-01"}
    ok(any("checked" in e for e in lb.validate_post(sample(sources=[src]), CFG)), "old source check date must be refused")


def test_new_post_rules():
    a = sample(date="2026-12-10", slug="first-post")
    b = sample(date="2026-12-12", slug="second-post")
    posts = {a["_id"]: a, b["_id"]: b}
    os.environ["KLB_NOW"] = "2026-12-12T09:00:00+09:00"
    errs = lb.validate_new(b, posts, CFG)
    ok(any("title" in e for e in errs) and any("source used" in e for e in errs), "repeated title and source within 45 days must be refused")
    c = sample(date="2026-12-12", slug="third-post", title="別の題名で書いた加太の記事です",
               sources=[{"title": "t", "publisher": "p", "url": "https://example.jp/other", "checked": "2026-12-12"}])
    posts[c["_id"]] = c
    ok(any("one post a day" in e for e in lb.validate_new(c, posts, CFG)), "two posts on one day must be refused")
    os.environ.pop("KLB_NOW")


def test_plan():
    today = dt.date(2026, 12, 12)
    p = lb.plan({}, CFG, today)
    ok(p["first_choice"]["area"] in CFG["rotation"], "plan picks an area")
    ok(p["first_choice"]["category"] == CFG["weekday_categories"][str(today.isoweekday())], "plan follows the weekday category")
    used = {}
    for i, area in enumerate(CFG["rotation"][:-1]):
        d = (today - dt.timedelta(days=len(CFG["rotation"]) - i)).isoformat()
        s = sample(date=d, slug=f"p{i}", area=area)
        used[s["_id"]] = s
    left = CFG["rotation"][-1]
    pick = lb.plan(used, CFG, today)["first_choice"]["area"]
    ok(pick == left or CFG["areas"][pick]["region"] != CFG["areas"][left]["region"] and pick in CFG["rotation"],
       "plan picks an area not used for the longest")
    # 地域タグが偏らない: 和歌山（磯ノ浦）を書いた翌日は、別の和歌山の地域（南紀）より、まだ書いていないタグを先に選ぶ。
    s = sample(date=(today - dt.timedelta(days=1)).isoformat(), slug="wk", area="isonoura")
    p = lb.plan({s["_id"]: s}, CFG, today)
    ok(p["first_choice"]["region"] != "和歌山", "the day after a Wakayama post another tag comes first")
    ok(p["area_fallback_order"][-1] in ("isonoura", "nanki"), "the tag used yesterday goes to the back")
    # 1周すると、どのタグもちょうど1回ずつ選ばれる。
    posts, seen = {}, []
    for i in range(len(CFG["regions"]) - 1):
        d = today + dt.timedelta(days=i)
        area = lb.plan(posts, CFG, d)["first_choice"]["area"]
        seen.append(CFG["areas"][area]["region"])
        s = sample(date=d.isoformat(), slug=f"r{i}", area=area)
        posts[s["_id"]] = s
    ok(sorted(seen) == sorted(r for r in CFG["regions"] if r != "関西"), "one round visits every tag once: " + ",".join(seen))


def test_menu_areas():
    """サイトのメニューの全エリア（北陸・四万十・島根も）が地域タグと地域に入っている。"""
    for tag in ("大阪", "京都", "兵庫", "奈良", "滋賀", "和歌山", "三重", "四国", "四万十", "東海", "日本海", "北陸", "島根"):
        ok(tag in CFG["regions"] and any(a["region"] == tag for a in CFG["areas"].values()), "tag with an area: " + tag)
    for spot in ("ukibuchi", "irino", "futami", "hirano", "oki", "shimane-koura", "shimane-otsuka",
                 "hokuriku-mikuni-itsuki", "hokuriku-ohama"):
        ok(any(spot in a["spots"] for a in CFG["areas"].values()), "menu spot belongs to an area: " + spot)
    for key in CFG["areas"]:
        ok(key in image.SCENES, "image scene for " + key)
    p = sample(date="2026-12-12", slug="shimanto-test", area="shimanto")
    out = build([p], "2026-12-12T12:00:00+09:00")
    page = out[f'local-blog/{p["_id"]}/index.html'].decode()
    ok('href="/local-blog/?region=shimanto">#四万十</a>' in page, "post page shows its tag")
    ok('href="/ukibuchi.html"' in page and "ukibuchi_guide" not in page, "links to Shimanto forecast pages without a missing guide")
    idx = out["local-blog/index.html"].decode()
    for tag in ("北陸", "四万十", "島根"):
        ok(f'>#{tag}</a>' in idx, "list has a filter for " + tag)


def build(posts, now, images=None):
    return lb.build({p["_id"]: p for p in posts}, CFG, images or {}, now=dt.datetime.fromisoformat(now), log=lambda m: None)


def test_build_gate_and_output():
    p = sample()
    head, foot = lb.site_shell()
    before = build([p], "2026-12-12T11:59:00+09:00")
    ok(f'local-blog/{p["_id"]}/index.html' not in before, "a post must stay hidden before noon JST")
    after = build([p], "2026-12-12T12:00:00+09:00")
    ok(f'local-blog/{p["_id"]}/index.html' in after and f'local-blog/{p["_id"]}/art.svg' in after, "post page and SVG after noon")
    ok(after == build([p], "2026-12-12T12:00:00+09:00"), "build must be deterministic")
    for path, raw in after.items():
        if path.endswith(".html"):
            text = raw.decode()
            ok(text.count('content="noindex,follow"') == 1, "generated pages stay out of search for now: " + path)
            ok(text.count('data-ks-local-blog-link') == 1 and text.count('data-ks-local-blog-legal') == 1, "menu and footer link: " + path)
            # The site's shared shell: header, mobile menu and footer from rider/common.php, and the site colours.
            ok(head in text and foot in text, "the production shared header and footer are on the page: " + path)
            ok(text.count('<header class="top-bar">') == 1 and text.count("<footer>") == 1, "one shared header and footer: " + path)
            ok('href="/nami_common.css?v=1018"' in text and 'class="klb-body"' in text, "site stylesheet and colours: " + path)
            ok("#fff;" not in text and "background:#fff" not in text and "background:white" not in text, "no white page: " + path)
    idx = json.loads(after["local-blog/posts.json"])
    ok(idx["schema"] == lb.INDEX_SCHEMA and idx["posts"][0]["region_slug"] == "wakayama", "posts.json lists the post with its region")
    page = after["local-blog/index.html"].decode()
    for region, slug in CFG["regions"].items():
        if region != "関西":
            ok(f'?region={slug}"' in page, "region button for " + region)
    ok(f'data-ids="{p["_id"]}"' in page, "list records the ids it shows, for the freshness check")
    post_page = after[f'local-blog/{p["_id"]}/index.html'].decode()
    ok('href="/isonoura.html"' in post_page and 'href="/isonoura_guide.html"' in post_page, "post links to its spot and guide pages")
    svg = after[f'local-blog/{p["_id"]}/art.svg']
    ok(svg.startswith(b"<svg") and b"<script" not in svg, "SVG is a plain drawing")
    blocked = dict(CFG, blocked_slugs=[p["slug"]])
    out = lb.build({p["_id"]: p}, blocked, {}, now=dt.datetime.fromisoformat("2026-12-13T12:00:00+09:00"), log=lambda m: None)
    ok(f'local-blog/{p["_id"]}/index.html' not in out, "blocked slugs are not built")


def test_escaping():
    p = sample(title="加太の&quot;祭り&quot;と“夜”の灯り")
    page = build([p], "2026-12-12T12:00:00+09:00")[f'local-blog/{p["_id"]}/index.html'].decode()
    ok("&amp;quot;" in page, "text is escaped")


def test_every_area_svg():
    for area in CFG["areas"]:
        for cat in CFG["categories"]:
            svg = lb.art_svg(sample(area=area, category=cat), CFG)
            ok(svg.count("<svg") == 1 and svg.endswith("</svg>"), f"SVG for {area}/{cat}")


def test_shell_comes_from_production_source():
    head, foot = lb.site_shell()
    src = (lb.HERE.parent / "rider" / "common.php").read_text(encoding="utf-8")
    ok(head.replace("\n  " + lb.MENU_LINK, "") in src, "header is the shared shell plus one link")
    ok(foot.replace("\n    " + lb.FOOTER_LINK, "") in src, "footer is the shared shell plus one link")
    ok(head.index(lb.MENU_ANCHOR) < head.index(lb.MENU_LINK), "menu link sits after the blog link")
    ok("<?" not in head + foot, "no PHP in the static pages")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "common.php"
        f.write_text(src.replace(lb.MENU_ANCHOR, ""), encoding="utf-8")
        try:
            lb.site_shell(f)
            ok(False, "a changed shell must stop the build rather than guess")
        except ValueError:
            pass


def live_site(files, extra=None):
    """A fake HTTPS reader: every same-site reference exists, plus the given paths."""
    known = {p: b"x" for p in publish.site_refs(files)}
    known.update(extra or {})
    return lambda path, allow_missing=False: known.get(path)


class FakeRemote:
    def __init__(self, live):
        self.live, self.writes = live, []

    def store(self, path, data):
        publish.safe_path(path)
        self.writes.append(path)
        self.live[path] = data


def test_publish_flow():
    files = build([sample()], "2026-12-12T12:00:00+09:00")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        for rel, data in files.items():
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            (out / rel).write_bytes(data)
        refs = publish.site_refs(files)
        ok({"nami_common.css", "img/logo-ks-white.png", "isonoura.html", "isonoura_guide.html", "blog/index.php"} <= refs,
           "the check covers the shared stylesheet, logo and linked pages: " + ", ".join(sorted(refs)[:8]))
        ok(not any(r.startswith("local-blog/") for r in refs), "blog files come with the upload")
        live = {p: b"x" for p in refs}
        fetch = lambda path, allow_missing=False: live.get(path)
        remote = FakeRemote(live)
        ok(publish.run("publish", out, lambda: remote, fetch, lambda s: None) == 0, "first publish works")
        ok(set(remote.writes) == set(files) and remote.writes[-1] == "local-blog/index.html", "all blog files written, the list last")
        again = FakeRemote(live)
        ok(publish.run("publish", out, lambda: again, fetch, lambda s: None) == 0 and again.writes == [], "nothing written when live matches")
        live.pop("nami_common.css")
        try:
            publish.run("publish", out, lambda: FakeRemote(live), fetch, lambda s: None)
            ok(False, "a missing site stylesheet must stop publishing")
        except publish.Stop:
            pass
        live["nami_common.css"] = b"x"
        live["local-blog/index.html"] = b"<html>something else</html>"
        try:
            publish.run("publish", out, lambda: FakeRemote(live), fetch, lambda s: None)
            ok(False, "something else already at /local-blog/ must stop publishing")
        except publish.Stop:
            pass
    for bad in ("index.html", "blog/index.php", "local-blog/../index.html", "daily/index.html", "isonoura.html"):
        try:
            publish.safe_path(bad)
            ok(False, "write outside local-blog must be refused: " + bad)
        except publish.Stop:
            pass


def fake_png(w=1600, h=900):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20, 90, 140)).save(buf, "PNG")
    return buf.getvalue()


def answer(png):
    return json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": base64.b64encode(png).decode()}}]}}]}).encode()


def test_image_rules():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("SKIP image tests: Pillow is not installed")
        return
    p = sample()
    posts = {p["_id"]: p}
    with tempfile.TemporaryDirectory() as tmp:
        images = Path(tmp)
        pid, _ = image.reserve(posts, images, p["date"])
        ok(pid == p["_id"], "reserve today's post")
        ok(image.reserve(posts, images, p["date"])[0] == "", "only one reservation a day")
        calls = []

        def call(body):
            calls.append(json.loads(body))
            return 200, answer(fake_png())
        ok(image.generate(posts, pid, images, p["date"], call, lambda s: None, fake_png(1200, 675)) == "ok", "200 answer gives an image")
        ok(len(calls) == 1 and calls[0]["service_tier"] == "flex" and len(calls[0]["contents"][0]["parts"]) == 2, "one Flex call with the input picture")
        ok("no people" in calls[0]["contents"][0]["parts"][0]["text"], "prompt forbids people")
        ok(image.valid_file(images / f"{pid}.webp"), "saved WebP is valid")
        ok(image.generate(posts, pid, images, p["date"], call, lambda s: None) .startswith("failed: no fresh"), "no second paid call the same day")
        ok(len(calls) == 1, "still one call")
        ledger = json.loads((images / "ledger.json").read_text())
        ok(ledger[p["date"]]["status"] == "ok" and ledger[p["date"]]["model"] == "gemini-2.5-flash-image", "ledger records the result")
        built = lb.build(posts, CFG, lb.load_images([images]), now=dt.datetime.fromisoformat("2026-12-12T13:00:00+09:00"), log=lambda m: None)
        ok(f'local-blog/{pid}/hero.webp' in built and b"hero.webp" in built["local-blog/posts.json"], "the build uses the generated image")

    for statuses, expect_calls, expect in (([429, 200], 2, "ok"), ([500], 1, "failed"), ([503, 503], 2, "failed")):
        with tempfile.TemporaryDirectory() as tmp:
            images = Path(tmp)
            image.reserve(posts, images, p["date"])
            seq, waits = list(statuses), []

            def call(body, seq=seq):
                s = seq.pop(0)
                return s, answer(fake_png()) if s == 200 else b""
            res = image.generate(posts, p["_id"], images, p["date"], call, waits.append)
            ok(res.startswith(expect) and len(statuses) - len(seq) == expect_calls, f"retry rule for {statuses}: {res}")
            ok(waits == [60] * (expect_calls - 1), "waits 60 seconds before the one retry")
    with tempfile.TemporaryDirectory() as tmp:
        images = Path(tmp)
        image.reserve(posts, images, p["date"])
        n = []

        def bad(body):
            n.append(1)
            return 200, answer(fake_png(800, 800))
        res = image.generate(posts, p["_id"], images, p["date"], bad, lambda s: None)
        ok(res.startswith("failed") and len(n) == 1 and not (images / f'{p["_id"]}.webp').exists(), "an unusable 200 answer is never retried")


def main():
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                FAILS.append(f"{name} crashed: {exc!r}")
    if FAILS:
        print("FAIL")
        print("\n".join(FAILS))
        return 1
    print("PASS: config, checks, noon gate, build with the shared shell, publish scope and image rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
