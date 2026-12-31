"""Offline checks for the Kansai local blog. No network, no secrets: python3 -E test_local_blog.py"""
from __future__ import annotations

import base64
import datetime as dt
import io
import json
import os
import re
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
    # 部署ごとに1周すると、その部署のタグがちょうど1回ずつ選ばれる。
    for i, (key, desk) in enumerate(lb.active_desks(CFG, today)):
        tags = sorted({CFG["areas"][a]["region"] for a in desk["areas"] if a in CFG["rotation"]})
        posts, seen = {}, []
        for n in range(len(tags)):
            d = today + dt.timedelta(days=n)
            area = lb._desk_plan(posts, CFG, d, desk["areas"], i)["first_choice"]["area"]
            seen.append(CFG["areas"][area]["region"])
            s = sample(date=d.isoformat(), slug=f"r{key}{n}", area=area)
            posts[s["_id"]] = s
        ok(sorted(seen) == tags, f"one round of {key} visits every tag once: " + ",".join(seen))
    # 試行期間（〜2027-01-15）は3部署で1日3本、それを過ぎると全地域から1日1本に戻る。
    p3 = lb.plan({}, CFG, dt.date(2027, 1, 15))
    ok(p3["posts_per_day"] == 3 and [d["desk"] for d in p3["desks"]] == ["kansai", "hokuriku-sanin", "shikoku"], "three desks during the trial")
    ok(CFG["areas"][p3["desks"][1]["first_choice"]["area"]]["region"] in ("北陸", "島根", "日本海"), "Hokuriku-San'in desk writes there")
    ok(CFG["areas"][p3["desks"][2]["first_choice"]["area"]]["region"] in ("四国", "四万十"), "Shikoku desk writes there")
    for n in range(7):
        pn = lb.plan({}, CFG, dt.date(2026, 12, 21) + dt.timedelta(days=n))
        ok(len({d["first_choice"]["category"] for d in pn["desks"]}) == 3, "the three desks write different categories every weekday")
    p1 = lb.plan({}, CFG, dt.date(2027, 1, 16))
    ok(p1["posts_per_day"] == 1 and len(p1["desks"]) == 1, "back to one post a day after the trial")


