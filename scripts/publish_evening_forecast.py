#!/usr/bin/env python3
"""Validate and build a single Kansai Surfer KS evening wave forecast post.

Touches only the single target post HTML (.php) and the matching entry in
articles.json. Never modifies homepage HTML, spot pages, or other posts.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import pathlib
import re
import sys
from html.parser import HTMLParser
from typing import Any

JST = dt.timezone(dt.timedelta(hours=9))
SLUG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-wave-forecast-(\d{4})(\d{2})(\d{2})$")
THUMB_RE = re.compile(r"^img/[A-Za-z0-9._-]+\.(?:png|jpe?g|webp)$")
ALLOWED_TAGS = frozenset({"p", "h2", "h3", "ul", "ol", "li", "strong", "br"})
FORBIDDEN_TEXT_RE = re.compile(r"出典|https?://|<\?", re.IGNORECASE)


class SafeHtmlValidator(HTMLParser):
    """Allow only simple semantic tags with zero attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.errors: list[str] = []
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t not in ALLOWED_TAGS:
            self.errors.append(f"disallowed tag: <{tag}>")
        if attrs:
            self.errors.append(f"attributes not allowed on <{tag}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t not in ALLOWED_TAGS:
            self.errors.append(f"disallowed closing tag: </{tag}>")

    def handle_pi(self, data: str) -> None:
        self.errors.append("processing instruction not allowed")

    def handle_data(self, data: str) -> None:
        self.text_parts.append(data)


def default_slug_for_jst(now: dt.datetime | None = None) -> str:
    cur = (now or dt.datetime.now(JST)).astimezone(JST).date()
    nxt = cur + dt.timedelta(days=1)
    return f"{cur.isoformat()}-wave-forecast-{nxt.strftime('%Y%m%d')}"


def validate_article(path: pathlib.Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("article JSON must be an object")

    slug = str(raw.get("slug") or "").strip()
    m = SLUG_RE.fullmatch(slug)
    if not m:
        raise ValueError(f"invalid evening forecast slug: {slug!r}")
    if path.name != f"{slug}.json":
        raise ValueError(f"filename {path.name!r} does not match slug {slug!r}")

    pub_date = dt.date.fromisoformat(m.group(1))
    target_date = dt.date(int(m.group(2)), int(m.group(3)), int(m.group(4)))
    if target_date != pub_date + dt.timedelta(days=1):
        raise ValueError(
            f"target date {target_date.isoformat()} must be publish date + 1 day"
        )

    expected_cms_date = pub_date.strftime("%Y.%m.%d")
    if str(raw.get("date") or "").strip() != expected_cms_date:
        raise ValueError(
            f"date must be {expected_cms_date!r}, got {raw.get('date')!r}"
        )

    if raw.get("target_date") is not None and str(raw["target_date"]) != target_date.isoformat():
        raise ValueError("target_date does not match slug")

    if raw.get("status") != "published":
        raise ValueError("status must be 'published'")
    if raw.get("category") != "波予報":
        raise ValueError("category must be '波予報'")

    thumb = str(raw.get("thumb") or "").strip()
    if not THUMB_RE.fullmatch(thumb):
        raise ValueError(f"invalid thumb path: {thumb!r}")

    title = str(raw.get("title") or "").strip()
    excerpt = str(raw.get("excerpt") or "").strip()
    html_body = str(raw.get("htmlBody") or "").strip()
    region = str(raw.get("region") or "").strip()
    published_at = str(
        raw.get("published_at") or f"{pub_date.isoformat()}T15:00:00+09:00"
    ).strip()

    if not title or not excerpt or not html_body:
        raise ValueError("title, excerpt, and htmlBody are required")

    for field_name, value in (("title", title), ("excerpt", excerpt), ("htmlBody", html_body)):
        if FORBIDDEN_TEXT_RE.search(value):
            raise ValueError(
                f"{field_name} contains forbidden citation/URL/PHP marker"
            )

    parser = SafeHtmlValidator()
    parser.feed(html_body)
    parser.close()
    if parser.errors:
        raise ValueError("invalid htmlBody: " + "; ".join(parser.errors[:5]))

    plain_body = re.sub(r"\s+", " ", "".join(parser.text_parts)).strip()
    if len(plain_body) < 80:
        raise ValueError("body text is unexpectedly short")

    return {
        "title": title,
        "slug": slug,
        "category": "波予報",
        "region": region,
        "date": expected_cms_date,
        "status": "published",
        "thumb": thumb,
        "excerpt": excerpt,
        "body": plain_body,
        "htmlBody": html_body,
        "published_at": published_at,
    }


def _esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def _related_cards_html(articles: list[dict[str, Any]], current_slug: str) -> str:
    cards: list[str] = []
    for item in articles:
        if not isinstance(item, dict):
            continue
        if (item.get("status") or "published") != "published":
            continue
        slug = str(item.get("slug") or "").strip()
        if not slug or slug == current_slug:
            continue
        title = _esc(str(item.get("title") or ""))
        cat = _esc(str(item.get("category") or "波予報"))
        excerpt = _esc(str(item.get("excerpt") or ""))
        thumb = str(item.get("thumb") or "img/noimage.jpg").strip()
        if not thumb.startswith(("http://", "https://", "/", "../")):
            thumb_src = "../" + thumb
        else:
            thumb_src = thumb
        cards.append(
            f'<a class="blog-card" href="{_esc(slug)}.php">'
            f'<img class="blog-thumb" src="{_esc(thumb_src)}" alt="{title}">'
            f'<div class="blog-card-body">'
            f'<div class="blog-meta"><span class="blog-badge hot">{cat}</span></div>'
            f"<h3>{title}</h3><p>{excerpt}</p></div></a>"
        )
        if len(cards) >= 4:
            break
    if not cards:
        return ""
    return (
        '<section style="max-width:860px;margin:40px auto 0;padding:0 20px;">'
        "<h2 style=\"font-family:'Shippori Mincho B1',serif;font-size:1.4rem;margin-bottom:18px;"
        'border-left:3px solid var(--coral);padding-left:14px;">最新の記事</h2>'
        '<div class="blog-grid" style="grid-template-columns:repeat(2,1fr);">'
        + "".join(cards)
        + "</div></section>"
    )


def render_post_html(entry: dict[str, Any], existing_articles: list[dict[str, Any]]) -> str:
    title_esc = _esc(entry["title"])
    excerpt_esc = _esc(entry["excerpt"])
    cat_esc = _esc(entry["category"])
    region_badge = _esc(entry["region"] or "全スポット")
    date_esc = _esc(entry["date"])
    thumb_src = _esc("../" + entry["thumb"])
    related = _related_cards_html(existing_articles, entry["slug"])

    html_doc = (
        '<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        '<meta name="robots" content="max-image-preview:large">'
        f"<title>{title_esc} | 関西サーファー</title>"
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@400;600;800&family=Fraunces:ital,opsz,wght@0,9..144,300;0,9..144,500;1,9..144,300&family=Noto+Sans+JP:wght@300;400;500;700;900&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">'
        '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">'
        '<link rel="stylesheet" href="../../nami_common.css?v=1018">'
        '<link rel="stylesheet" href="../blog_cms.css?v=999">'
        '</head><body>'
        '<header class="top-bar">'
        '<a href="../../index.html" class="logo" style="text-decoration:none;">'
        '<img src="../../img/logo-ks-white.png" alt="KS" style="height:36px;width:auto;margin-right:8px;vertical-align:middle;">'
        '<span class="en">Kansai Surf</span></a>'
        '<nav class="nav-pc">'
        '<a href="../../index.html"><i class="fa-solid fa-house"></i>ホーム</a>'
        '<a href="../../isonoura.html"><i class="fa-solid fa-water"></i>磯ノ浦</a>'
        '<a href="../../kounohama.html"><i class="fa-solid fa-water"></i>伊勢</a>'
        '<a href="../../ikumi.html"><i class="fa-solid fa-water"></i>四国</a>'
        '<a href="../../blog/index.php" class="active"><i class="fa-solid fa-newspaper"></i>ブログ</a>'
        '<a href="../../contact.html"><i class="fa-solid fa-envelope"></i>お問い合わせ</a>'
        "</nav>"
        '<button class="hamburger" id="hamburger" aria-label="メニュー"><span></span><span></span><span></span></button>'
        '<span class="tag-live" id="clockTag"><span class="dot"></span>LIVE --:--</span>'
        "</header>"
        '<div class="mobile-menu" id="mobileMenu">'
        '<div class="mm-section">メインメニュー</div>'
        '<a href="../../index.html"><i class="fa-solid fa-house"></i>ホーム</a>'
        '<a href="../../blog/index.php"><i class="fa-solid fa-newspaper"></i>ブログ</a>'
        '<div class="mm-section">サーフポイント</div>'
        '<a href="../../isonoura.html"><i class="fa-solid fa-water"></i>磯ノ浦（和歌山）</a>'
        '<a href="../../kounohama.html"><i class="fa-solid fa-water"></i>伊勢・国府の浜（三重）</a>'
        '<a href="../../ikumi.html"><i class="fa-solid fa-water"></i>四国・生見（高知）</a>'
        '<a href="../../komatsu.html"><i class="fa-solid fa-water"></i>四国・小松海岸（徳島）</a>'
        '<a href="../../irago.html"><i class="fa-solid fa-water"></i>伊良湖（愛知）</a>'
        '<a href="../../shizunami.html"><i class="fa-solid fa-water"></i>静波（静岡）</a>'
        '<a href="../../hamadutu.html"><i class="fa-solid fa-water"></i>浜詰（京都・日本海）</a>'
        '<a href="../../takahama.html"><i class="fa-solid fa-water"></i>高浜（福井・日本海）</a>'
        '<a href="../../hakuto.html"><i class="fa-solid fa-water"></i>白兎（鳥取・日本海）</a>'
        '<div class="mm-section">その他</div>'
        '<a href="../../contact.html"><i class="fa-solid fa-envelope"></i>お問い合わせ</a>'
        "</div>"
        "<style>"
        ".article-content h2{margin-top:44px;padding-left:14px;border-left:4px solid #ff6347;}"
        ".article-content h3{margin:30px 0 0;padding:14px 16px;background:rgba(255,255,255,0.06);border-left:4px solid #ff6347;border-radius:10px 10px 0 0;font-size:1.15rem;}"
        ".article-content h3+p{margin:0 0 26px;padding:16px 18px 20px;background:rgba(255,255,255,0.035);border:1px solid rgba(255,255,255,0.08);border-top:none;border-radius:0 0 12px 12px;line-height:1.9;}"
        ".article-content ul{margin:12px 0 24px;padding-left:22px;line-height:1.9;}"
        "</style>"
        '<main class="article-wrap">'
        f'<div class="blog-meta"><span class="blog-badge hot">{cat_esc}</span>'
        f'<span class="blog-badge">{region_badge}</span>'
        f'<span class="blog-badge">{date_esc}</span></div>'
        f'<h1 class="article-title">{title_esc}</h1>'
        f'<p class="article-lead">{excerpt_esc}</p>'
        f'<figure class="article-thumb"><img src="{thumb_src}" alt="{title_esc}"></figure>'
        f'<div class="article-content">{entry["htmlBody"]}</div>'
        "</main>"
        f"{related}"
        '<footer><a href="../../index.html" class="logo" style="text-decoration:none;justify-content:center;">'
        '<img src="../../img/logo-ks-white.png" alt="KS" style="height:24px;width:auto;margin-right:6px;vertical-align:middle;">'
        '<span class="en" style="font-size:0.75rem;">Kansai Surf</span></a>'
        '<div class="sns-icons" style="display:flex;justify-content:center;gap:14px;flex-wrap:wrap;margin:20px 0 8px;">'
        '<a href="https://www.youtube.com/@kansaisurfers" target="_blank" rel="noopener" class="sns-icon youtube" aria-label="YouTube"><i class="fa-brands fa-youtube"></i></a>'
        '<a href="https://facebook.com/kansaisurfer" target="_blank" rel="noopener" class="sns-icon facebook" aria-label="Facebook"><i class="fa-brands fa-facebook"></i></a>'
        '<a href="https://www.instagram.com/kansaisurfer.ks/" target="_blank" rel="noopener" class="sns-icon instagram" aria-label="Instagram"><i class="fa-brands fa-instagram"></i></a>'
        '<a href="https://www.tiktok.com/@ks295223" target="_blank" rel="noopener" class="sns-icon tiktok" aria-label="TikTok"><i class="fa-brands fa-tiktok"></i></a>'
        '<a href="https://x.com/kansaisurfer" target="_blank" rel="noopener" class="sns-icon x-twitter" aria-label="X(Twitter)"><i class="fa-brands fa-x-twitter"></i></a>'
        "</div>"
        '<div class="footer-links">'
        '<a href="../../index.html">ホーム</a>'
        '<a href="../../blog/index.php">ブログ</a>'
        '<a href="../../isonoura.html">磯ノ浦</a>'
        '<a href="../../kounohama.html">伊勢</a>'
        '<a href="../../ikumi.html">生見</a>'
        '<a href="../../komatsu.html">小松</a>'
        '<a href="../../irago.html">伊良湖</a>'
        '<a href="../../shizunami.html">静波</a>'
        '<a href="../../hamadutu.html">浜詰</a>'
        '<a href="../../takahama.html">高浜</a>'
        '<a href="../../hakuto.html">白兎</a>'
        '<a href="../../contact.html">お問い合わせ</a>'
        "</div>"
        '<div class="attr"><i class="fa-solid fa-cloud"></i> Weather data by <a href="https://open-meteo.com" target="_blank">Open-Meteo.com</a></div>'
        '<div class="attr" style="margin-top:14px;"><a href="https://kiseki.rss7.net/" target="_blank">映像工房 軌跡</a> · <a href="https://bitframe.rss7.net/" target="_blank">AI動画CM制作.bitframe</a> · <a href="https://rss7.net/" target="_blank">RSS7 AI Works 総合制作</a></div>'
        '<div class="attr"><a href="/admin/index.php" style="color:inherit;text-decoration:none;">© 2026 関西サーファー.ks · MADE IN OSAKA</a></div>'
        '<div class="attr" data-ks-nakama-link="1" style="margin:8px 0 4px;font-size:0.68rem;letter-spacing:0.02em;line-height:1.5;">'
        '<a href="https://preview.surf-nakama-osaka.pages.dev/mypage/" target="_blank" rel="noopener" style="color:inherit;font-size:inherit;padding:4px 6px;">大阪サーフィン仲間募集</a>'
        "</div>"
        "</footer>"
        '<script>(function(){var b=document.getElementById("hamburger"),m=document.getElementById("mobileMenu");'
        'if(b&&m){b.addEventListener("click",function(e){e.preventDefault();b.classList.toggle("active");m.classList.toggle("open");document.body.classList.toggle("menu-open");});}'
        'var c=document.getElementById("clockTag");'
        'if(c){var n=new Date(),h=String(n.getHours()).padStart(2,"0"),mm=String(n.getMinutes()).padStart(2,"0");'
        'c.innerHTML="<span class=\\"dot\\"></span>LIVE "+h+":"+mm+" JST";}})();</script>'
        "</body></html>"
    )
    if "<?" in html_doc:
        raise ValueError("generated post must not contain PHP tags")
    return html_doc


def merge_articles(
    existing: list[dict[str, Any]], entry: dict[str, Any]
) -> tuple[list[dict[str, Any]], bool]:
    if not isinstance(existing, list):
        raise ValueError("existing articles.json must be a JSON array")
    updated = list(existing)
    slug = entry["slug"]
    for idx, item in enumerate(updated):
        if isinstance(item, dict) and item.get("slug") == slug:
            updated[idx] = entry
            return updated, True
    updated.insert(0, entry)
    return updated, False


def cmd_validate(args: argparse.Namespace) -> int:
    targets: list[pathlib.Path] = []
    if args.article:
        targets = [pathlib.Path(args.article)]
    else:
        base = pathlib.Path(args.dir)
        targets = sorted(base.glob("*-wave-forecast-*.json")) if base.is_dir() else []
    if not targets:
        print("NO_STAGED_ARTICLES")
        return 0
    for p in targets:
        entry = validate_article(p)
        print(f"VALID {entry['slug']} date={entry['date']} thumb={entry['thumb']}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    entry = validate_article(pathlib.Path(args.article))
    existing = json.loads(pathlib.Path(args.articles_in).read_text(encoding="utf-8"))
    merged, replaced = merge_articles(existing, entry)
    post_html = render_post_html(entry, existing)

    post_out = pathlib.Path(args.post_out)
    post_out.parent.mkdir(parents=True, exist_ok=True)
    post_out.write_text(post_html, encoding="utf-8")

    articles_out = pathlib.Path(args.articles_out)
    articles_out.parent.mkdir(parents=True, exist_ok=True)
    articles_out.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "slug": entry["slug"],
                "date": entry["date"],
                "thumb": entry["thumb"],
                "replaced_existing": replaced,
                "before_count": len(existing),
                "after_count": len(merged),
            },
            ensure_ascii=False,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_slug = sub.add_parser("default-slug")
    p_slug.set_defaults(func=lambda _a: (print(default_slug_for_jst()), 0)[1])

    p_val = sub.add_parser("validate")
    p_val.add_argument("--article")
    p_val.add_argument("--dir", default="blog-evening")
    p_val.set_defaults(func=cmd_validate)

    p_build = sub.add_parser("build")
    p_build.add_argument("--article", required=True)
    p_build.add_argument("--articles-in", required=True)
    p_build.add_argument("--post-out", required=True)
    p_build.add_argument("--articles-out", required=True)
    p_build.set_defaults(func=cmd_build)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
