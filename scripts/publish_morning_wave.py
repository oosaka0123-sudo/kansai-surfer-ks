#!/usr/bin/env python3
"""Validate and build a single Kansai Surfer KS morning wave blog post (Kiyama).

Touches only the single target post HTML (.php), the matching entry in
articles.json, and sitemap.xml. Never modifies homepage HTML, spot pages,
evening forecasts, local blogs, or other posts.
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
SLUG_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-wave-today-(\d{4})(\d{2})(\d{2})$")
THUMB_RE = re.compile(r"^img/[A-Za-z0-9._-]+\.(?:png|jpe?g|webp)$")
ALLOWED_TAGS = frozenset({"p", "h2", "h3", "ul", "ol", "li", "strong", "br"})
FORBIDDEN_TEXT_RE = re.compile(r"出典|https?://|<\?", re.IGNORECASE)
OPEN_METEO_RE = re.compile(r"open[\s_-]*meteo", re.IGNORECASE)
FABRICATED_VISIT_RE = re.compile(
    r"(?:"
    r"(?:今朝|早朝|先ほど|さっき)[^。\n]{0,20}(?:チェックしてきました|見てきました|見て回りました|海に入ってきました|入水してきました)"
    r"|現地を見てきました"
    r"|実際に海へ行って"
    r"|仲間から聞きました"
    r")"
)
KIYAMA_GREETING = "おはようございます、木山です。"
SITE_ORIGIN = "https://kansai.rss7.net"
KIYAMA_FACEBOOK_URL = "https://www.facebook.com/mkkiyama"
KIYAMA_AVATAR_VERSION = "?v=20270102-photo"
KIYAMA_PROFILE_LINK_HTML = (
    '<a class="ks-writer-sns ks-writer-profile" href="/kiyama/">'
    '<i class="fa-solid fa-user"></i> 木山 誠のプロフィールを見る</a>'
)

SPOT_META = {
    "磯ノ浦": ("isonoura", "和歌山・太平洋"),
    "国府の浜": ("kounohama", "三重・太平洋"),
    "生見": ("ikumi", "高知・太平洋"),
    "小松海岸": ("komatsu", "徳島・太平洋"),
    "伊良湖ロングビーチ": ("irago", "愛知・太平洋"),
    "伊良湖": ("irago", "愛知・太平洋"),
    "静波": ("shizunami", "静岡・太平洋"),
    "浜詰": ("hamadutu", "京都・日本海"),
    "高浜": ("takahama", "福井・日本海"),
    "白兎": ("hakuto", "鳥取・日本海"),
}

SPOT_HEADING_RE = re.compile(
    r"<h3>【([^】]+)】([^<]*)</h3>",
    flags=re.S,
)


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
    return f"{cur.isoformat()}-wave-today-{cur.strftime('%Y%m%d')}"


def _validate_sources(sources: Any) -> list[dict[str, str]]:
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources must be a non-empty list of source records")
    cleaned: list[dict[str, str]] = []
    for idx, item in enumerate(sources):
        if not isinstance(item, dict):
            raise ValueError(f"sources[{idx}] must be an object")
        name = str(item.get("name") or "").strip()
        url = str(item.get("url") or "").strip()
        checked_at = str(item.get("checked_at") or "").strip()
        if not name or not url or not checked_at:
            raise ValueError(f"sources[{idx}] requires name, url, and checked_at")
        if not url.startswith(("https://", "http://")):
            raise ValueError(f"sources[{idx}].url must start with http(s)://")
        if OPEN_METEO_RE.search(name) or OPEN_METEO_RE.search(url):
            raise ValueError(f"sources[{idx}] uses forbidden Open-Meteo source")
        cleaned.append({"name": name, "url": url, "checked_at": checked_at})
    return cleaned


def validate_article(path: pathlib.Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("article JSON must be an object")

    slug = str(raw.get("slug") or "").strip()
    m = SLUG_RE.fullmatch(slug)
    if not m:
        raise ValueError(f"invalid morning wave slug: {slug!r}")
    if path.name != f"{slug}.json":
        raise ValueError(f"filename {path.name!r} does not match slug {slug!r}")

    pub_date = dt.date.fromisoformat(m.group(1))
    target_date = dt.date(int(m.group(2)), int(m.group(3)), int(m.group(4)))
    if target_date != pub_date:
        raise ValueError(
            f"target date {target_date.isoformat()} must match publish date {pub_date.isoformat()}"
        )

    expected_cms_date = pub_date.strftime("%Y.%m.%d")
    if str(raw.get("date") or "").strip() != expected_cms_date:
        raise ValueError(
            f"date must be {expected_cms_date!r}, got {raw.get('date')!r}"
        )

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
        raw.get("published_at") or f"{pub_date.isoformat()}T07:30:00+09:00"
    ).strip()

    if not title or not excerpt or not html_body:
        raise ValueError("title, excerpt, and htmlBody are required")

    for field_name, value in (("title", title), ("excerpt", excerpt), ("htmlBody", html_body)):
        if FORBIDDEN_TEXT_RE.search(value):
            raise ValueError(
                f"{field_name} contains forbidden citation/URL/PHP marker"
            )
        if OPEN_METEO_RE.search(value):
            raise ValueError(f"{field_name} references forbidden Open-Meteo")
        if FABRICATED_VISIT_RE.search(value):
            raise ValueError(f"{field_name} contains fabricated on-site visit phrasing")
        if re.search(r"\\[nrt]", value):
            raise ValueError(
                f"{field_name} contains literal escaped newline/tab sequence"
            )

    _validate_sources(raw.get("sources"))

    parser = SafeHtmlValidator()
    parser.feed(html_body)
    parser.close()
    if parser.errors:
        raise ValueError("invalid htmlBody: " + "; ".join(parser.errors[:5]))

    plain_body = re.sub(r"\s+", " ", "".join(parser.text_parts)).strip()
    if len(plain_body) < 120:
        raise ValueError("body text is unexpectedly short")
    if KIYAMA_GREETING not in plain_body:
        raise ValueError(f"body must include Kiyama greeting: {KIYAMA_GREETING!r}")

    # Public articles.json entry intentionally excludes backend-only `sources`.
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


def _enhance_spot_headings(html_body: str) -> str:
    """Attach spot detail links to morning spot headings like <h3>【磯ノ浦】...</h3>."""

    def replace(m: re.Match[str]) -> str:
        spot_name = m.group(1).strip()
        tail = m.group(2).strip()
        info = SPOT_META.get(spot_name)
        if not info:
            return m.group(0)
        spot_key, area = info
        tail_html = f'<span class="ks-spot-cond">{tail}</span>' if tail else ""
        return (
            '<div class="ks-spot-head">'
            f'<h3 class="ks-spot-title">【{spot_name}】{tail_html}</h3>'
            f'<span class="ks-spot-area">{area}</span>'
            f'<a class="ks-spot-link" href="../../{_esc(spot_key)}.html">地点詳細 →</a>'
            "</div>"
        )

    enhanced = SPOT_HEADING_RE.sub(replace, html_body)
    enhanced = re.sub(r"<p>(※[^<]+)</p>", r'<p class="ks-safety-note">\1</p>', enhanced)
    return enhanced


def _kiyama_writer_card() -> str:
    return (
        '<section class="ks-writer-card" aria-labelledby="ks-writer-heading">'
        '<p class="ks-writer-kicker">WRITER｜この記事を書いたライター</p>'
        '<div class="ks-writer-top">'
        f'<img class="ks-writer-avatar" src="../img/writer-kiyama-avatar.webp{KIYAMA_AVATAR_VERSION}" width="84" height="84" '
        'alt="木山のプロフィール画像" loading="lazy" decoding="async">'
        '<div class="ks-writer-meta">'
        '<div class="ks-writer-head">'
        '<h2 class="ks-writer-name" id="ks-writer-heading">木山</h2>'
        '<span class="ks-writer-roman">KIYAMA</span>'
        "</div>"
        '<span class="ks-writer-role">Main Forecaster / Surf Writer</span>'
        "</div></div>"
        '<ul class="ks-writer-specs">'
        "<li>所属：関西サーファーKS</li>"
        "<li>ホーム：磯ノ浦</li>"
        "<li>担当：波情報・波予報・朝刊ブログ</li>"
        "</ul>"
        '<p class="ks-writer-bio">温厚で親しみやすく、面倒見の良い関西サーファーKSのメイン予報担当。毎朝の気圧配置や風・うねりの変化を丁寧に整理し、無理のない海選びに役立つ朝刊ブログをお届けしています。</p>'
        '<div class="ks-writer-links">'
        f"{KIYAMA_PROFILE_LINK_HTML}"
        f'<a class="ks-writer-sns" href="{KIYAMA_FACEBOOK_URL}" target="_blank" rel="noopener">'
        '<i class="fa-brands fa-facebook"></i> Facebookを見る</a>'
        "</div>"
        "</section>"
    )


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
    rendered_body = _enhance_spot_headings(entry["htmlBody"])
    writer_card = _kiyama_writer_card()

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
        "</head><body>"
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
        ".article-content h3{margin:30px 0 0;padding:14px 16px;background:rgba(255,255,255,0.06);border-left:4px solid #ff6347;border-radius:10px 10px 0 0;font-size:1.12rem;}"
        ".article-content h3+p,.ks-spot-head+p{margin:0 0 24px;padding:16px 18px 20px;background:rgba(255,255,255,0.035);border:1px solid rgba(255,255,255,0.08);border-top:none;border-radius:0 0 12px 12px;line-height:1.9;}"
        ".article-content ul{margin:12px 0 24px;padding-left:22px;line-height:1.9;}"
        ".ks-spot-head{margin:26px 0 0;padding:12px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.08);border-left:4px solid #ff6347;border-radius:10px 10px 0 0;}"
        ".article-content .ks-spot-title{margin:0;padding:0;background:none;border:0;border-radius:0;font-size:1.08rem;line-height:1.4;color:#f4efe6;}"
        ".ks-spot-cond{margin-left:6px;font-weight:500;color:#7de2f5;font-size:.95rem;}"
        ".ks-spot-area{font-size:.76rem;color:#9fc6d8;padding:2px 9px;border-radius:999px;background:rgba(172,207,222,.1);border:1px solid rgba(172,207,222,.2);}"
        ".ks-spot-link{margin-left:auto;font-size:.78rem;font-weight:700;color:#7de2f5;text-decoration:none;padding:4px 10px;border-radius:999px;border:1px solid rgba(125,226,245,.38);background:rgba(125,226,245,.08);}"
        ".ks-spot-link:hover{background:#7de2f5;color:#061220;}"
        ".ks-safety-note{margin:16px 0 22px;padding:13px 15px;border-radius:12px;background:rgba(244,93,67,.1);border:1px solid rgba(244,93,67,.35);color:#f8dcd4;font-size:.88rem;line-height:1.75;}"
        ".ks-writer-card{margin:32px 0 12px;padding:18px 20px;border-radius:16px;background:linear-gradient(155deg,#0d3245 0%,#071d2b 100%);border:1px solid rgba(125,226,245,.28);box-shadow:0 12px 28px rgba(3,12,20,.34);}"
        ".ks-writer-kicker{margin:0 0 12px;color:#f45d43;font:700 .72rem/1.3 ui-monospace,monospace;letter-spacing:.14em;}"
        ".ks-writer-top{display:grid;grid-template-columns:84px minmax(0,1fr);gap:12px 16px;align-items:center;}"
        ".ks-writer-avatar{display:block;width:84px;height:84px;border-radius:14px;object-fit:cover;object-position:center top;border:2px solid rgba(125,226,245,.45);background:#061220;}"
        ".ks-writer-head{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;margin:0 0 6px;}"
        ".ks-writer-name{margin:0;padding:0;border:0;font-size:1.18rem;line-height:1.3;color:#f4efe6;}"
        ".ks-writer-roman{font:600 .72rem/1.3 ui-monospace,monospace;letter-spacing:.12em;color:#8fb5c4;}"
        ".ks-writer-role{display:inline-flex;align-items:center;padding:2px 10px;border-radius:999px;background:rgba(125,226,245,.14);border:1px solid rgba(125,226,245,.34);color:#7de2f5;font-size:.74rem;font-weight:700;}"
        ".ks-writer-specs{display:flex;flex-wrap:wrap;gap:6px;margin:13px 0 0;padding:0;list-style:none;}"
        ".ks-writer-specs li{margin:0;padding:4px 10px;border-radius:6px;background:rgba(4,16,26,.55);border:1px solid rgba(172,207,222,.16);color:#c4dde8;font-size:.76rem;}"
        ".ks-writer-bio{margin:13px 0 12px;color:#e6eef2;font-size:.92rem;line-height:1.8;}"
        ".ks-writer-links{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;}"
        ".ks-writer-sns{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;background:rgba(24,119,242,.18);border:1px solid rgba(125,180,255,.45);color:#e6f0ff;font-size:.8rem;font-weight:600;text-decoration:none;}"
        ".ks-writer-sns:hover{background:#1877f2;color:#ffffff;}"
        "@media (max-width:600px){.ks-writer-top{grid-template-columns:72px minmax(0,1fr);}.ks-writer-avatar{width:72px;height:72px;}}"
        "</style>"
        '<main class="article-wrap">'
        f'<div class="blog-meta"><span class="blog-badge hot">{cat_esc}</span>'
        f'<span class="blog-badge">{region_badge}</span>'
        f'<span class="blog-badge">{date_esc}</span></div>'
        f'<h1 class="article-title">{title_esc}</h1>'
        f'<p class="article-lead">{excerpt_esc}</p>'
        f'<figure class="article-thumb"><img src="{thumb_src}" alt="{title_esc}"></figure>'
        f'<div class="article-content">{rendered_body}</div>'
        f"{writer_card}"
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
    existing: list[dict[str, Any]],
    entry: dict[str, Any],
    *,
    allow_replace: bool = False,
) -> tuple[list[dict[str, Any]], bool]:
    if not isinstance(existing, list):
        raise ValueError("existing articles.json must be a JSON array")
    updated = list(existing)
    slug = entry["slug"]
    for idx, item in enumerate(updated):
        if isinstance(item, dict) and item.get("slug") == slug:
            if not allow_replace:
                raise ValueError(
                    f"duplicate morning slug already exists in articles.json: {slug!r} "
                    "(refusing overwrite to prevent double-posting)"
                )
            updated[idx] = entry
            return updated, True
    updated.insert(0, entry)
    return updated, False


def update_sitemap(xml_text: str, slug: str, pub_date_iso: str) -> tuple[str, bool]:
    """Add the morning post URL to sitemap.xml if not already listed."""
    if not SLUG_RE.fullmatch(slug):
        raise ValueError(f"invalid morning wave slug: {slug!r}")
    post_url = f"{SITE_ORIGIN}/blog/posts/{slug}.php"
    if f"<loc>{post_url}</loc>" in xml_text:
        return xml_text, False
    close_tag = "</urlset>"
    idx = xml_text.rfind(close_tag)
    if idx == -1:
        raise ValueError("sitemap.xml is missing closing </urlset> tag")
    entry_xml = (
        "  <url>\n"
        f"    <loc>{post_url}</loc>\n"
        f"    <lastmod>{pub_date_iso}</lastmod>\n"
        "  </url>\n"
    )
    updated = xml_text[:idx] + entry_xml + xml_text[idx:]
    return updated, True


def cmd_validate(args: argparse.Namespace) -> int:
    targets: list[pathlib.Path] = []
    if args.article:
        targets = [pathlib.Path(args.article)]
    else:
        base = pathlib.Path(args.dir)
        targets = sorted(base.glob("*-wave-today-*.json")) if base.is_dir() else []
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
    merged, replaced = merge_articles(existing, entry, allow_replace=args.allow_replace)
    post_html = render_post_html(entry, existing)

    post_out = pathlib.Path(args.post_out)
    post_out.parent.mkdir(parents=True, exist_ok=True)
    post_out.write_text(post_html, encoding="utf-8")

    articles_out = pathlib.Path(args.articles_out)
    articles_out.parent.mkdir(parents=True, exist_ok=True)
    articles_out.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    sitemap_added = False
    if args.sitemap_in and args.sitemap_out:
        pub_date_iso = entry["date"].replace(".", "-")
        xml_in = pathlib.Path(args.sitemap_in).read_text(encoding="utf-8")
        xml_out, sitemap_added = update_sitemap(xml_in, entry["slug"], pub_date_iso)
        s_out = pathlib.Path(args.sitemap_out)
        s_out.parent.mkdir(parents=True, exist_ok=True)
        s_out.write_text(xml_out, encoding="utf-8")

    print(
        json.dumps(
            {
                "slug": entry["slug"],
                "date": entry["date"],
                "thumb": entry["thumb"],
                "replaced_existing": replaced,
                "sitemap_added": sitemap_added,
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
    p_val.add_argument("--dir", default="blog-morning")
    p_val.set_defaults(func=cmd_validate)

    p_build = sub.add_parser("build")
    p_build.add_argument("--article", required=True)
    p_build.add_argument("--articles-in", required=True)
    p_build.add_argument("--post-out", required=True)
    p_build.add_argument("--articles-out", required=True)
    p_build.add_argument("--sitemap-in")
    p_build.add_argument("--sitemap-out")
    p_build.add_argument("--allow-replace", action="store_true")
    p_build.set_defaults(func=cmd_build)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