def test_three_a_day():
    os.environ["KLB_NOW"] = "2026-12-16T09:00:00+09:00"
    a = sample(date="2026-12-16", slug="kansai-one", area="isonoura")
    b = sample(date="2026-12-16", slug="hokuriku-one", area="mikuni", title="三国の冬の話題を確かめてまとめました",
               sources=[{"title": "観光案内", "publisher": "観光協会", "url": "https://example.jp/mikuni", "checked": "2026-12-16"}])
    c = sample(date="2026-12-16", slug="shikoku-one", area="shimanto", title="四万十の冬の話題を確かめてまとめました",
               sources=[{"title": "観光案内", "publisher": "観光協会", "url": "https://example.jp/shimanto", "checked": "2026-12-16"}])
    posts = {x["_id"]: x for x in (a, b, c)}
    for x in (a, b, c):
        ok(lb.validate_new(x, posts, CFG) == [], "one post per desk is fine: " + "; ".join(lb.validate_new(x, posts, CFG)))
    d = sample(date="2026-12-16", slug="kansai-two", area="osaka", title="大阪の冬の話題を確かめてまとめました",
               sources=[{"title": "観光案内", "publisher": "観光協会", "url": "https://example.jp/osaka", "checked": "2026-12-16"}])
    posts[d["_id"]] = d
    errs = lb.validate_new(d, posts, CFG)
    ok(any("per desk" in e for e in errs) and any("too many" in e for e in errs), "a second Kansai-desk post the same day is refused")
    os.environ["KLB_NOW"] = "2027-01-16T09:00:00+09:00"
    e = sample(date="2027-01-16", slug="after-one", area="mikuni")
    f = sample(date="2027-01-16", slug="after-two", area="shimanto", title="四万十の冬の話題を確かめてまとめました",
               sources=[{"title": "観光案内", "publisher": "観光協会", "url": "https://example.jp/after", "checked": "2027-01-16"}])
    errs = lb.validate_new(f, {e["_id"]: e, f["_id"]: f}, CFG)
    ok(any("one post a day" in x for x in errs), "after the trial a second post the same day is refused")
    os.environ.pop("KLB_NOW")
    out = build([a, b, c], "2026-12-16T12:00:00+09:00")
    ok(all(f'local-blog/{x["_id"]}/index.html' in out for x in (a, b, c)), "all three are published at noon")
    idx = out["local-blog/index.html"].decode()
    ok("#北陸" in idx and "#四万十" in idx and "#和歌山" in idx, "each card carries its tag")
    try:
        import PIL  # noqa: F401
    except ImportError:
        return
    with tempfile.TemporaryDirectory() as tmp:
        images = Path(tmp)
        got = [image.reserve(posts, images, "2026-12-16")[0] for _ in range(4)]
        ok(len(set(got[:3])) == 3 and "" not in got[:3] and got[3] == "", "three images a day during the trial, no fourth: " + ",".join(got))
        ledger = json.loads((images / "ledger.json").read_text())
        ok(sorted(ledger) == ["2026-12-16", "2026-12-16#2", "2026-12-16#3"], "one ledger slot per image")
        ok(image.generate(posts, got[2], images, "2026-12-16", lambda b: (500, b""), lambda s: None).startswith("failed: HTTP 500"),
           "the third reservation can be used once")
        ok(image.generate(posts, got[2], images, "2026-12-16", lambda b: (500, b""), lambda s: None).startswith("failed: no fresh"),
           "and never twice")
    with tempfile.TemporaryDirectory() as tmp:
        images = Path(tmp)
        later = {e["_id"]: e, f["_id"]: f}
        got = [image.reserve(later, images, "2027-01-16")[0] for _ in range(2)]
        ok(got[0] and got[1] == "", "one image a day after the trial")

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
            ok(text.count('content="index,follow"') == 1 and "noindex" not in text, "generated pages are search-visible: " + path)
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
    ok("/local-blog/filter-flow.js?v=" in page and "local-blog/filter-flow.js" in after and "filter-flow.js" not in post_page,
       "only the list page loads the slow tag scroll")
    ok('href="/isonoura.html"' in post_page and 'href="/isonoura_guide.html"' in post_page, "post links to its spot and guide pages")
    svg = after[f'local-blog/{p["_id"]}/art.svg']
    ok(svg.startswith(b"<svg") and b"<script" not in svg, "SVG is a plain drawing")
    blocked = dict(CFG, blocked_slugs=[p["slug"]])
    out = lb.build({p["_id"]: p}, blocked, {}, now=dt.datetime.fromisoformat("2026-12-13T12:00:00+09:00"), log=lambda m: None)
    ok(f'local-blog/{p["_id"]}/index.html' not in out, "blocked slugs are not built")


