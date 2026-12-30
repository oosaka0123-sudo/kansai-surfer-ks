#!/usr/bin/env python3
"""Build Phase 1 static preview for Kansai Surfer KS exclusive writer wave forecasts.

Mirrors the Tohoku Surfer TS Yukino wave forecast layout:
- 2.5D anime hero image + date/#1 headline overlay (1200x675 WebP, random per-spot photo)
- Safety notice (offshore model estimate disclaimer & local condition check)
- Structured BEST9 ranking cards (1-3 gold/silver/bronze tiers, spot detail link, 3-metric bar)
- Optional wider-area extra notes (Hokuriku / Shimane / Shimanto)
- Exclusive model & writer profile card at article footer
- Horizontal related article cards
- Source URL box intentionally hidden (no raw URLs or 出典 block rendered)

Output goes only to ks-writer-forecast/dist/ (deployed to nami.rss7.net/writer-forecast/ in Phase 1).
Never touches production /kansai/ files or existing evening-forecast workflows.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import pathlib
import re
import shutil
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent
ARTICLES_DIR = ROOT / "articles"
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"

sys.path.insert(0, str(ROOT))
import make_hero_webp  # noqa: E402

E = html.escape
JST = dt.timezone(dt.timedelta(hours=9))
JP_WEEKDAYS = "月火水木金土日"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FORBIDDEN_TEXT_RE = re.compile(r"出典|https?://|<\?", re.IGNORECASE)

SITE_ORIGIN = "https://kansai.rss7.net"
PREVIEW_ORIGIN = "https://nami.rss7.net/writer-forecast"
BRAND = "関西サーファーKS"

# 定番9地点（daily_wave_snapshot.py / build_morning_official_context.py と完全一致）
SPOTS: tuple[tuple[str, str, str], ...] = (
    ("isonoura", "磯ノ浦", "和歌山・太平洋"),
    ("kounohama", "国府の浜", "三重・太平洋"),
    ("ikumi", "生見", "高知・太平洋"),
    ("komatsu", "小松海岸", "徳島・太平洋"),
    ("irago", "伊良湖", "愛知・太平洋"),
    ("shizunami", "静波", "静岡・太平洋"),
    ("hamadutu", "浜詰", "京都・日本海"),
    ("takahama", "高浜", "福井・日本海"),
    ("hakuto", "白兎", "鳥取・日本海"),
)
SPOT_BY_NAME = {name: (key, area) for key, name, area in SPOTS}
SPOT_BY_KEY = {key: (name, area) for key, name, area in SPOTS}

WRITER = {
    "name": "朝倉 渚",
    "kana": "あさくら なぎさ",
    "roman": "NAGISA ASAKURA",
    "role": "専属モデル・公式ライター",
    "catchphrase": "いい波の日も、そうじゃない日も、海が好き。",
    "age": "27歳（7月17日生）",
    "birthday": "7月17日",
    "origin": "大阪府堺市出身",
    "residence": "大阪市内",
    "height": "163cm",
    "blood_type": "O型",
    "home": "磯ノ浦",
    "favorite_spots": "国府の浜・生見・伊良湖",
    "favorite_wave": "コシ〜ムネの面ツル",
    "experience": "サーフィン歴8年・レギュラー",
    "board": "ショートボード 5'7\"",
    "hobby": "サーフィン・旅行・カフェ巡り・写真",
    "personality": "明るく自然体、少し負けず嫌い",
    "favorite_food": "たこ焼き・海鮮丼・アサイーボウル",
    "car": "ホワイトのハイエース",
    "duties": "波情報・地域ブログ・SNS・モデル",
    "bio": (
        "大阪生まれ、大阪育ち。19歳の夏に磯ノ浦でサーフィンに出会い、気づけば8年。"
        "ホワイトのハイエースで和歌山・三重・四国・日本海まで波を求めて走り回りながら、"
        "関西サーファーKSで波情報や海のある暮らしをお届けしています。"
    ),
    "intro_paragraphs": (
        "はじめまして！関西サーファーKSの朝倉渚です。",
        "大阪生まれ、大阪育ち。19歳の夏、友達に誘われて行った磯ノ浦でサーフィンに出会いました。",
        "最初は立つことすらできなかったのに、初めて波に乗れた瞬間の感動が忘れられず、気がつけば8年。",
        "今では早朝に大阪を出発して、和歌山、三重、四国、日本海まで、波を求めて走り回っています。",
        "海上がりのご飯や、帰り道に見つけた小さなカフェも、私にとってはサーフィンの楽しみのひとつ。",
        "関西サーファーKSでは、波情報はもちろん、海のある暮らしや地域の魅力も、私らしい目線でお届けしていきます。",
        "海で会ったら、気軽に声をかけてくださいね！",
    ),
    "ai_note": (
        "※ 朝倉渚は関西サーファーKSのAIバーチャルモデルです"
        "（プロフィール・経歴はキャラクター設定、画像はAI生成・加工を含みます）。"
    ),
}

REQUIRED_FIELDS = ("title", "slug", "publish_at", "description", "status", "top_spot", "hero_title")


class ArticleError(ValueError):
    pass


def _parse_value(raw: str) -> Any:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        return [v.strip() for v in raw[1:-1].split(",") if v.strip()]
    return raw


def parse_article(path: pathlib.Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    m = re.fullmatch(r"---\n(.*?)\n---\n(.*)", text, flags=re.S)
    if not m:
        raise ArticleError(f"{path.name}: front matter block missing")
    meta: dict[str, Any] = {}
    for line in m.group(1).split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, raw = line.partition(":")
        if not sep or not re.fullmatch(r"[a-z_]+", key):
            raise ArticleError(f"{path.name}: invalid front matter line {line!r}")
        meta[key] = _parse_value(raw)

    missing = [k for k in REQUIRED_FIELDS if not meta.get(k)]
    if missing:
        raise ArticleError(f"{path.name}: missing required fields: {', '.join(missing)}")
    if meta["status"] not in ("draft", "published"):
        raise ArticleError(f"{path.name}: status must be draft or published")
    if not SLUG_RE.fullmatch(meta["slug"]):
        raise ArticleError(f"{path.name}: invalid slug {meta['slug']!r}")
    if meta["top_spot"] not in SPOT_BY_KEY:
        raise ArticleError(f"{path.name}: unknown top_spot {meta['top_spot']!r}")

    try:
        stamp = dt.datetime.fromisoformat(meta["publish_at"])
    except ValueError as exc:
        raise ArticleError(f"{path.name}: publish_at is not ISO 8601") from exc
    if stamp.tzinfo is None:
        raise ArticleError(f"{path.name}: publish_at needs timezone (+09:00)")
    meta["publish_at"] = stamp

    tags = meta.get("tags") or ["波予報", "関西全域"]
    meta["tags"] = [tags] if isinstance(tags, str) else tags
    body = m.group(2).strip()

    for field_name, val in (("title", meta["title"]), ("description", meta["description"]), ("body", body)):
        if FORBIDDEN_TEXT_RE.search(val):
            raise ArticleError(f"{path.name}: {field_name} contains forbidden 出典/URL/PHP marker")

    if not ("目安" in body and ("現地" in body or "注意報" in body)):
        raise ArticleError(f"{path.name}: body must include a safety/estimate disclaimer")

    meta["body"] = body
    meta["file"] = path.name
    return meta


def load_articles(directory: pathlib.Path = ARTICLES_DIR) -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    if directory.is_dir():
        for p in sorted(directory.glob("*.md")):
            if p.name.startswith("_") or p.name.lower() == "readme.md":
                continue
            art = parse_article(p)
            if art["status"] == "published":
                posts.append(art)
    slugs = [a["slug"] for a in posts]
    if len(slugs) != len(set(slugs)):
        raise ArticleError("duplicate article slug")
    return sorted(posts, key=lambda a: (a["publish_at"], a["slug"]), reverse=True)


def jst_date(stamp: dt.datetime) -> str:
    d = stamp.astimezone(JST)
    return f"{d.year}年{d.month}月{d.day}日"


def jst_date_weekday(stamp: dt.datetime) -> str:
    d = stamp.astimezone(JST)
    return f"{d.year}年{d.month}月{d.day}日（{JP_WEEKDAYS[d.weekday()]}）"


def _inline(text: str) -> str:
    out: list[str] = []
    pos = 0
    for m in re.finditer(r"\*\*([^*]+)\*\*", text):
        out.append(E(text[pos:m.start()]))
        out.append(f"<strong>{E(m.group(1))}</strong>")
        pos = m.end()
    out.append(E(text[pos:]))
    return "".join(out)


def render_markdown(text: str) -> str:
    blocks: list[str] = []
    para: list[str] = []
    items: list[str] = []
    kind: str | None = None

    def flush() -> None:
        nonlocal para, items, kind
        if para:
            joined = "<br>".join(_inline(x) for x in para)
            if para[0].startswith("※"):
                blocks.append(f'<p class="ks-safety-note">{joined}</p>')
            else:
                blocks.append(f"<p>{joined}</p>")
        if items:
            blocks.append(f"<{kind}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{kind}>")
        para, items, kind = [], [], None

    for line in text.split("\n"):
        stripped = line.strip()
        heading = re.fullmatch(r"(#{2,3})\s+(.+)", stripped)
        bullet = re.fullmatch(r"[-*]\s+(.+)", stripped)
        number = re.fullmatch(r"\d+\.\s+(.+)", stripped)
        if not stripped:
            flush()
        elif heading:
            flush()
            level = len(heading.group(1))
            blocks.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
        elif bullet or number:
            want = "ul" if bullet else "ol"
            if para or (kind and kind != want):
                flush()
            kind = want
            items.append((bullet or number).group(1))
        else:
            if items:
                flush()
            para.append(stripped)
    flush()
    return "".join(blocks)


RANK_BLOCK_RE = re.compile(
    r"<h3>(\d+)位[：:]\s*([^（(<]+?)\s*(?:[（(]([^）)]+)[）)])?</h3>"
    r"((?:<p>.*?</p>)+)"
    r"<ul>((?:<li>[^<]+</li>)+)</ul>",
    flags=re.S,
)
METRIC_ITEM_RE = re.compile(r"<li>([^<：:]+)[：:]\s*([^<]+)</li>")


def enhance_rank_cards(html_body: str) -> tuple[str, int]:
    """Turn ranked BEST9 blocks into Tohoku-style structured cards with spot detail links."""
    count = 0

    def replace(m: re.Match[str]) -> str:
        nonlocal count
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
        count += 1
        rank_num = int(rank)
        tier = f" ks-rank-{rank_num}" if rank_num in (1, 2, 3) else ""
        spot_info = SPOT_BY_NAME.get(name)
        if not area and spot_info:
            area = spot_info[1]
        area_html = f'<span class="ks-rank-area">{area}</span>' if area else ""
        spot_link = ""
        if spot_info:
            spot_key = spot_info[0]
            spot_link = (
                f'<a class="ks-rank-spot" href="{SITE_ORIGIN}/{E(spot_key, quote=True)}.html" '
                f'rel="noopener">地点詳細 →</a>'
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

    return RANK_BLOCK_RE.sub(replace, html_body), count


BASE_CSS = """
:root{--bg:#061220;--panel:#0a2736;--ink:#f4efe6;--muted:#9fc6d8;--accent:#7de2f5;--coral:#f45d43;--line:rgba(172,207,222,.22)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:400 16px/1.8 'Noto Sans JP',system-ui,-apple-system,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--accent)}
header.ks-top{position:sticky;top:0;z-index:20;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 14px;
padding:10px 16px;background:rgba(6,18,32,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.ks-brand{display:inline-flex;align-items:center;gap:8px;color:var(--ink);text-decoration:none;font-weight:800;letter-spacing:.02em;white-space:nowrap}
.ks-brand-mark{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:8px;
background:linear-gradient(135deg,#0f4c64,#177d99);color:#fff;font:800 .84rem/1 ui-monospace,monospace;flex:none}
.ks-preview-pill{padding:3px 10px;border-radius:999px;background:rgba(244,93,67,.16);border:1px solid rgba(244,93,67,.48);
color:#ffb09f;font-size:.72rem;font-weight:700;letter-spacing:.04em;white-space:nowrap}
.ks-nav{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;font-size:.84rem}
.ks-nav a{color:var(--muted);text-decoration:none;font-weight:600;white-space:nowrap}
.ks-nav a:hover,.ks-nav a:focus-visible{color:var(--accent)}
main.ks-main{max-width:860px;margin:0 auto;padding:22px 16px 56px;min-width:0}
footer.ks-foot{border-top:1px solid var(--line);padding:24px 16px;text-align:center;color:var(--muted);font-size:.82rem}
footer.ks-foot a{color:var(--accent);text-decoration:none}

/* Featured Wave Hero (same pattern as Tohoku ts-wave-hero) */
.ks-wave-hero{margin:0 0 24px;border-radius:16px;overflow:hidden;border:1px solid rgba(125,226,245,.34);
background:linear-gradient(160deg,#0c3142 0%,#061826 100%);box-shadow:0 16px 36px rgba(3,12,20,.42)}
.ks-wave-hero-link{display:block;color:var(--ink);text-decoration:none}
.ks-wave-hero-media{position:relative;aspect-ratio:16/9;overflow:hidden;background:#04101a}
.ks-wave-hero-media img{display:block;width:100%;height:100%;object-fit:cover;transition:transform .35s ease}
.ks-wave-hero-link:hover .ks-wave-hero-media img{transform:scale(1.02)}
.ks-wave-hero-bar{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:15px 18px}
.ks-wave-hero-copy{min-width:0;display:flex;flex-direction:column;gap:6px}
.ks-wave-hero-meta{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:.78rem;color:var(--muted)}
.ks-wave-hero-kicker{display:inline-flex;align-items:center;gap:6px;color:var(--coral);font:700 .74rem/1 ui-monospace,monospace;letter-spacing:.12em}
.ks-wave-hero-kicker::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--coral);box-shadow:0 0 0 3px rgba(244,93,67,.22)}
.ks-wave-hero-title{font-size:clamp(.98rem,2.4vw,1.18rem);line-height:1.45;color:var(--ink);overflow-wrap:anywhere}
.ks-wave-hero-cta{flex:none;display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:0 16px;
border-radius:999px;border:1px solid rgba(125,226,245,.55);background:rgba(125,226,245,.1);color:var(--accent);font-size:.86rem;font-weight:700;white-space:nowrap}
.ks-wave-hero-link:hover .ks-wave-hero-cta{background:var(--accent);border-color:var(--accent);color:#061220}

/* Article Header & Safety Notice */
article h1{margin:0 0 10px;font-size:clamp(1.38rem,3.6vw,1.88rem);line-height:1.4;color:var(--ink)}
.ks-article-meta{margin:0 0 14px;color:var(--muted);font-size:.84rem;display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center}
.ks-pill{display:inline-flex;align-items:center;padding:2px 9px;border-radius:999px;border:1px solid rgba(172,207,222,.34);color:#c9e1ec;font-size:.74rem;line-height:1.4}
.ks-article-cover{margin:16px 0 22px}
.ks-article-cover img{display:block;width:100%;height:auto;border-radius:14px;border:1px solid var(--line)}
.ks-article-cover figcaption{margin-top:8px;font-size:.82rem;color:var(--muted)}
.ks-safety-note{margin:16px 0 22px;padding:13px 15px;border-radius:12px;background:rgba(244,93,67,.09);
border:1px solid rgba(244,93,67,.34);color:#f8dcd4;font-size:.86rem;line-height:1.7}
article>h2{margin:30px 0 14px;padding:0 0 8px 12px;border-left:4px solid var(--accent);
border-bottom:1px solid rgba(172,207,222,.2);font-size:1.18rem;line-height:1.45;color:var(--ink)}

/* Structured Ranking Cards (Tohoku ts-rank-card parity) */
.ks-rank-card{margin:16px 0;padding:16px 18px 15px;border-radius:14px;
background:linear-gradient(160deg,#0c3041 0%,#071f2d 100%);
border:1px solid rgba(172,207,222,.22);border-left:4px solid rgba(125,226,245,.65);
box-shadow:0 10px 24px rgba(3,12,20,.28)}
.ks-rank-card.ks-rank-1{border-left-color:#f2be5c;border-color:rgba(242,190,92,.45);
background:linear-gradient(160deg,#123544 0%,#08202e 100%)}
.ks-rank-card.ks-rank-2{border-left-color:#cadde8;border-color:rgba(202,221,232,.36)}
.ks-rank-card.ks-rank-3{border-left-color:#e89268;border-color:rgba(232,146,104,.38)}
.ks-rank-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;padding-bottom:11px;border-bottom:1px solid rgba(172,207,222,.16)}
.ks-rank-badge{display:inline-flex;align-items:center;justify-content:center;min-width:44px;padding:3px 10px;border-radius:999px;
font:700 .8rem/1.3 ui-monospace,monospace;letter-spacing:.04em;background:rgba(125,226,245,.16);color:var(--accent);border:1px solid rgba(125,226,245,.4)}
.ks-rank-1 .ks-rank-badge{background:#f2be5c;color:#061220;border-color:#f2be5c}
.ks-rank-2 .ks-rank-badge{background:#cadde8;color:#061220;border-color:#cadde8}
.ks-rank-3 .ks-rank-badge{background:#e89268;color:#061220;border-color:#e89268}
.ks-rank-name{margin:0;font-size:1.15rem;line-height:1.35;color:var(--ink)}
.ks-rank-area{font-size:.82rem;color:var(--muted);padding:2px 9px;border-radius:999px;background:rgba(172,207,222,.1);border:1px solid rgba(172,207,222,.2)}
.ks-rank-spot{margin-left:auto;font-size:.8rem;font-weight:700;color:var(--accent);text-decoration:none;
padding:4px 10px;border-radius:999px;border:1px solid rgba(125,226,245,.38);background:rgba(125,226,245,.08)}
.ks-rank-spot:hover{background:var(--accent);color:#061220}
.ks-rank-body{margin:12px 0 14px;color:var(--ink);font-size:.96rem;line-height:1.85}
.ks-rank-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:0;padding:10px;
border-radius:10px;background:rgba(4,16,26,.52);border:1px solid rgba(172,207,222,.15)}
.ks-rank-metric{min-width:0;padding:6px 8px;border-radius:8px;background:rgba(12,44,60,.5)}
.ks-rank-metric dt{margin:0 0 3px;font-size:.72rem;font-weight:700;letter-spacing:.06em;color:var(--accent)}
.ks-rank-metric dd{margin:0;font-size:.86rem;font-weight:600;line-height:1.45;color:var(--ink);overflow-wrap:anywhere}

/* Exclusive Model & Writer Card (Tohoku ts-writer-card parity) */
.ks-writer-card{margin:30px 0 24px;padding:18px 20px;border-radius:16px;
background:linear-gradient(155deg,#0d3245 0%,#071d2b 100%);
border:1px solid rgba(125,226,245,.28);box-shadow:0 12px 28px rgba(3,12,20,.34)}
.ks-writer-kicker{margin:0 0 12px;color:var(--coral);font:700 .72rem/1.3 ui-monospace,monospace;letter-spacing:.14em}
.ks-writer-top{display:grid;grid-template-columns:84px minmax(0,1fr);gap:12px 16px;align-items:center}
.ks-writer-avatar{display:block;width:84px;height:84px;border-radius:14px;object-fit:cover;object-position:center top;
border:2px solid rgba(125,226,245,.45);background:#061220}
.ks-writer-head{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;margin:0 0 6px}
.ks-writer-name{margin:0;padding:0;border:0;font-size:1.18rem;line-height:1.3;color:var(--ink)}
.ks-writer-roman{font:600 .72rem/1.3 ui-monospace,monospace;letter-spacing:.12em;color:#8fb5c4}
.ks-writer-role{display:inline-flex;align-items:center;padding:2px 10px;border-radius:999px;
background:rgba(125,226,245,.14);border:1px solid rgba(125,226,245,.34);color:var(--accent);font-size:.74rem;font-weight:700}
.ks-writer-specs{display:flex;flex-wrap:wrap;gap:6px;margin:13px 0 0;padding:0;list-style:none}
.ks-writer-specs li{margin:0;padding:4px 10px;border-radius:6px;background:rgba(4,16,26,.55);
border:1px solid rgba(172,207,222,.16);color:#c4dde8;font-size:.76rem}
.ks-writer-bio{margin:13px 0 14px;color:#e6eef2;font-size:.92rem;line-height:1.8}
.ks-writer-link{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 18px;border-radius:999px;
border:1px solid rgba(125,226,245,.55);background:rgba(125,226,245,.1);color:var(--accent);font-size:.86rem;font-weight:700;text-decoration:none}
.ks-writer-link:hover{background:var(--accent);border-color:var(--accent);color:#061220}
.ks-writer-note{margin:14px 0 0;padding-top:10px;border-top:1px solid rgba(172,207,222,.14);color:#8fb5c4;font-size:.74rem;line-height:1.6}

/* Horizontal Related & Index Article Cards (16:9 uncropped thumbnail) */
.ks-rel-list{list-style:none;margin:14px 0 0;padding:0;display:grid;gap:14px}
.ks-rel-list li{margin:0}
.ks-rel-card{display:grid;grid-template-columns:240px minmax(0,1fr);align-items:center;
border-radius:12px;overflow:hidden;border:1px solid var(--line);
background:linear-gradient(155deg,#0b2d3e 0%,#061a26 100%);color:var(--ink);text-decoration:none;transition:border-color .2s ease}
.ks-rel-card:hover,.ks-rel-card:focus-visible{border-color:var(--accent)}
.ks-rel-thumb{position:relative;display:block;aspect-ratio:16/9;background:#061220;overflow:hidden}
.ks-rel-thumb img{display:block;width:100%;height:100%;object-fit:cover;transition:transform .35s ease}
.ks-rel-card:hover .ks-rel-thumb img{transform:scale(1.03)}
.ks-rel-body{min-width:0;display:flex;flex-direction:column;justify-content:center;gap:6px;padding:12px 15px}
.ks-rel-meta{display:flex;flex-wrap:wrap;align-items:center;gap:5px 7px;font-size:.76rem;color:var(--muted)}
.ks-rel-title{display:block;font-size:.96rem;font-weight:700;line-height:1.5;color:var(--ink);overflow-wrap:anywhere}
.ks-rel-card:hover .ks-rel-title{color:var(--accent)}

/* Profile page */
.ks-profile-hero{display:grid;grid-template-columns:240px minmax(0,1fr);gap:24px;align-items:center;
padding:22px;border-radius:18px;background:var(--panel);border:1px solid var(--line)}
.ks-profile-hero img{width:100%;aspect-ratio:1;border-radius:14px;object-fit:cover;border:2px solid rgba(125,226,245,.45)}
.ks-profile-list{margin:20px 0 0;border:1px solid var(--line);border-radius:12px;background:var(--panel);padding:8px 18px}
.ks-profile-list>div{display:grid;grid-template-columns:120px minmax(0,1fr);gap:8px;padding:12px 0;border-bottom:1px solid var(--line)}
.ks-profile-list>div:last-child{border-bottom:0}
.ks-profile-list dt{color:var(--muted);font-size:.86rem}
.ks-profile-list dd{margin:0;font-weight:600}

@media (max-width:600px){
  header.ks-top{padding:10px 14px;gap:8px}
  .ks-nav{width:100%;justify-content:flex-start;gap:10px 14px;padding-top:8px;border-top:1px solid rgba(172,207,222,.14)}
  .ks-rel-card{grid-template-columns:1fr;align-items:stretch}
  .ks-rel-thumb{width:100%;aspect-ratio:16/9}
  .ks-rel-body{padding:12px 14px 14px}
  .ks-rel-title{font-size:.94rem}
  .ks-wave-hero-bar{flex-direction:column;align-items:stretch}
  .ks-wave-hero-cta{width:100%}
  .ks-rank-card{padding:14px}
  .ks-rank-metrics{grid-template-columns:1fr;gap:6px}
  .ks-rank-metric{display:grid;grid-template-columns:92px 1fr;align-items:baseline;gap:8px}
  .ks-writer-top{grid-template-columns:72px minmax(0,1fr)}
  .ks-writer-avatar{width:72px;height:72px}
  .ks-writer-link{width:100%}
  .ks-profile-hero{grid-template-columns:1fr}
}
"""


def layout_page(title: str, description: str, body_html: str, rel_root: str, extra_head: str = "") -> str:
    return (
        '<!DOCTYPE html><html lang="ja"><head><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="robots" content="noindex,nofollow">'
        f"<title>{E(title)} | {BRAND}</title>"
        f'<meta name="description" content="{E(description, quote=True)}">'
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;600;700;800&display=swap" rel="stylesheet">'
        f"<style>{BASE_CSS}</style>{extra_head}</head><body>"
        '<header class="ks-top">'
        f'<a class="ks-brand" href="{rel_root}index.html">'
        '<span class="ks-brand-mark">KS</span><span>関西サーファーKS</span></a>'
        '<nav class="ks-nav">'
        f'<a href="{rel_root}index.html">波予想一覧</a>'
        f'<a href="{rel_root}profile/index.html">ライター紹介</a>'
        f'<a href="{SITE_ORIGIN}/" rel="noopener">本番KSへ</a>'
        '<span class="ks-preview-pill">Phase 1 検証</span>'
        "</nav></header>"
        f'<main class="ks-main">{body_html}</main>'
        '<footer class="ks-foot">'
        f'<p>{BRAND} 専属モデル・ライター毎日波予想（Phase 1: nami.rss7.net 先行検証）</p>'
        f'<p><a href="{rel_root}index.html">波予想一覧</a> ｜ '
        f'<a href="{rel_root}profile/index.html">朝倉渚プロフィール</a> ｜ '
        f'<a href="{SITE_ORIGIN}/" rel="noopener">関西サーファーKS 本番トップ</a></p>'
        "</footer></body></html>"
    )


def writer_card_html(rel_root: str) -> str:
    return (
        '<section class="ks-writer-card" aria-labelledby="ks-writer-heading">'
        '<p class="ks-writer-kicker">WRITER｜この記事を書いたライター</p>'
        '<div class="ks-writer-top">'
        f'<img class="ks-writer-avatar" src="{rel_root}assets/writer/avatar.webp" width="84" height="84" '
        f'alt="{E(WRITER["name"])}のプロフィール画像" loading="lazy" decoding="async">'
        '<div class="ks-writer-meta">'
        '<div class="ks-writer-head">'
        f'<h2 class="ks-writer-name" id="ks-writer-heading">{E(WRITER["name"])}</h2>'
        f'<span class="ks-writer-roman">{E(WRITER["roman"])}</span>'
        "</div>"
        f'<span class="ks-writer-role">{E(WRITER["role"])}</span>'
        "</div></div>"
        '<ul class="ks-writer-specs">'
        f'<li>{E(WRITER["origin"])}</li>'
        f'<li>ホーム：{E(WRITER["home"])}</li>'
        f'<li>{E(WRITER["experience"])}</li>'
        f'<li>{E(WRITER["age"])}</li>'
        "</ul>"
        f'<p class="ks-writer-bio">{E(WRITER["bio"])}</p>'
        f'<a class="ks-writer-link" href="{rel_root}profile/index.html">詳しいプロフィールを見る →</a>'
        f'<p class="ks-writer-note">{E(WRITER["ai_note"])}</p>'
        "</section>"
    )


def horizontal_cards_html(posts: list[dict[str, Any]], href_prefix: str, img_prefix: str) -> str:
    items: list[str] = []
    for p in posts:
        slug = E(p["slug"], quote=True)
        iso_date = p["publish_at"].astimezone(JST).date().isoformat()
        pills = "".join(f'<span class="ks-pill">{E(t)}</span>' for t in p["tags"][:2])
        items.append(
            f'<li><a class="ks-rel-card" href="{href_prefix}{slug}/index.html">'
            f'<span class="ks-rel-thumb"><img src="{img_prefix}{slug}/cover.webp" alt="" width="1200" height="675" loading="lazy" decoding="async"></span>'
            '<span class="ks-rel-body">'
            '<span class="ks-rel-meta">'
            f'<time datetime="{iso_date}">{jst_date_weekday(p["publish_at"])}</time>{pills}'
            "</span>"
            f'<strong class="ks-rel-title">{E(p["title"])}</strong>'
            "</span></a></li>"
        )
    return f'<ul class="ks-rel-list">{"".join(items)}</ul>'


def render_article_page(article: dict[str, Any], all_posts: list[dict[str, Any]]) -> str:
    rendered_body, _rank_count = enhance_rank_cards(render_markdown(article["body"]))
    related = [p for p in all_posts if p["slug"] != article["slug"]][:5]
    alt = E(article.get("image_alt") or article["title"], quote=True)
    pills = "".join(f'<span class="ks-pill">{E(t)}</span>' for t in article["tags"])
    iso_pub = article["publish_at"].isoformat()

    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": article["title"],
        "description": article["description"],
        "datePublished": iso_pub,
        "author": {"@type": "Person", "name": WRITER["name"]},
        "publisher": {"@type": "Organization", "name": BRAND},
    }
    extra_head = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"

    body = (
        f'<article><h1>{E(article["title"])}</h1>'
        f'<p class="ks-article-meta"><time datetime="{iso_pub}">{jst_date_weekday(article["publish_at"])}</time>{pills}</p>'
        '<figure class="ks-article-cover">'
        f'<img src="cover.webp" alt="{alt}" width="1200" height="675" loading="eager" decoding="async">'
        '<figcaption>※ イメージ画像（実際の当日の海況・ブレイクサイズではありません）</figcaption>'
        "</figure>"
        f"{rendered_body}"
        f"{writer_card_html('../../')}"
    )
    if related:
        body += (
            '<section class="related-articles"><h2>関連記事｜関西波予想</h2>'
            + horizontal_cards_html(related, href_prefix="../", img_prefix="../")
            + "</section>"
        )
    body += '</article><p style="margin-top:24px"><a href="../../index.html">← 波予想一覧へ戻る</a></p>'
    return layout_page(article["title"], article["description"], body, "../../", extra_head=extra_head)


def render_index_page(posts: list[dict[str, Any]]) -> str:
    hero_html = ""
    if posts:
        latest = posts[0]
        slug = E(latest["slug"], quote=True)
        iso_date = latest["publish_at"].astimezone(JST).date().isoformat()
        alt = E(latest.get("image_alt") or latest["title"], quote=True)
        hero_html = (
            '<section class="ks-wave-hero" aria-labelledby="ks-wave-hero-heading">'
            f'<a class="ks-wave-hero-link" href="articles/{slug}/index.html">'
            '<div class="ks-wave-hero-media">'
            f'<img src="articles/{slug}/cover.webp" alt="{alt}" width="1200" height="675" fetchpriority="high" decoding="async">'
            "</div>"
            '<div class="ks-wave-hero-bar">'
            '<div class="ks-wave-hero-copy">'
            '<span class="ks-wave-hero-meta">'
            '<span class="ks-wave-hero-kicker">WAVE FORECAST</span>'
            f'<time datetime="{iso_date}">{jst_date(latest["publish_at"])}</time>'
            "</span>"
            f'<strong id="ks-wave-hero-heading" class="ks-wave-hero-title">{E(latest["title"])}</strong>'
            "</div>"
            '<span class="ks-wave-hero-cta" aria-hidden="true">波予想を見る →</span>'
            "</div></a></section>"
        )
    list_html = (
        '<section aria-labelledby="ks-list-heading"><h2 id="ks-list-heading">新着の波予想記事</h2>'
        + horizontal_cards_html(posts, href_prefix="articles/", img_prefix="articles/")
        + "</section>"
    )
    return layout_page(
        "朝倉渚の関西波予想（Phase 1 検証）",
        "関西サーファーKS 専属モデル・ライター朝倉渚による定番9地点 BEST9 毎日波予想（nami.rss7.net 先行検証）。",
        hero_html + list_html + writer_card_html(""),
        "",
    )


def render_profile_page() -> str:
    intro_html = "".join(f"<p>{E(p)}</p>" for p in WRITER["intro_paragraphs"])
    body = (
        '<section class="ks-profile-hero">'
        '<img src="../assets/writer/avatar.webp" width="512" height="512" alt="朝倉渚のプロフィール画像">'
        '<div><p class="ks-writer-kicker">関西サーファーKS 専属モデル・公式ライター</p>'
        f'<h1 style="margin:0 0 6px">{E(WRITER["name"])}</h1>'
        f'<p class="ks-writer-roman" style="margin:0 0 12px">{E(WRITER["roman"])}</p>'
        f'<p style="margin:0 0 14px;font-size:1.05rem;font-weight:700;color:var(--accent)">「{E(WRITER["catchphrase"])}」</p>'
        f'<p style="margin:0;color:var(--muted);font-size:.86rem">{E(WRITER["origin"])}（{E(WRITER["residence"])}在住） ｜ ホームポイント：{E(WRITER["home"])}</p>'
        "</div></section>"
        '<section style="margin-top:28px;padding:20px 22px;border-radius:14px;background:var(--panel);border:1px solid var(--line)">'
        '<h2 style="margin:0 0 12px;padding-left:12px;border-left:4px solid var(--accent)">自己紹介</h2>'
        f"{intro_html}"
        f'<p style="margin:14px 0 0;font-weight:700;text-align:right">{E(WRITER["name"])}</p>'
        "</section>"
        '<section style="margin-top:28px">'
        '<h2 style="margin:0 0 12px;padding-left:12px;border-left:4px solid var(--accent)">プロフィール</h2>'
        '<dl class="ks-profile-list">'
        f'<div><dt>名前</dt><dd>{E(WRITER["name"])}（{E(WRITER["kana"])}）</dd></div>'
        f'<div><dt>年齢 / 誕生日</dt><dd>{E(WRITER["age"])}</dd></div>'
        f'<div><dt>出身地 / 居住地</dt><dd>{E(WRITER["origin"])}・{E(WRITER["residence"])}在住</dd></div>'
        f'<div><dt>身長 / 血液型</dt><dd>{E(WRITER["height"])} / {E(WRITER["blood_type"])}</dd></div>'
        f'<div><dt>サーフィン歴</dt><dd>{E(WRITER["experience"])}</dd></div>'
        f'<div><dt>愛用ボード</dt><dd>{E(WRITER["board"])}</dd></div>'
        f'<div><dt>ホームポイント</dt><dd>{E(WRITER["home"])}（和歌山）</dd></div>'
        f'<div><dt>好きなポイント</dt><dd>{E(WRITER["favorite_spots"])}</dd></div>'
        f'<div><dt>好きな波</dt><dd>{E(WRITER["favorite_wave"])}</dd></div>'
        f'<div><dt>趣味</dt><dd>{E(WRITER["hobby"])}</dd></div>'
        f'<div><dt>性格</dt><dd>{E(WRITER["personality"])}</dd></div>'
        f'<div><dt>好きな食べ物</dt><dd>{E(WRITER["favorite_food"])}</dd></div>'
        f'<div><dt>愛車</dt><dd>{E(WRITER["car"])}</dd></div>'
        f'<div><dt>担当</dt><dd>{E(WRITER["duties"])}</dd></div>'
        '<div><dt>波予想エリア</dt><dd>定番9地点（磯ノ浦・国府の浜・生見・小松海岸・伊良湖・静波・浜詰・高浜・白兎）＋広域番外メモ（北陸・島根・四万十）</dd></div>'
        "</dl></section>"
        '<section style="margin-top:32px">'
        '<h2 style="margin:0 0 14px;padding-left:12px;border-left:4px solid var(--accent)">ギャラリー</h2>'
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px">'
        '<figure style="margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden">'
        '<img src="../assets/writer/studio.webp" alt="サーフボードのあるスタジオでの朝倉渚" width="800" height="800" style="width:100%;height:auto;display:block;aspect-ratio:1;object-fit:cover" loading="lazy">'
        '<figcaption style="padding:10px 12px;font-size:.86rem;font-weight:600">波予想スタジオ</figcaption></figure>'
        '<figure style="margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden">'
        '<img src="../assets/writer/portrait.webp" alt="朝倉渚のポートレート" width="800" height="800" style="width:100%;height:auto;display:block;aspect-ratio:1;object-fit:cover" loading="lazy">'
        '<figcaption style="padding:10px 12px;font-size:.86rem;font-weight:600">ポートレート</figcaption></figure>'
        '<figure style="margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden">'
        '<img src="../assets/writer/resort.webp" alt="海辺のリゾートでの朝倉渚" width="800" height="800" style="width:100%;height:auto;display:block;aspect-ratio:1;object-fit:cover" loading="lazy">'
        '<figcaption style="padding:10px 12px;font-size:.86rem;font-weight:600">オフショット</figcaption></figure>'
        "</div></section>"
        f'<p class="ks-writer-note" style="margin-top:20px">{E(WRITER["ai_note"])}</p>'
    )
    return layout_page(
        f'{WRITER["name"]} プロフィール',
        f'{BRAND} {WRITER["role"]} {WRITER["name"]} のプロフィール。',
        body,
        "../",
    )


def build_site(
    articles_dir: pathlib.Path = ARTICLES_DIR,
    assets_dir: pathlib.Path = ASSETS_DIR,
    dist_dir: pathlib.Path = DIST_DIR,
    deterministic_seed: bool = False,
) -> list[dict[str, Any]]:
    posts = load_articles(articles_dir)
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    dist_dir.mkdir(parents=True, exist_ok=True)

    # Copy writer avatar & gallery assets
    writer_src = assets_dir / "writer"
    writer_dst = dist_dir / "assets" / "writer"
    writer_dst.mkdir(parents=True, exist_ok=True)
    for img_file in sorted(writer_src.glob("*.webp")):
        shutil.copy2(img_file, writer_dst / img_file.name)

    spots_dir = assets_dir / "spots"
    for art in posts:
        slug_dir = dist_dir / "articles" / art["slug"]
        slug_dir.mkdir(parents=True, exist_ok=True)
        seed = art.get("hero_seed") or (art["slug"] if deterministic_seed else None)
        base_img = make_hero_webp.select_spot_image(art["top_spot"], spots_dir=spots_dir, seed=seed)
        badge = art.get("hero_badge") or "#関西サーファー 渚の波予想"
        make_hero_webp.compose(
            src=base_img,
            dst=slug_dir / "cover.webp",
            title=art["hero_title"],
            badge=badge,
            position=art.get("hero_position") or "top-left",
        )
        (slug_dir / "index.html").write_text(render_article_page(art, posts), encoding="utf-8")

    (dist_dir / "index.html").write_text(render_index_page(posts), encoding="utf-8")
    profile_dir = dist_dir / "profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    (profile_dir / "index.html").write_text(render_profile_page(), encoding="utf-8")
    return posts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build Phase 1 KS writer wave forecast preview site.")
    ap.add_argument("--articles-dir", type=pathlib.Path, default=ARTICLES_DIR)
    ap.add_argument("--assets-dir", type=pathlib.Path, default=ASSETS_DIR)
    ap.add_argument("--dist-dir", type=pathlib.Path, default=DIST_DIR)
    ap.add_argument("--deterministic", action="store_true", help="Seed random spot selection by article slug")
    args = ap.parse_args(argv)
    posts = build_site(
        articles_dir=args.articles_dir,
        assets_dir=args.assets_dir,
        dist_dir=args.dist_dir,
        deterministic_seed=args.deterministic,
    )
    print(f"BUILT_PREVIEW: {len(posts)} articles -> {args.dist_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
