#!/usr/bin/env python3
"""Validate Claude-written daily posts and build the static Kansai daily blog.

Posts: blog-posts/YYYY-MM-DD.md (Claude version, written directly by the daily
Claude task; no Claude API / Haiku call and no paid search API is involved) and
blog-posts-gpt/YYYY-MM-DD.md (GPT version, written on the ChatGPT side in the
same format). Both versions of a day are published side by side until the owner
picks one.
Output: <out>/index.html, <out>/YYYY-MM-DD/index.html (Claude) and
<out>/YYYY-MM-DD/gpt/index.html (GPT), uploaded to
/kansai/daily/ by .github/workflows/daily-blog-publish.yml.

Post format:
    ---
    title: 12月11日（木）関西の波：…
    date: 2026-12-11
    place: 関西9地点（磯ノ浦・国府の浜・…）
    updated_at: 2026-12-11T06:50:00+09:00
    ---
    本文。「## 見出し」「- 箇条書き」と段落だけ。未確認の値は「後日更新」。
    ---sources---
    出典（サイト名とURL）。リポジトリにだけ残し、ページには出さない。
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import pathlib
import re
import shutil
import sys

import daily_blog_image as hero_img

SITE = "https://kansai.rss7.net"
BASE_PATH = "/daily/"
SITE_NAME = "関西サーファーKS"
BLOG_NAME = "関西サーフ日誌"
REQUIRED = ("title", "date", "place", "updated_at")
FABRICATED = ("見てきました", "見てきた", "行ってきました", "入ってきました", "仲間から聞いた", "友人から聞いた", "今朝海に")
NOTE = ("この記事は公開されている予報や発表をもとに書いています。波のサイズは予報からの目安で、実測ではありません。"
        "まだ確かめられていない項目は「後日更新」とし、分かりしだい書き足します。")


class PostError(ValueError):
    pass


def parse(text: str, name: str) -> dict:
    if not text.startswith("---\n"):
        raise PostError(f"{name}: must start with a --- front matter block")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise PostError(f"{name}: front matter is not closed")
    meta = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise PostError(f"{name}: bad front matter line: {line!r}")
        meta[key.strip()] = value.strip()
    rest = text[end + 5:]
    body, _, sources = rest.partition("\n---sources---")
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        raise PostError(f"{name}: missing {', '.join(missing)}")
    return {**meta, "body": body.strip(), "sources": sources.strip()}


def validate(post: dict, name: str) -> list[str]:
    problems = []
    stem = pathlib.Path(name).stem
    try:
        day = dt.date.fromisoformat(post["date"])
    except ValueError:
        return [f"{name}: date is not YYYY-MM-DD"]
    if stem != day.isoformat():
        problems.append(f"{name}: file name must be {day.isoformat()}.md")
    try:
        updated = dt.datetime.fromisoformat(post["updated_at"])
        if updated.tzinfo is None:
            problems.append(f"{name}: updated_at needs a time zone (+09:00)")
        elif updated.astimezone(dt.timezone(dt.timedelta(hours=9))).date() < day:
            problems.append(f"{name}: updated_at is before the post date")
    except ValueError:
        problems.append(f"{name}: updated_at is not an ISO time")
    if not 8 <= len(post["title"]) <= 80:
        problems.append(f"{name}: title must be 8-80 characters")
    if not 200 <= len(post["body"]) <= 8000:
        problems.append(f"{name}: body must be 200-8000 characters")
    visible = "\n".join([post["title"], post["place"], post["body"]])
    if re.search(r"https?://|www\.", visible):
        problems.append(f"{name}: URLs belong in ---sources--- only")
    if re.search(r"<\s*/?\s*[a-zA-Z!]", visible):
        problems.append(f"{name}: HTML is not allowed")
    for phrase in FABRICATED:
        if phrase in visible:
            problems.append(f"{name}: invented first-hand experience: {phrase}")
    if not post["sources"]:
        problems.append(f"{name}: ---sources--- section is empty")
    return problems


def render_body(body: str) -> str:
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + "<br>".join(html.escape(x) for x in para) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in items) + "</ul>")
            items.clear()

    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("## "):
            flush()
            out.append(f"<h2>{html.escape(line[3:].strip())}</h2>")
        elif line.startswith("- "):
            if para:
                flush()
            items.append(line[2:].strip())
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return "\n".join(out)


SHELL_DIR = pathlib.Path(__file__).resolve().parent / "ks_shell"
FONTS = ("https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@400;600;800"
         "&family=Noto+Sans+JP:wght@300;400;500;700;900&family=JetBrains+Mono:wght@400;500&display=swap")
# Same values as the site's palette; /nami_common.css (loaded after) wins when it defines them.
FALLBACK = (":root{--ink:#0b1d2a;--ink-deep:#061220;--cream:#f2ead9;--cream-soft:#e8dcc4;--coral:#e55234;"
            "--coral-soft:#f28060;--teal:#2d6470;--teal-pale:#88b1b6;--line:rgba(242,234,217,0.13)}"
            "body{margin:0;background:var(--ink);color:var(--cream);font-family:'Noto Sans JP',sans-serif}")
# Article body only; header, footer and the navy palette come from the site's /nami_common.css.
STYLE = (
    ".skip{position:absolute;left:-9999px}.skip:focus{left:1rem;top:1rem;z-index:1001;background:var(--cream);color:var(--ink);padding:12px}"
    ".sns-buttons{display:flex;gap:12px;align-items:center;margin-right:8px}.sns-buttons a{color:#fff;font-size:22px;opacity:.85;text-decoration:none}"
    "#main{max-width:820px;margin:0 auto;padding:clamp(28px,5vw,56px) clamp(18px,5vw,40px) 64px;color:var(--cream);line-height:1.9}"
    "#main .eyebrow{font-family:'JetBrains Mono',monospace;font-size:.72rem;letter-spacing:.14em;color:var(--coral-soft);margin:0 0 10px}"
    "#main h1{font-family:'Shippori Mincho B1',serif;font-size:clamp(1.5rem,4vw,2.2rem);line-height:1.45;margin:.1em 0 .5em}"
    "#main h2{font-family:'Shippori Mincho B1',serif;font-size:1.25rem;border-left:3px solid var(--coral-soft);padding-left:12px;margin:2.2em 0 .8em}"
    "#main .meta{color:var(--cream-soft);font-size:.85rem}#main p{margin:0 0 1.1em}#main a{color:var(--teal-pale)}"
    "#main ul{padding-left:1.3em}#main li{margin:.35em 0}"
    "#main .note{margin-top:2.6em;padding:14px 16px;border:1px solid var(--line);background:var(--ink-deep);font-size:.85rem;color:var(--cream-soft)}"
    "#main .tag{display:inline-block;font-size:.7rem;font-weight:700;background:var(--coral-soft);color:var(--ink-deep);padding:1px 7px;margin-right:6px}"
    "#main nav.post-nav{margin-top:2em;font-size:.92rem;display:flex;flex-wrap:wrap;gap:8px 18px}"
    "#main .list{list-style:none;padding:0}#main .list li{border-top:1px solid var(--line);padding:12px 0;margin:0}"
    "#main .hero{margin:0 0 1.4em}#main .hero img,#main .hero svg{display:block;width:100%;height:auto;background:var(--ink-deep)}"
    "#main .hero figcaption{font-size:.75rem;color:var(--cream-soft);margin-top:.4em}"
)


def shell(name: str) -> str:
    text = (SHELL_DIR / name).read_text(encoding="utf-8")
    return text.split("-->\n", 1)[1] if text.startswith("<!--") else text


def page(title: str, description: str, canonical: str, inner: str, image: str | None = None) -> str:
    t, d, c = html.escape(title), html.escape(description), html.escape(canonical)
    return (
        "<!DOCTYPE html>\n<html lang=\"ja\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{t}</title><meta name=\"description\" content=\"{d}\"><link rel=\"canonical\" href=\"{c}\">"
        f"<meta property=\"og:title\" content=\"{t}\"><meta property=\"og:description\" content=\"{d}\">"
        f"<meta property=\"og:url\" content=\"{c}\"><meta property=\"og:type\" content=\"article\">"
        + (f"<meta property=\"og:image\" content=\"{html.escape(image)}\">" if image else "")
        + "<meta name=\"theme-color\" content=\"#0b1d2a\">"
        "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\"><link rel=\"preconnect\" href=\"https://fonts.gstatic.com\" crossorigin>"
        f"<link href=\"{html.escape(FONTS)}\" rel=\"stylesheet\">"
        "<link rel=\"stylesheet\" href=\"https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css\">"
        "<link rel=\"icon\" href=\"/favicon.ico\" type=\"image/x-icon\">"
        f"<style>{FALLBACK}</style>"
        "<link rel=\"stylesheet\" href=\"/nami_common.css?v=1018\">"
        f"<style>{STYLE}</style></head><body><a class=\"skip\" href=\"#main\">本文へ</a>\n"
        f"{shell('header.html')}<main id=\"main\">{inner}</main>\n{shell('footer.html')}</body></html>\n"
    )


def summary(post: dict) -> str:
    text = re.sub(r"^(## |- )", "", post["body"], flags=re.M)
    text = " ".join(text.split())
    return text[:110] + ("…" if len(text) > 110 else "")


def jp_date(day: dt.date) -> str:
    return f"{day.year}年{day.month}月{day.day}日（{'月火水木金土日'[day.weekday()]}）"


VERSIONS = {"claude": "Claude版", "gpt": "GPT版"}


def post_path(day: str, version: str) -> str:
    return f"{BASE_PATH}{day}/" + ("" if version == "claude" else f"{version}/")


def render_post(post: dict, version: str, other: dict | None, has_image: bool = False) -> str:
    day = dt.date.fromisoformat(post["date"])
    updated = dt.datetime.fromisoformat(post["updated_at"]).astimezone(dt.timezone(dt.timedelta(hours=9)))
    meta = f"{jp_date(day)}｜{html.escape(post['place'])}｜{VERSIONS[version]}"
    if updated.date() > day or "後日更新" not in post["body"]:
        meta += f"｜更新 {updated.month}月{updated.day}日 {updated:%H:%M}"
    links = [f"<a href=\"{BASE_PATH}\">{BLOG_NAME}の記事一覧</a>"]
    if other:
        links.insert(0, f"<a href=\"{post_path(post['date'], other['version'])}\">同じ日の{VERSIONS[other['version']]}を読む</a>")
    links.append(f"<a href=\"{SITE}/\">トップページ</a>")
    image_src = f"{BASE_PATH}{post['date']}/{hero_img.IMAGE_NAME}" if has_image else None
    hero = hero_img.hero_html(post["date"], post["title"], image_src)
    inner = (
        f"<p class=\"eyebrow\">KANSAI SURF DIARY</p><p class=\"meta\">{meta}</p><h1>{html.escape(post['title'])}</h1>"
        f"{hero}"
        f"{render_body(post['body'])}<p class=\"note\">{html.escape(NOTE)}</p>"
        f"<nav class=\"post-nav\">{'｜'.join(links)}</nav>"
    )
    return page(f"{post['title']}｜{BLOG_NAME}｜{SITE_NAME}", summary(post),
                f"{SITE}{post_path(post['date'], version)}", inner, f"{SITE}{image_src}" if image_src else None)


def render_index(days: dict[str, dict[str, dict]]) -> str:
    rows = []
    for day in sorted(days, reverse=True):
        items = "".join(
            f"<li><span class=\"tag\">{VERSIONS[v]}</span> <a href=\"{post_path(day, v)}\">{html.escape(days[day][v]['title'])}</a></li>"
            for v in VERSIONS if v in days[day]
        )
        rows.append(f"<section><h2>{jp_date(dt.date.fromisoformat(day))}</h2><ul class=\"list\">{items}</ul></section>")
    newest = max(days)
    lead_version = "claude" if "claude" in days[newest] else next(iter(days[newest]))
    lead = days[newest][lead_version]
    featured = (
        f"<div class=\"note\" style=\"margin-top:1.4em\"><p class=\"eyebrow\">LATEST｜{jp_date(dt.date.fromisoformat(newest))}</p>"
        f"<p style=\"font-size:1.15rem;color:var(--cream);margin:0 0 .4em\"><a href=\"{post_path(newest, lead_version)}\">{html.escape(lead['title'])}</a></p>"
        f"<p style=\"margin:0\">{html.escape(summary(lead))}</p></div>"
    )
    inner = (f"<p class=\"eyebrow\">KANSAI SURF DIARY</p><h1>{BLOG_NAME}</h1><p>関西の波と天気、サーフィンのニュースを毎朝まとめています。"
             "同じ朝の記事を、Claude版とGPT版の2本で書いています。</p>"
             f"{featured}{''.join(rows)}<p class=\"note\">{html.escape(NOTE)}</p>")
    return page(f"{BLOG_NAME}｜{SITE_NAME}", "関西の波と天気、サーフィンのニュースを毎朝まとめた日誌です。",
                f"{SITE}{BASE_PATH}", inner)


def load_all(posts_dir: pathlib.Path) -> list[dict]:
    posts, problems = [], []
    if not posts_dir.is_dir():
        return posts
    for path in sorted(posts_dir.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        try:
            post = parse(path.read_text(encoding="utf-8"), path.name)
        except PostError as exc:
            problems.append(f"{posts_dir.name}/{exc}")
            continue
        found = validate(post, path.name)
        problems += [f"{posts_dir.name}/{x}" for x in found]
        if not found:
            posts.append(post)
    if problems:
        raise PostError("\n".join(problems))
    return posts


def build(posts_dir: pathlib.Path, gpt_dir: pathlib.Path, out: pathlib.Path,
          images_dir: pathlib.Path | None = None, image_dates: set[str] | None = None) -> list[str]:
    """images_dir holds new DATE/hero.jpg (and DATE/hero-attempt.txt) files to publish;
    image_dates are days whose hero.jpg is already on the server."""
    days: dict[str, dict[str, dict]] = {}
    errors = []
    for version, folder in (("claude", posts_dir), ("gpt", gpt_dir)):
        try:
            for post in load_all(folder):
                days.setdefault(post["date"], {})[version] = {**post, "version": version}
        except PostError as exc:
            errors.append(str(exc))
    if errors:
        raise PostError("\n".join(errors))
    if not days:
        raise PostError("no posts to publish")
    written = []
    out.mkdir(parents=True, exist_ok=True)
    with_image = set(image_dates or ())
    if images_dir and images_dir.is_dir():
        for name in (hero_img.IMAGE_NAME, hero_img.ATTEMPT_NAME):
            for src in sorted(images_dir.glob(f"2*/{name}")):
                day = src.parent.name
                if day not in days or src.is_symlink():
                    continue
                (out / day).mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, out / day / name)
                written.append(f"{day}/{name}")
                if name == hero_img.IMAGE_NAME:
                    with_image.add(day)
    for day, versions in days.items():
        for version, post in versions.items():
            other = next((p for v, p in versions.items() if v != version), None)
            rel = post_path(day, version)[len(BASE_PATH):] + "index.html"
            target = out / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render_post(post, version, other, day in with_image), encoding="utf-8")
            written.append(rel)
    (out / "index.html").write_text(render_index(days), encoding="utf-8")
    written.append("index.html")
    return sorted(written)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate and build the Kansai daily blog.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("files", nargs="+", type=pathlib.Path)
    b = sub.add_parser("build")
    b.add_argument("--posts-dir", type=pathlib.Path, default=pathlib.Path("blog-posts"))
    b.add_argument("--gpt-dir", type=pathlib.Path, default=pathlib.Path("blog-posts-gpt"))
    b.add_argument("--out", type=pathlib.Path, required=True)
    b.add_argument("--images-dir", type=pathlib.Path, help="new DATE/hero.jpg files to publish")
    b.add_argument("--image-dates", type=pathlib.Path, help="file listing days whose hero.jpg is on the server")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "validate":
            problems = []
            for f in args.files:
                try:
                    problems += validate(parse(f.read_text(encoding="utf-8"), f.name), f.name)
                except PostError as exc:
                    problems.append(str(exc))
            if problems:
                raise PostError("\n".join(problems))
            print("DAILY_POST_OK", " ".join(f.name for f in args.files))
        else:
            dates = set()
            if args.image_dates and args.image_dates.is_file():
                dates = {x.strip() for x in args.image_dates.read_text(encoding="utf-8").split() if x.strip()}
            for name in build(args.posts_dir, args.gpt_dir, args.out, args.images_dir, dates):
                print("BUILT", name)
    except PostError as exc:
        print("ERROR:\n" + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