def test_search_sitemap():
    import xml.etree.ElementTree as ET
    old, new, later = sample("2026-12-11", "older-post"), sample("2026-12-12"), sample("2026-12-13", "tomorrow-post")
    files = build([old, new, later], "2026-12-12T12:00:00+09:00")
    raw = files["local-blog/sitemap.xml"]
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    locs = [u.findtext(ns + "loc") for u in ET.fromstring(raw).findall(ns + "url")]
    site = "https://kansai.rss7.net/local-blog/"
    ok(locs == [site, site + new["_id"] + "/", site + old["_id"] + "/"], "sitemap lists the list page and shown posts, newest first: " + repr(locs))
    ok(later["_id"] not in raw.decode(), "a post that is not shown yet stays out of the sitemap")
    publish.safe_path("local-blog/sitemap.xml")
    try:
        publish.safe_path("sitemap.xml")
        ok(False, "the site-wide sitemap must stay out of the local blog's write scope")
    except publish.Stop:
        pass
    order = publish.changed(files, fetch=lambda path, allow_missing=False: None)
    ok(order[-3:] == ["local-blog/sitemap.xml", "local-blog/posts.json", "local-blog/index.html"], "sitemap, posts.json and the list page go last")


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
        parts = calls[0]["contents"][0]["parts"]
        prompt_text = parts[0]["text"]
        ok(len(calls) == 1 and calls[0]["service_tier"] == "flex" and len(parts) >= 2, "one Flex call with visual reference(s)")
        ok("no other people" in prompt_text and "no text" in prompt_text and "COMPACT HUMAN NECK" in prompt_text,
           "prompt keeps solo character, no text, and natural neck rule")
        ok(image.valid_file(images / f"{pid}.webp"), "saved WebP is valid")
        ok(image.generate(posts, pid, images, p["date"], call, lambda s: None).startswith("failed: no fresh"), "no second paid call the same day")
        ok(len(calls) == 1, "still one call")
        ledger = json.loads((images / "ledger.json").read_text())
        ok(ledger[p["date"]]["status"] == "ok" and ledger[p["date"]]["model"] == "gemini-2.5-flash-image", "ledger records the result")
        built = lb.build(posts, CFG, lb.load_images([images]), now=dt.datetime.fromisoformat("2026-12-12T13:00:00+09:00"), log=lambda m: None)
        pj = json.loads(built["local-blog/posts.json"].decode())
        hero = pj["posts"][0]["image"]
        # Same check as the homepage and Isonoura panels (scripts/patch_home_local_blog_grid.py).
        ok(re.fullmatch(r"/local-blog/[a-z0-9-]+/[a-z0-9-]+\.(?:webp|png|jpe?g|svg)", hero) and hero.startswith(f"/local-blog/{pid}/hero-"),
           "posts.json gives a hashed image path that the top-page widget accepts")
        ok(hero[1:] in built, "the hashed image is in the build")
        ok(hero.encode() in built["local-blog/index.html"] and hero.encode() in built[f"local-blog/{pid}/index.html"],
           "list and article use the same hashed image")
        other = lb.build(posts, CFG, {pid: b"replaced picture"}, now=dt.datetime.fromisoformat("2026-12-12T13:00:00+09:00"), log=lambda m: None)
        ok(json.loads(other["local-blog/posts.json"])["posts"][0]["image"] != hero, "a replaced image gets a new URL")

        # Explicit manual regeneration updates the WebP and logs under regen:<pid>
        ok(image.regenerate(posts, pid, images, call, lambda s: None) == "ok", "regenerate succeeds for existing post")
        ledger2 = json.loads((images / "ledger.json").read_text())
        ok(ledger2.get(f"regen:{pid}", {}).get("status") == "ok", "regenerate records regen entry in ledger")

    # Three posts on the same day must receive distinct layout corners and distinct seasonal outfits
    p1 = sample(slug="day-one", area="isonoura", date="2026-12-30")
    p2 = sample(slug="day-two", area="shimanto", date="2026-12-30")
    p3 = sample(slug="day-three", area="shimane", date="2026-12-30")
    same_day = {x["_id"]: x for x in (p1, p2, p3)}
    layouts = [image.select_layout(x, same_day) for x in (p1, p2, p3)]
    ok(len({pr["position"] for pr, _ in layouts}) == 3, "same-day 3 posts get 3 distinct title corners")
    ok(len({out for _, out in layouts}) == 3, "same-day 3 posts get 3 distinct outfits")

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


