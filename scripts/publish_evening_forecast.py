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


SPOT_META = {
    "磯ノ浦": ("isonoura", "和歌山・太平洋"),
    "国府の浜": ("kounohama", "三重・太平洋"),
    "生見": ("ikumi", "高知・太平洋"),
    "小松海岸": ("komatsu", "徳島・太平洋"),
    "伊良湖": ("irago", "愛知・太平洋"),
    "静波": ("shizunami", "静岡・太平洋"),
    "浜詰": ("hamadutu", "京都・日本海"),
    "高浜": ("takahama", "福井・日本海"),
    "白兎": ("hakuto", "鳥取・日本海"),
}
RANK_BLOCK_RE = re.compile(
    r"<h3>(\d+)位[：:]\s*([^（(<]+?)\s*(?:[（(]([^）)]+)[）)])?</h3>"
    r"((?:<p>.*?</p>)+)"
    r"<ul>((?:<li>[^<]+</li>)+)</ul>",
    flags=re.S,
)
METRIC_ITEM_RE = re.compile(r"<li>([^<：:]+)[：:]\s*([^<]+)</li>")


def _enhance_rank_cards(html_body: str) -> str:
    def replace(m: re.Match[str]) -> str:
        rank, name, area, paras, items_html = (
            m.group(1),
            m.group(2).strip(),
            (m.group(3) or "").strip(),
            m.group(4),
            m.group(5),
        )
        metrics = METRIC_ITEM_RE.findall(items_html)
        if not metrics:
            return m.group(0)
        rank_num = int(rank)
        tier = f" ks-rank-{rank_num}" if rank_num in (1, 2, 3) else ""
        info = SPOT_META.get(name)
        if not area and info:
            area = info[1]
        area_html = f'<span class="ks-rank-area">{area}</span>' if area else ""
        spot_link = (
            f'<a class="ks-rank-spot" href="../../{_esc(info[0])}.html">地点詳細 →</a>'
            if info
            else ""
        )
        body_html = paras.replace("<p>", '<p class="ks-rank-body">')
        metrics_html = "".join(
            f'<div class="ks-rank-metric"><dt>{k.strip()}</dt><dd>{v.strip()}</dd></div>'
            for k, v in metrics
        )
        return (
            f'<div class="ks-rank-card{tier}">'
            '<div class="ks-rank-head">'
            f'<span class="ks-rank-badge">{rank}位</span>'
            f'<h3 class="ks-rank-name">{name}</h3>'
            f"{area_html}{spot_link}"
            "</div>"
            f"{body_html}"
            f'<dl class="ks-rank-metrics">{metrics_html}</dl>'
            "</div>"
        )

    enhanced = RANK_BLOCK_RE.sub(replace, html_body)
    enhanced = re.sub(r"<p>(※[^<]+)</p>", r'<p class="ks-safety-note">\1</p>', enhanced)
    return enhanced


def _is_nagisa_article(entry: dict[str, Any]) -> bool:
    hay = f"{entry.get('title', '')} {entry.get('excerpt', '')} {entry.get('body', '')}"
    return "朝倉渚" in hay or "朝倉 渚" in hay or "ライター渚" in hay or "渚でした" in hay


def _nagisa_writer_card() -> str:
    return (
        '<section class="ks-writer-card" aria-labelledby="ks-writer-heading">'
        '<p class="ks-writer-kicker">WRITER｜この記事を書いたライター</p>'
        '<div class="ks-writer-top">'
        '<img class="ks-writer-avatar" src="../img/writer-nagisa-avatar.webp" width="84" height="84" '
        'alt="朝倉渚のプロフィール画像" loading="lazy" decoding="async">'
        '<div class="ks-writer-meta">'
        '<div class="ks-writer-head">'
        '<h2 class="ks-writer-name" id="ks-writer-heading">朝倉 渚</h2>'
        '<span class="ks-writer-roman">NAGISA ASAKURA</span>'
        "</div>"
        '<span class="ks-writer-role">専属モデル・公式ライター</span>'
        "</div></div>"
        '<ul class="ks-writer-specs">'
        "<li>大阪府堺市出身（大阪市内在住）</li>"
        "<li>ホーム：磯ノ浦</li>"
        "<li>サーフィン歴8年・レギュラー</li>"
        "<li>27歳（7月17日生）</li>"
        "</ul>"
        '<p class="ks-writer-bio">「いい波の日も、そうじゃない日も、海が好き。」大阪生まれ・大阪育ち。ホワイトのハイエースで和歌山・三重・四国・日本海まで波を求めて走り回りながら、関西サーファーKSで波予想をお届けしています。</p>'
        '<p class="ks-writer-note">※ 朝倉渚は関西サーファーKSのAIバーチャルモデルです（プロフィール・経歴はキャラクター設定、画像はAI生成・加工を含みます）。</p>'
        "</section>"
    )


def render_post_html(entry: dict[str, Any], existing_articles: list[dict[str, Any]]) -> str:
    title_esc = _esc(entry["title"])
    excerpt_esc = _esc(entry["excerpt"])
    cat_esc = _esc(entry["category"])
    region_badge = _esc(entry["region"] or "全スポット")
    date_esc = _esc(entry["date"])
    thumb_src = _esc("../" + entry["thumb"])
    related = _related_cards_html(existing_articles, entry["slug"])
    rendered_body = _enhance_rank_cards(entry["htmlBody"])
    writer_card = _nagisa_writer_card() if _is_nagisa_article(entry) else ""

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
        ".ks-safety-note{margin:16px 0 22px;padding:13px 15px;border-radius:12px;background:rgba(244,93,67,.1);border:1px solid rgba(244,93,67,.35);color:#f8dcd4;font-size:.88rem;line-height:1.75;}"
        ".ks-rank-card{margin:16px 0;padding:16px 18px 15px;border-radius:14px;background:linear-gradient(160deg,#0c3041 0%,#071f2d 100%);border:1px solid rgba(172,207,222,.22);border-left:4px solid rgba(125,226,245,.65);box-shadow:0 10px 24px rgba(3,12,20,.28);}"
        ".ks-rank-card.ks-rank-1{border-left-color:#f2be5c;border-color:rgba(242,190,92,.45);background:linear-gradient(160deg,#123544 0%,#08202e 100%);}"
        ".ks-rank-card.ks-rank-2{border-left-color:#cadde8;border-color:rgba(202,221,232,.36);}"
        ".ks-rank-card.ks-rank-3{border-left-color:#e89268;border-color:rgba(232,146,104,.38);}"
        ".ks-rank-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;padding-bottom:11px;border-bottom:1px solid rgba(172,207,222,.16);}"
        ".ks-rank-badge{display:inline-flex;align-items:center;justify-content:center;min-width:44px;padding:3px 10px;border-radius:999px;font:700 .8rem/1.3 ui-monospace,monospace;background:rgba(125,226,245,.16);color:#7de2f5;border:1px solid rgba(125,226,245,.4);}"
        ".ks-rank-1 .ks-rank-badge{background:#f2be5c;color:#061220;border-color:#f2be5c;}"
        ".ks-rank-2 .ks-rank-badge{background:#cadde8;color:#061220;border-color:#cadde8;}"
        ".ks-rank-3 .ks-rank-badge{background:#e89268;color:#061220;border-color:#e89268;}"
        ".article-content .ks-rank-name{margin:0;padding:0;background:none;border:0;border-radius:0;font-size:1.12rem;line-height:1.35;color:#f4efe6;}"
        ".ks-rank-area{font-size:.8rem;color:#9fc6d8;padding:2px 9px;border-radius:999px;background:rgba(172,207,222,.1);border:1px solid rgba(172,207,222,.2);}"
        ".ks-rank-spot{margin-left:auto;font-size:.8rem;font-weight:700;color:#7de2f5;text-decoration:none;padding:4px 10px;border-radius:999px;border:1px solid rgba(125,226,245,.38);background:rgba(125,226,245,.08);}"
        ".ks-rank-spot:hover{background:#7de2f5;color:#061220;}"
        ".article-content .ks-rank-body{margin:12px 0 14px;padding:0;background:none;border:0;color:#f4efe6;font-size:.96rem;line-height:1.85;}"
        ".ks-rank-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:0;padding:10px;border-radius:10px;background:rgba(4,16,26,.52);border:1px solid rgba(172,207,222,.15);}"
        ".ks-rank-metric{min-width:0;padding:6px 8px;border-radius:8px;background:rgba(12,44,60,.5);}"
        ".ks-rank-metric dt{margin:0 0 3px;font-size:.72rem;font-weight:700;color:#7de2f5;}"
        ".ks-rank-metric dd{margin:0;font-size:.86rem;font-weight:600;line-height:1.45;color:#f4efe6;overflow-wrap:anywhere;}"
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
        ".ks-writer-note{margin:12px 0 0;padding-top:10px;border-top:1px solid rgba(172,207,222,.14);color:#8fb5c4;font-size:.74rem;line-height:1.6;}"
        "@media (max-width:600px){.ks-rank-metrics{grid-template-columns:1fr;gap:6px;}.ks-rank-metric{display:grid;grid-template-columns:88px 1fr;align-items:baseline;gap:8px;}.ks-writer-top{grid-template-columns:72px minmax(0,1fr);}.ks-writer-avatar{width:72px;height:72px;}}"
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


def remove_article(
    existing: list[dict[str, Any]], slug: str
) -> tuple[list[dict[str, Any]], bool]:
    if not isinstance(existing, list):
        raise ValueError("articles.json must be a JSON array")
    clean_slug = str(slug or "").strip()
    if not SLUG_RE.fullmatch(clean_slug):
        raise ValueError(f"invalid evening forecast slug: {clean_slug!r}")
    updated = [
        item
        for item in existing
        if not (isinstance(item, dict) and item.get("slug") == clean_slug)
    ]
    removed = len(updated) != len(existing)
    if len(existing) - len(updated) > 1:
        raise ValueError(f"unexpected multiple entries matched slug {clean_slug!r}")
    return updated, removed


def cmd_remove(args: argparse.Namespace) -> int:
    existing = json.loads(pathlib.Path(args.articles_in).read_text(encoding="utf-8"))
    updated, removed = remove_article(existing, args.slug)
    articles_out = pathlib.Path(args.articles_out)
    articles_out.parent.mkdir(parents=True, exist_ok=True)
    articles_out.write_text(
        json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "slug": args.slug,
                "removed": removed,
                "before_count": len(existing),
                "after_count": len(updated),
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

    p_remove = sub.add_parser("remove")
    p_remove.add_argument("--slug", required=True)
    p_remove.add_argument("--articles-in", required=True)
    p_remove.add_argument("--articles-out", required=True)
    p_remove.set_defaults(func=cmd_remove)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