def test_place_and_aerial_map():
    p_no_place = sample()
    ok(not lb.validate_post(p_no_place, CFG), "post without place stays valid")
    html_none = build([p_no_place], "2026-12-12T12:00:00+09:00")[f'local-blog/{p_no_place["_id"]}/index.html'].decode()
    ok("klb-map" not in html_none and "<iframe" not in html_none, "post without place emits no map")

    p_place = sample(place={"name": "淡嶋神社", "query": "淡嶋神社 和歌山県和歌山市加太118"})
    ok(not lb.validate_post(p_place, CFG), "valid place with name and query passes")
    p_zoom = sample(place={"name": "淡嶋神社", "query": "淡嶋神社 和歌山県和歌山市加太118", "zoom": 17})
    ok(not lb.validate_post(p_zoom, CFG), "valid place with zoom in 14..20 passes")

    for bad_place in (
        {"name": "淡嶋神社"},
        {"query": "淡嶋神社"},
        {"name": "淡嶋神社", "query": "https://example.com"},
        {"name": "淡嶋神社", "query": "淡嶋神社", "zoom": 13},
        {"name": "淡嶋神社", "query": "淡嶋神社", "zoom": 21},
        {"name": "淡嶋神社", "query": "淡嶋神社", "zoom": True},
        {"name": "淡嶋神社", "query": "淡嶋神社", "extra": "x"},
    ):
        ok(bool(lb.validate_post(sample(place=bad_place), CFG)), f"bad place rejected: {bad_place}")

    out_nokey = lb.build({p_place["_id"]: p_place}, CFG, {}, now=dt.datetime.fromisoformat("2026-12-12T12:00:00+09:00"), log=lambda m: None, maps_key="")
    html_nokey = out_nokey[f'local-blog/{p_place["_id"]}/index.html'].decode()
    ok('class="klb-map-go"' in html_nokey and "淡嶋神社へ行く" in html_nokey and "<iframe" not in html_nokey,
       "place without maps key shows button only")

    dummy_key = "AIzaSyDummyKeyForUnitTest1234567890"
    out_key = lb.build({p_place["_id"]: p_place}, CFG, {}, now=dt.datetime.fromisoformat("2026-12-12T12:00:00+09:00"), log=lambda m: None, maps_key=dummy_key)
    html_key = out_key[f'local-blog/{p_place["_id"]}/index.html'].decode()
    ok("<iframe" in html_key and "https://www.google.com/maps/embed/v1/place" in html_key, "maps embed place iframe emitted")
    ok("maptype=satellite" in html_key and "zoom=18" in html_key and "language=ja" in html_key and "region=JP" in html_key and "solution_id" not in html_key,
       "satellite zoom=18 locale set and unsupported solution_id omitted")
    ok('referrerpolicy="strict-origin-when-cross-origin"' in html_key and "allowfullscreen" in html_key,
       "referrerpolicy and allowfullscreen set")
    ok('class="klb-map-go"' in html_key and "淡嶋神社へ行く" in html_key, "go button present alongside iframe")
    ok(html_key.index('class="klb-facts"') < html_key.index('class="klb-map"') < html_key.index("<section><h2>"),
       "map block placed directly after facts and before body sections")


def test_index_card_presentation_only():
    p = sample()
    files = build([p], "2026-12-12T13:00:00+09:00")
    index = files["local-blog/index.html"].decode()
    ok(index.count(lb.INDEX_CARD_STYLE) == 1, "only the index has its own list style")
    ok('grid-template-columns:40% minmax(0,1fr)' in index and '@media(max-width:720px)' in index,
       "mobile uses Kanto-style 40/60 horizontal cards")
    ok('grid-template-columns:repeat(3,minmax(0,1fr))' in index, "desktop keeps three columns")
    ok('data-klb-list' in index and p["title"] in index and p["description"] in index,
       "server-rendered accessible card content stays in HTML")
    ok(f'/local-blog/{p["_id"]}/' in index and 'loading="lazy"' in index,
       "existing article link and lazy image are preserved")
    style = lb.INDEX_CARD_STYLE
    try:
        lb.INDEX_CARD_STYLE = ""
        baseline = build([p], "2026-12-12T13:00:00+09:00")
    finally:
        lb.INDEX_CARD_STYLE = style
    ok(files.keys() == baseline.keys(), "list presentation does not add/remove generated paths")
    for path, data in files.items():
        if path == "local-blog/index.html":
            ok(data.replace(style.encode(), b"") == baseline[path],
               "the list is byte-identical apart from the scoped style")
        else:
            ok(data == baseline[path] and b"klb-index-card-style" not in data,
               f"index style leaked into {path}")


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
