"""関西サーファーKS 地域ブログ（https://kansai.rss7.net/local-blog/）の企画・検査・組版。

九州サーファーKS（oosaka0123-sudo/chat-homepage の ops/kyushu-local-blog/）と同じ作り。

Python 3 標準ライブラリだけで動く。外部 API・課金なし。

部署との対応（README.md も参照）
  1. 企画部   plan()      その日の地域とカテゴリ、直近45日の題名・出典を出す
  2. 取材・執筆部         毎日のルーティン（Claude、Web検索）。このファイルは使わない
  3. 画像部   art_svg()   記事ごとの SVG イラスト（Gemini 画像は image.py、失敗時はこの SVG）
  4. 検査部   validate()  形式・文字数・出典・重複・HTML/URL 混入
  5. 公開部   build()     一覧・記事・posts.json・CSS・JS を組版（12:00 JST 以降の記事だけ）
  6. 本番配信 publish.py  ロリポップへバックアップ付きで同期

使い方
  python3 localblog.py plan --dir=DIR [--dir=DIR ...] [--today=YYYY-MM-DD]
  python3 localblog.py validate --dir=DIR [--dir=DIR ...] [--new=FILE]
  python3 localblog.py build OUTDIR --dir=DIR [--dir=DIR ...] [--images=DIR ...]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.json"
FLOW_FILE = HERE / "filter-flow.js"  # 一覧の地域タグをゆっくり流す（一覧ページだけが読む）
JST = dt.timezone(dt.timedelta(hours=9))
POST_SCHEMA = "kansai-local-blog-post-v1"
INDEX_SCHEMA = "kansai-local-blog-index-v1"
MAX_FILE = 64_000
# サイトのメニューにある全ポイント。キーは波予報ページのファイル名（/キー.html）。
SPOTS = [
    ("isonoura", "磯ノ浦"), ("kounohama", "国府の浜"), ("ikumi", "生見"), ("komatsu", "小松海岸"),
    ("irago", "伊良湖"), ("shizunami", "静波"), ("hamadutu", "浜詰"), ("takahama", "高浜"), ("hakuto", "白兎"),
    # 高知・四万十エリア
    ("ukibuchi", "大方浮鞭"), ("irino", "入野"), ("futami", "双海"), ("hirano", "平野"), ("oki", "大岐の浜"),
    # 島根エリア
    ("shimane-koura", "古浦"), ("shimane-kumura", "久村"), ("shimane-hane", "波根"), ("shimane-senjo", "千畳"),
    ("shimane-otsuka", "大塚"),
    # 北陸エリア
    ("hokuriku-mikuni-itsuki", "三国五木"), ("hokuriku-mikuni-shinko", "三国新港"), ("hokuriku-tokumitsu", "徳光"),
    ("hokuriku-ohama", "大浜（内灘）"),
]
SPOT_NAMES = dict(SPOTS)
# サーフガイド（/キー_guide.html）が本番にあるポイントだけ、記事からガイドへもつなぐ。
GUIDE_SPOTS = {"isonoura", "kounohama", "ikumi", "komatsu", "irago", "shizunami", "hamadutu", "takahama", "hakuto"}
WEEKDAYS = "月火水木金土日"
ID_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FORBIDDEN_TEXT = re.compile(r"(<|>|https?:|www\.|://|\bjavascript:)", re.I)
MAPS_KEY_RE = re.compile(r"^AIza[\w-]{20,}$")
SCENES = ("dawn", "day", "sunset", "night")
MOTIFS = ("lights", "food", "town", "flowers", "lanterns", "waves", "shrine")
POST_KEYS = {"schema_version", "date", "slug", "area", "category", "title", "description", "lead",
             "facts", "sections", "sources", "art", "place"}
REQUIRED_KEYS = POST_KEYS - {"facts", "art", "place"}


def load_config(path: Path = CONFIG_FILE) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("schema_version") != "kansai-local-blog-config-v1":
        raise ValueError("unexpected config schema")
    for key in cfg["rotation"]:
        if key not in cfg["areas"]:
            raise ValueError("rotation names an unknown area: " + key)
    for key, area in cfg["areas"].items():
        if area["region"] not in cfg["regions"]:
            raise ValueError("area has an unknown region: " + key)
        for spot in area["spots"]:
            if spot not in SPOT_NAMES:
                raise ValueError("area names an unknown spot: " + spot)
    covered = {s for a in cfg["areas"].values() for s in a["spots"]}
    if covered != set(SPOT_NAMES):
        raise ValueError("every spot must belong to exactly one area")
    in_desks = [a for d in cfg.get("desks", {}).values() for a in d["areas"]]
    if cfg.get("desks") and sorted(in_desks) != sorted(cfg["areas"]):
        raise ValueError("every area must belong to exactly one desk")
    if cfg.get("desks"):
        parse_date(cfg["desks_until"])
    return cfg


def active_desks(cfg: dict, day: dt.date) -> list[tuple[str, dict]]:
    """その日に書く部署。試行期間（desks_until まで）は部署ごとに1本、終わると全地域で1日1本に戻る。"""
    if cfg.get("desks") and day <= parse_date(cfg["desks_until"]):
        return list(cfg["desks"].items())
    return [("all", {"name": "地域ブログ", "areas": list(cfg["areas"])})]


def desk_of(cfg: dict, area: str, day: dt.date) -> str:
    for key, desk in active_desks(cfg, day):
        if area in desk["areas"]:
            return key
    return ""


def posts_per_day(cfg: dict, day: dt.date) -> int:
    return len(active_desks(cfg, day))


def now_jst() -> dt.datetime:
    forced = os.environ.get("KLB_NOW")
    if forced:
        return dt.datetime.fromisoformat(forced).astimezone(JST)
    return dt.datetime.now(JST)


def parse_date(text: str) -> dt.date:
    if not isinstance(text, str) or not DATE_RE.match(text):
        raise ValueError("bad date")
    return dt.date.fromisoformat(text)


def jp_date(day: str) -> str:
    d = parse_date(day)
    return f"{d.year}年{d.month}月{d.day}日（{WEEKDAYS[d.weekday()]}）"


# ---------------------------------------------------------------- loading


def load_posts(dirs: list[str | Path]) -> tuple[dict[str, dict], list[str]]:
    """Read every *.json post. Returns (posts by id, problems). Same id twice is a problem."""
    posts: dict[str, dict] = {}
    problems: list[str] = []
    for directory in dirs:
        base = Path(directory)
        if not base.is_dir():
            continue
        for file in sorted(base.glob("*.json")):
            if file.is_symlink() or not file.is_file():
                problems.append(f"{file.name}: not a regular file")
                continue
            if file.stat().st_size > MAX_FILE:
                problems.append(f"{file.name}: file too large")
                continue
            try:
                post = json.loads(file.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError) as exc:
                problems.append(f"{file.name}: not valid JSON ({exc.__class__.__name__})")
                continue
            if not isinstance(post, dict):
                problems.append(f"{file.name}: not an object")
                continue
            post_id = file.stem
            if post_id in posts:
                problems.append(f"{file.name}: the same post exists twice")
                continue
            post["_id"] = post_id
            posts[post_id] = post
    return posts, problems


# ---------------------------------------------------------------- 検査部


def _text(errors: list[str], where: str, value, lo: int, hi: int, single_line: bool = True) -> None:
    if not isinstance(value, str):
        errors.append(f"{where}: must be text")
        return
    n = len(value.strip())
    if n < lo or n > hi:
        errors.append(f"{where}: {n} characters (allowed {lo}-{hi})")
    if value != value.strip():
        errors.append(f"{where}: remove spaces at the start or end")
    if single_line and ("\n" in value or "\r" in value):
        errors.append(f"{where}: must be one line")
    if FORBIDDEN_TEXT.search(value):
        errors.append(f"{where}: no links, URLs or HTML in the text")


def validate_post(post: dict, cfg: dict) -> list[str]:
    errors: list[str] = []
    post_id = post.get("_id", "")
    keys = set(post) - {"_id"}
    for missing in sorted(REQUIRED_KEYS - keys):
        errors.append(f"missing field: {missing}")
    for extra in sorted(keys - POST_KEYS):
        errors.append(f"unknown field: {extra}")
    if post.get("schema_version") != POST_SCHEMA:
        errors.append("schema_version must be " + POST_SCHEMA)
    date, slug = post.get("date"), post.get("slug")
    try:
        parse_date(date)
    except (ValueError, TypeError):
        errors.append("date must be YYYY-MM-DD")
    if not isinstance(slug, str) or not SLUG_RE.match(slug) or not 3 <= len(slug) <= 60:
        errors.append("slug: lowercase English words joined by hyphens, 3-60 characters")
    if post_id and post_id != f"{date}-{slug}":
        errors.append("file name must be DATE-SLUG.json, matching date and slug")
    if post.get("area") not in cfg["areas"]:
        errors.append("area must be one of: " + ", ".join(cfg["areas"]))
    if post.get("category") not in cfg["categories"]:
        errors.append("category must be one of: " + ", ".join(cfg["categories"]))
    _text(errors, "title", post.get("title"), 8, 60)
    _text(errors, "description", post.get("description"), 40, 140)
    _text(errors, "lead", post.get("lead"), 40, 300, single_line=False)

    facts = post.get("facts", [])
    if not isinstance(facts, list) or len(facts) > 8:
        errors.append("facts: a list of at most 8")
        facts = []
    for i, fact in enumerate(facts):
        if not isinstance(fact, dict) or set(fact) != {"label", "value"}:
            errors.append(f"facts[{i}]: needs exactly label and value")
            continue
        _text(errors, f"facts[{i}].label", fact["label"], 1, 20)
        _text(errors, f"facts[{i}].value", fact["value"], 1, 120)

    sections = post.get("sections")
    total = len(post["lead"]) if isinstance(post.get("lead"), str) else 0
    if not isinstance(sections, list) or not 2 <= len(sections) <= 6:
        errors.append("sections: 2-6 sections")
        sections = sections if isinstance(sections, list) else []
    for i, section in enumerate(sections):
        if not isinstance(section, dict) or set(section) != {"heading", "paragraphs"}:
            errors.append(f"sections[{i}]: needs exactly heading and paragraphs")
            continue
        _text(errors, f"sections[{i}].heading", section["heading"], 2, 40)
        paragraphs = section["paragraphs"]
        if not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= 6:
            errors.append(f"sections[{i}].paragraphs: 1-6 paragraphs")
            continue
        for j, para in enumerate(paragraphs):
            _text(errors, f"sections[{i}].paragraphs[{j}]", para, 20, 420)
            if isinstance(para, str):
                total += len(para)
    if not 600 <= total <= 4000:
        errors.append(f"lead and paragraphs together: {total} characters (allowed 600-4000)")

    sources = post.get("sources")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 5:
        errors.append("sources: 1-5 sources")
        sources = []
    seen = set()
    for i, src in enumerate(sources):
        if not isinstance(src, dict) or set(src) != {"title", "publisher", "url", "checked"}:
            errors.append(f"sources[{i}]: needs exactly title, publisher, url and checked")
            continue
        _text(errors, f"sources[{i}].title", src["title"], 2, 120)
        _text(errors, f"sources[{i}].publisher", src["publisher"], 2, 60)
        url = src["url"]
        if not isinstance(url, str) or not re.match(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s\"'<>]*)?$", url) or len(url) > 400:
            errors.append(f"sources[{i}].url: must be an https address without spaces or quotes")
        elif url in seen:
            errors.append(f"sources[{i}].url: listed twice")
        seen.add(url)
        try:
            checked = parse_date(src["checked"])
            if isinstance(date, str) and DATE_RE.match(date):
                gap = (parse_date(date) - checked).days
                if gap < 0 or gap > 3:
                    errors.append(f"sources[{i}].checked: must be the post date or up to 3 days before")
        except (ValueError, TypeError):
            errors.append(f"sources[{i}].checked must be YYYY-MM-DD")

    art = post.get("art")
    if art is not None:
        if not isinstance(art, dict) or not art or set(art) - {"scene", "motif"}:
            errors.append("art: only scene and/or motif")
        else:
            if "scene" in art and art["scene"] not in SCENES:
                errors.append("art.scene must be one of: " + ", ".join(SCENES))
            if "motif" in art and art["motif"] not in MOTIFS:
                errors.append("art.motif must be one of: " + ", ".join(MOTIFS))

    place = post.get("place")
    if place is not None:
        if not isinstance(place, dict) or set(place) - {"name", "query", "zoom"} or not {"name", "query"} <= set(place):
            errors.append("place: needs name and query (optional zoom)")
        else:
            _text(errors, "place.name", place.get("name"), 2, 60)
            _text(errors, "place.query", place.get("query"), 2, 160)
            if "zoom" in place:
                z = place["zoom"]
                if not isinstance(z, int) or isinstance(z, bool) or not 14 <= z <= 20:
                    errors.append("place.zoom must be an integer 14-20")
    return errors


def recent(posts: dict[str, dict], today: dt.date, days: int = 45, exclude: str = "") -> list[dict]:
    out = []
    for pid, post in posts.items():
        if pid == exclude:
            continue
        try:
            d = parse_date(post.get("date"))
        except (ValueError, TypeError):
            continue
        if 0 <= (today - d).days <= days:
            out.append(post)
    return sorted(out, key=lambda p: p["_id"], reverse=True)


def validate_new(post: dict, posts: dict[str, dict], cfg: dict) -> list[str]:
    """Extra checks for today's new post against the others."""
    errors = []
    try:
        day = parse_date(post.get("date"))
    except (ValueError, TypeError):
        return ["date must be YYYY-MM-DD"]
    desk = desk_of(cfg, post.get("area"), day)
    same_day = 0
    for other in posts.values():
        if other["_id"] == post["_id"]:
            continue
        if other.get("date") == post.get("date"):
            same_day += 1
            if desk_of(cfg, other.get("area"), day) == desk:
                errors.append(f"{desk} desk already has a post on this date (one post a day per desk): {other['_id']}")
        if other.get("slug") == post.get("slug"):
            errors.append("slug already used by " + other["_id"])
    if same_day >= posts_per_day(cfg, day):
        errors.append(f"too many posts on this date ({posts_per_day(cfg, day)} a day)")
    old = recent(posts, day, 45, exclude=post["_id"])
    titles = {p.get("title") for p in old}
    urls = {s.get("url") for p in old for s in p.get("sources", []) if isinstance(s, dict)}
    if post.get("title") in titles:
        errors.append("the same title was used in the last 45 days")
    for src in post.get("sources", []) if isinstance(post.get("sources"), list) else []:
        if isinstance(src, dict) and src.get("url") in urls:
            errors.append("source used in the last 45 days: " + str(src.get("url")))
    today = now_jst().date()
    if (day - today).days > 1 or (today - day).days > 1:
        errors.append("a new post must be dated today (JST)")
    return errors


def valid_posts(posts: dict[str, dict], cfg: dict, log=print) -> dict[str, dict]:
    good = {}
    for pid, post in posts.items():
        errs = validate_post(post, cfg)
        if errs:
            log(f"::warning::local blog post skipped: {pid}: " + "; ".join(errs[:5]))
            continue
        good[pid] = post
    return good


def is_visible(post: dict, cfg: dict, now: dt.datetime) -> bool:
    if post.get("slug") in cfg.get("blocked_slugs", []) or post["_id"] in cfg.get("blocked_slugs", []):
        return False
    day = parse_date(post["date"])
    opens = dt.datetime(day.year, day.month, day.day, int(cfg.get("publish_hour_jst", 12)), tzinfo=JST)
    return now >= opens


# ---------------------------------------------------------------- 企画部


def _desk_category(cfg: dict, today: dt.date, shift: int, taken: list[str]) -> str:
    """部署ごとにカテゴリを1日ずつずらし、同じ日の記事が同じ種類にならないようにする。"""
    category = cfg["weekday_categories"][str((today.isoweekday() - 1 + shift) % 7 + 1)]
    for c in [category] + cfg["category_fallback_order"]:
        if c not in taken:
            return c
    return category


def _desk_plan(posts: dict[str, dict], cfg: dict, today: dt.date, areas: list[str], shift: int, taken: list[str] | None = None) -> dict:
    rotation = [a for a in cfg["rotation"] if a in areas] or [a for a in areas]
    last_used: dict[str, str] = {}
    region_used: dict[str, str] = {}
    for post in posts.values():
        area, date = post.get("area"), post.get("date")
        if area in cfg["areas"] and isinstance(date, str) and date <= today.isoformat():
            if area in rotation:
                last_used[area] = max(last_used.get(area, ""), date)
            region = cfg["areas"][area]["region"]
            region_used[region] = max(region_used.get(region, ""), date)
    offset = today.toordinal() % len(rotation)
    order = rotation[offset:] + rotation[:offset]
    # 地域タグ（大阪・京都・…・北陸・島根）が偏らないよう、いちばん長く書いていないタグを先に選び、
    # その中でいちばん長く書いていない地域を選ぶ。
    by_age = sorted(order, key=lambda a: (region_used.get(cfg["areas"][a]["region"], ""), last_used.get(a, ""), order.index(a)))
    category = _desk_category(cfg, today, shift, taken or [])
    fallback = [category] + [c for c in cfg["category_fallback_order"] if c != category]
    first = by_age[0]
    area = cfg["areas"][first]
    return {
        "first_choice": {"area": first, "name": area["name"], "region": area["region"], "towns": area["towns"],
                          "category": category, "category_name": cfg["categories"][category]},
        "area_fallback_order": by_age[1:],
        "category_fallback_order": fallback[1:],
    }


def plan(posts: dict[str, dict], cfg: dict, today: dt.date) -> dict:
    old = recent(posts, today, 45)
    desks, taken = [], []
    for i, (key, desk) in enumerate(active_desks(cfg, today)):
        done = [p["_id"] for p in posts.values() if p.get("date") == today.isoformat() and desk_of(cfg, p.get("area"), today) == key]
        desks.append({"desk": key, "desk_name": desk["name"], "already_posted_today": done,
                      **_desk_plan(posts, cfg, today, desk["areas"], i, taken)})
        taken.append(desks[-1]["first_choice"]["category"])
    return {
        "today": today.isoformat(),
        "weekday": WEEKDAYS[today.weekday()],
        "posts_per_day": len(desks),
        "desks_until": cfg.get("desks_until", ""),
        "already_posted_today": [p["_id"] for p in posts.values() if p.get("date") == today.isoformat()],
        "first_choice": desks[0]["first_choice"],
        "area_fallback_order": desks[0]["area_fallback_order"],
        "category_fallback_order": desks[0]["category_fallback_order"],
        "desks": desks,
        "recent_posts_45_days": [f'{p["_id"]} {p.get("title", "")}' for p in old],
        "source_urls_used_45_days": sorted({s.get("url") for p in old for s in p.get("sources", []) if isinstance(s, dict)}),
    }


# ---------------------------------------------------------------- 画像部（SVG）

PALETTES = {
    "dawn": ("#24345f", "#f2a7a0", "#ffd9a8", "#2f6f8f", "#1b4a63"),
    "day": ("#3b8fd0", "#9fd6f0", "#e8f6ff", "#1f7fa8", "#155a7a"),
    "sunset": ("#3a2457", "#e7685a", "#ffc46b", "#3d5f86", "#22405c"),
    "night": ("#05111f", "#123457", "#29507a", "#0e3550", "#082331"),
}
DEFAULT_SCENE = {"event": "night", "gourmet": "day", "town": "day", "season": "dawn", "culture": "sunset", "ocean": "day"}
DEFAULT_MOTIF = {"event": "lanterns", "gourmet": "food", "town": "town", "season": "flowers", "culture": "shrine", "ocean": "waves"}


def _seed(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)


def _landmark(kind: str, ink: str, light: str) -> str:
    g = f'<g fill="{ink}">'
    if kind == "palms":
        trunks = "".join(f'<path d="M{x} 470 q-6 -70 {d} -140" stroke="{ink}" stroke-width="9" fill="none"/>'
                         f'<g transform="translate({x + d},{330})">' + "".join(
                             f'<path d="M0 0 q{a} {b} {a * 2} {b + 30}" stroke="{ink}" stroke-width="7" fill="none"/>'
                             for a, b in ((-40, -10), (40, -10), (-30, 10), (30, 10), (0, -30))) + "</g>"
                         for x, d in ((820, 14), (900, -10), (980, 18)))
        return trunks
    if kind == "island":
        return (g + '<ellipse cx="760" cy="450" rx="170" ry="34"/><path d="M620 450 q140 -120 280 0z"/>'
                + "".join(f'<circle cx="{x}" cy="{y}" r="26"/>' for x, y in ((690, 392), (740, 372), (800, 370), (850, 392)))
                + "</g>" + "".join(f'<rect x="{560 + i * 46}" y="{474 + (i % 2) * 8}" width="30" height="5" rx="2" fill="{light}" opacity=".5"/>' for i in range(12)))
    if kind == "pines":
        return g + "".join(f'<path d="M{x} 470 l26 -80 l26 80z"/><path d="M{x + 6} 420 l20 -60 l20 60z"/>' for x in range(60, 1180, 58)) + "</g>"
    if kind == "cliffs":
        return g + '<path d="M740 470 V330 h30 V310 h34 V340 h30 V300 h36 V330 h40 V470z"/>' + "".join(
            f'<rect x="{748 + i * 34}" y="350" width="3" height="110" fill="{light}" opacity=".35"/>' for i in range(6)) + "</g>"
    if kind == "hills":
        return g + '<path d="M0 470 q200 -120 420 -40 q220 -110 460 -10 q160 -60 320 10 V470z" opacity=".85"/></g>'
    if kind == "rocks":
        return g + '<path d="M120 470 q40 -90 120 -60 q40 -40 90 60z"/><path d="M900 470 q30 -70 90 -50 q60 -10 80 50z"/></g>'
    if kind == "lighthouse":
        return (g + '<path d="M600 470 q260 -170 600 -40 V470z"/></g>'
                f'<path d="M940 360 l10 -90 h22 l10 90z" fill="{light}"/><rect x="944" y="262" width="34" height="14" fill="{ink}"/>'
                f'<path d="M961 268 L1180 230 L1180 300z" fill="{light}" opacity=".25"/>')
    if kind == "basalt":
        cols = "".join(f'<rect x="{640 + i * 26}" y="{330 + (i * 37) % 50}" width="22" height="{140 - (i * 37) % 50}"/>' for i in range(14))
        return g + cols + '</g><path d="M760 470 q30 -70 60 0z" fill="#000" opacity=".55"/>'
    if kind == "dunes":
        return f'<path d="M0 470 q300 -40 600 -10 q300 -40 600 0 V470z" fill="{light}" opacity=".45"/>' + g + "".join(
            f'<rect x="{900 + i * 22}" y="{430 - (i * 29) % 40}" width="16" height="{40 + (i * 29) % 40}" opacity=".6"/>' for i in range(10)) + "</g>"
    if kind == "harbor":
        return (g + '<rect x="560" y="440" width="560" height="16"/><rect x="1080" y="400" width="22" height="56"/></g>'
                + "".join(f'<path d="M{x} 470 h60 l-12 18 h-36z" fill="{ink}"/><path d="M{x + 28} 470 v-40 l20 30z" fill="{light}"/>' for x in (640, 760, 880)))
    if kind == "pillar":
        return g + '<path d="M760 470 L780 280 q22 -20 44 0 L840 470z"/><path d="M700 470 q30 -40 60 0z"/></g>'
    if kind == "sunsetbeach":
        return g + '<path d="M0 470 q600 -30 1200 -12 V470z" opacity=".7"/></g>'
    return g + '<path d="M0 470 q260 -100 520 -30 q300 -90 680 -20 V470z" opacity=".8"/></g>'


def _motif(kind: str, light: str, warm: str, rnd: int) -> str:
    if kind in ("lanterns", "lights"):
        line = '<path d="M60 120 q540 120 1080 0" stroke="#fff" stroke-opacity=".4" stroke-width="2" fill="none"/>'
        dots = "".join(
            (f'<ellipse cx="{x}" cy="{y + 22}" rx="16" ry="22" fill="{warm}"/><ellipse cx="{x}" cy="{y + 22}" rx="34" ry="40" fill="{warm}" opacity=".18"/>'
             if kind == "lanterns" else f'<circle cx="{x}" cy="{y}" r="7" fill="{warm}"/><circle cx="{x}" cy="{y}" r="20" fill="{warm}" opacity=".2"/>')
            for x, y in ((x, 120 + int(120 * (1 - ((x - 600) / 540) ** 2)) - 10) for x in range(120, 1100, 120 if kind == "lanterns" else 70)))
        return line + dots
    if kind == "food":
        steam = "".join(f'<path d="M{x} 520 q-14 -30 0 -60 q14 -30 0 -60" stroke="#fff" stroke-opacity=".55" stroke-width="5" fill="none"/>' for x in (230, 270, 310))
        return (f'<ellipse cx="270" cy="600" rx="170" ry="22" fill="#000" opacity=".25"/>'
                f'<path d="M120 540 h300 q-20 70 -150 70 q-130 0 -150 -70z" fill="{warm}"/><rect x="110" y="532" width="320" height="14" rx="7" fill="{light}"/>' + steam)
    if kind == "town":
        houses = "".join(
            f'<rect x="{x}" y="{560 - h}" width="70" height="{h}" fill="#0b2433"/><path d="M{x - 6} {560 - h} l41 -30 l41 30z" fill="#0b2433"/>'
            f'<rect x="{x + 24}" y="{580 - h}" width="18" height="18" fill="{warm}" opacity=".85"/>'
            for x, h in ((80, 70), (160, 90), (240, 60), (320, 80)))
        return houses
    if kind == "flowers":
        out = []
        for i in range(9):
            x = 80 + i * 120 + (rnd >> i) % 40
            y = 600 - (rnd >> (i + 3)) % 60
            out.append(f'<path d="M{x} 675 q-6 -40 0 -{675 - y}" stroke="#2f7a4f" stroke-width="4" fill="none"/>')
            out.append("".join(f'<circle cx="{x + dx}" cy="{y + dy}" r="11" fill="{warm}"/>' for dx, dy in ((0, -12), (12, 0), (0, 12), (-12, 0))))
            out.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{light}"/>')
        return "".join(out)
    if kind == "shrine":
        return ('<g fill="#c8372d"><rect x="120" y="440" width="260" height="18" rx="4"/><rect x="140" y="470" width="220" height="12"/>'
                '<rect x="165" y="440" width="18" height="170"/><rect x="318" y="440" width="18" height="170"/></g>')
    # waves
    return "".join(f'<path d="M{x} 600 q40 -50 80 0 q-30 -10 -40 20" stroke="#fff" stroke-opacity=".7" stroke-width="5" fill="none"/>' for x in range(60, 1150, 160))


def art_svg(post: dict, cfg: dict) -> str:
    area = cfg["areas"].get(post.get("area"), cfg["areas"]["kansai"])
    art = post.get("art") or {}
    scene = art.get("scene") or DEFAULT_SCENE.get(post.get("category"), "day")
    motif = art.get("motif") or DEFAULT_MOTIF.get(post.get("category"), "waves")
    sky1, sky2, sun, sea1, sea2 = PALETTES[scene]
    rnd = _seed(post.get("_id", "") + post.get("title", ""))
    ink = "#0c2a3a" if scene != "night" else "#020a12"
    light = "#e9f4f7"
    warm = "#ffb547" if scene in ("night", "sunset") else "#f45d43"
    sun_x = 180 + rnd % 840
    body = "".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="1200" height="675" role="img" ',
        f'aria-label="{html.escape(area["name"])}の{html.escape(cfg["categories"].get(post.get("category"), ""))}のイメージイラスト">',
        f'<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky1}"/><stop offset="1" stop-color="{sky2}"/></linearGradient>',
        f'<linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sea1}"/><stop offset="1" stop-color="{sea2}"/></linearGradient></defs>',
        '<rect width="1200" height="675" fill="url(#s)"/>',
        (f'<g fill="#fff">' + "".join(f'<circle cx="{(rnd >> (i % 20)) % 1200 + i * 7 % 50}" cy="{(rnd >> ((i + 5) % 20)) % 260 + 10}" r="{1 + i % 2}" opacity=".7"/>' for i in range(40)) + "</g>"
         if scene == "night" else ""),
        f'<circle cx="{sun_x}" cy="{150 if scene != "sunset" else 330}" r="{46 if scene != "night" else 34}" fill="{sun if scene != "night" else "#f3f0d8"}" opacity=".95"/>',
        f'<circle cx="{sun_x}" cy="{150 if scene != "sunset" else 330}" r="110" fill="{sun}" opacity=".14"/>',
        '<rect y="440" width="1200" height="235" fill="url(#w)"/>',
        "".join(f'<path d="M{(rnd >> (i % 16)) % 1100} {470 + i * 22} h{60 + i * 9}" stroke="#fff" stroke-opacity=".28" stroke-width="3" stroke-linecap="round"/>' for i in range(8)),
        _landmark(area.get("art", "coast"), ink, light),
        '<path d="M0 560 q300 -30 600 -6 q300 22 600 -8 V675 H0z" fill="#e6d3a8" opacity=".9"/>',
        _motif(motif, light, warm, rnd),
        "</svg>",
    ])
    return body


# ---------------------------------------------------------------- 公開部（組版）

E = html.escape


def asset_version(*parts: bytes) -> str:
    return hashlib.sha256(b"".join(parts)).hexdigest()[:10]


# サイト共通のヘッダー・モバイルメニュー・フッターは、本番の共通シェル rider/common.php から毎回そのまま取り出す
# （まこのルール: サイトに足すページは必ず統一ヘッダー・フッター付き、サイトと同じ配色）。
# 足すのは「地域ブログ」へのリンク2か所（メニューとフッター）だけ。
SHELL_FILE = HERE.parent / "rider" / "common.php"
MENU_ANCHOR = '<a href="/blog/index.php"><span class="mm-left"><i class="fa-solid fa-newspaper"></i>ブログ</span></a>'
MENU_LINK = ('<a href="/local-blog/" data-ks-local-blog-link><span class="mm-left"><i class="fa-solid fa-map-location-dot"></i>'
             '地域ブログ</span></a>')
FOOTER_ANCHOR = '<a href="https://kansai.rss7.net/blog/index.php"><i class="fa-solid fa-newspaper" aria-hidden="true"></i> ブログ</a>'
FOOTER_LINK = ('<a href="https://kansai.rss7.net/local-blog/" data-ks-local-blog-legal><i class="fa-solid fa-map-location-dot" '
               'aria-hidden="true"></i> 地域ブログ</a>')


def site_shell(path: Path = SHELL_FILE) -> tuple[str, str]:
    """(header + mobile menu, footer + its script) taken byte for byte from the production shell."""
    src = path.read_text(encoding="utf-8")
    h0 = src.index('<header class="top-bar">')
    h1 = src.index("<?php", h0)
    f0 = src.index("<footer>")
    f1 = src.index("</body>", f0)
    header, footer = src[h0:h1].rstrip() + "\n", src[f0:f1].rstrip() + "\n"
    for part in (header, footer):
        if "<?" in part or "?>" in part:
            raise ValueError("the shared shell holds PHP where plain HTML was expected")
    if header.count(MENU_ANCHOR) != 1 or footer.count(FOOTER_ANCHOR) != 1:
        raise ValueError("the shared shell changed: the blog links to place the local blog after were not found once")
    header = header.replace(MENU_ANCHOR, MENU_ANCHOR + "\n  " + MENU_LINK)
    footer = footer.replace(FOOTER_ANCHOR, FOOTER_ANCHOR + "\n    " + FOOTER_LINK)
    return header, footer


SHARE = ('<div class="klb-share" data-share><button type="button" data-share-button><i class="fa-solid fa-share-nodes" aria-hidden="true"></i>'
         ' このページを共有</button><span data-share-status role="status" aria-live="polite"></span></div>')


def _page(cfg: dict, title: str, description: str, canonical: str, body: str, version: str, og_image: str = "", og_type: str = "website") -> str:
    header, footer = site_shell()
    og = (f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(description)}">'
          f'<meta property="og:type" content="{og_type}"><meta property="og:url" content="{E(canonical)}"><meta property="og:site_name" content="関西サーファーKS">')
    if og_image:
        og += f'<meta property="og:image" content="{E(og_image)}"><meta name="twitter:card" content="summary_large_image">'
    return ("<!doctype html>\n"
            '<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="index,follow">'
            f"<title>{E(title)}</title><meta name=\"description\" content=\"{E(description)}\"><link rel=\"canonical\" href=\"{E(canonical)}\">" + og +
            '<meta name="theme-color" content="#0b1d2a"><link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@400;600;800&family=Noto+Sans+JP:wght@300;400;500;700;900'
            '&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">'
            '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">'
            '<link rel="stylesheet" href="/nami_common.css?v=1018">'
            f'<link rel="stylesheet" href="/local-blog/local-blog.css?v={version}"><script src="/local-blog/local-blog.js?v={version}" defer></script>'
            '</head><body class="klb-body"><a class="skip" href="#main">本文へ</a>\n' + header + body + "\n" + footer + "</body></html>\n")


def _hero_name(data: bytes) -> str:
    # The hash is in the file name, not a query string: the homepage and Isonoura panels only accept
    # plain paths from posts.json, and a replaced picture must get a new URL or phones keep the old one.
    return f"hero-{hashlib.sha256(data).hexdigest()[:8]}.webp"


def _image_url(post: dict, images: dict[str, bytes]) -> str:
    base = f'/local-blog/{post["_id"]}/'
    return base + (_hero_name(images[post["_id"]]) if post["_id"] in images else "art.svg")


def _card(post: dict, cfg: dict, images: dict[str, bytes], heading: str = "h2", lazy: bool = True) -> str:
    area = cfg["areas"][post["area"]]
    region_slug = cfg["regions"][area["region"]]
    loading = ' loading="lazy"' if lazy else ""
    return (f'<li class="klb-item" data-region="{region_slug}"><a class="klb-card" href="/local-blog/{post["_id"]}/">'
            f'<img src="{_image_url(post, images)}" alt="" width="1200" height="675"{loading} decoding="async">'
            f'<span class="klb-card-body"><span class="klb-meta"><span class="klb-tag">#{E(area["region"])}</span>'
            f'<span class="klb-cat">{E(cfg["categories"][post["category"]])}</span><time datetime="{post["date"]}">{E(jp_date(post["date"]))}</time></span>'
            f'<{heading} class="klb-card-title">{E(post["title"])}</{heading}><span class="klb-desc">{E(post["description"])}</span></span></a></li>')


def index_json(posts: list[dict], cfg: dict, images: dict[str, bytes]) -> bytes:
    items = []
    for p in posts:
        area = cfg["areas"][p["area"]]
        items.append({
            "id": p["_id"], "date": p["date"], "title": p["title"], "description": p["description"],
            "area": p["area"], "area_name": area["name"], "region": area["region"],
            "region_slug": cfg["regions"][area["region"]], "spots": area["spots"],
            "category": p["category"], "category_name": cfg["categories"][p["category"]],
            "url": f'/local-blog/{p["_id"]}/', "image": _image_url(p, images), "date_label": jp_date(p["date"]),
        })
    doc = {"schema": INDEX_SCHEMA, "latest": items[0]["id"] if items else "", "posts": items}
    return (json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


# Keep this index-only style out of the shared asset version. The list uses
# Kanto's three-column desktop cards and left thumbnail (40%) on phones.
INDEX_CARD_STYLE = """<style id="klb-index-card-style">
[data-klb-list]{grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
[data-klb-list] .klb-item{min-width:0}
[data-klb-list] .klb-card{position:relative;border-radius:12px}
[data-klb-list] .klb-card:hover,[data-klb-list] .klb-card:focus-visible{border-color:var(--teal-pale,#88b1b6)}
[data-klb-list] .klb-card-body{min-width:0;padding:12px 14px 16px;gap:6px}
[data-klb-list] .klb-meta{gap:4px 8px;font-size:11px;line-height:1.6}
[data-klb-list] .klb-meta time{order:-1}
[data-klb-list] .klb-tag,[data-klb-list] .klb-cat{border:1px solid rgba(136,177,182,.35);border-radius:99px;padding:0 8px}
[data-klb-list] .klb-card-title{font-size:16px;line-height:1.5;font-weight:700;overflow-wrap:anywhere}
[data-klb-list] .klb-desc{font-size:12px;line-height:1.7;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
@media(max-width:720px){
  [data-klb-list]{grid-template-columns:minmax(0,1fr);gap:10px}
  [data-klb-list] .klb-card{display:grid;grid-template-columns:40% minmax(0,1fr);min-height:96px}
  [data-klb-list] .klb-card img{position:absolute;inset:0 auto 0 0;width:40%;height:100%;aspect-ratio:auto;object-fit:cover}
  [data-klb-list] .klb-card-body{grid-column:2;padding:8px 10px;gap:4px}
  [data-klb-list] .klb-card-title{font-size:14px;margin:4px 0 0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
  [data-klb-list] .klb-desc{display:none}
}
</style>"""


def render_index(posts: list[dict], cfg: dict, images: dict[str, bytes], version: str) -> str:
    used = []
    for p in posts:
        region = cfg["areas"][p["area"]]["region"]
        if region not in used:
            used.append(region)
    regions = [r for r in cfg["regions"] if r != "関西"] + (["関西"] if "関西" in used else [])
    buttons = '<a class="klb-filter" href="/local-blog/" data-region="" aria-pressed="true">すべて</a>' + "".join(
        f'<a class="klb-filter" href="/local-blog/?region={cfg["regions"][r]}" data-region="{cfg["regions"][r]}" aria-pressed="false">#{E(r)}</a>'
        for r in regions)
    cards = "".join(_card(p, cfg, images) for p in posts)
    empty = '' if posts else '<p class="klb-empty">最初の記事を準備しています。</p>'
    ids = ",".join(p["_id"] for p in posts)
    body = ('<main class="klb" id="main">'
            '<nav class="klb-crumbs" aria-label="現在地"><a href="/index.html">関西の波情報</a> › <span>地域ブログ</span></nav>'
            '<section class="klb-hero"><p class="klb-kicker">KANSAI SURFER KS · LOCAL</p><h1>関西の地域ブログ</h1>'
            '<p>大阪・京都・兵庫・奈良・滋賀・和歌山と三重、サーフィンで通う四国・四万十・東海・日本海・北陸・島根の、イベント・グルメ・街の話題・季節の見どころを毎日1本お届けします。波情報ではなく、海や街へ出かけたくなる地域の話題です。タグで地域ごとに絞り込めます。</p></section>'
            '<nav class="klb-filters" aria-label="地域で絞り込む">' + buttons + "</nav>"
            f'<script src="/local-blog/filter-flow.js?v={asset_version(FLOW_FILE.read_bytes())}" defer></script>'
            '<p class="klb-status" data-klb-status role="status" aria-live="polite"></p>'
            f'<ul class="klb-list" data-klb-list data-ids="{E(ids)}">' + cards + "</ul>" + empty +
            '<p class="klb-note">記事は公式サイト・自治体・観光協会のページで確かめた内容です。日時や料金は変わることがあるので、お出かけ前に各記事の出典で最新情報を確認してください。</p>'
            + SHARE + "</main>")
    page = _page(cfg, "関西の地域ブログ｜イベント・グルメ・季節の話題｜関西サーファーKS",
                 "関西2府4県と三重、四国・四万十・東海・日本海・北陸・島根の地域の話題。イベント、グルメ、街のニュース、季節の見どころを毎日1本。",
                 cfg["site"] + "/local-blog/", body, version)

    # Inject only on the list page; article HTML and shared assets remain byte-identical.
    return page.replace("</head>", INDEX_CARD_STYLE + "</head>", 1)


def _render_map(post: dict, maps_key: str) -> str:
    place = post.get("place")
    if not place:
        return ""
    q = urllib.parse.quote(place["query"], safe="")
    zoom = int(place.get("zoom", 18))
    dir_url = f"https://www.google.com/maps/dir/?api=1&destination={q}"
    if maps_key and MAPS_KEY_RE.match(maps_key):
        embed_url = (
            "https://www.google.com/maps/embed/v1/place"
            f"?key={urllib.parse.quote(maps_key, safe='')}"
            f"&q={q}&maptype=satellite&zoom={zoom}&language=ja&region=JP"
        )
        iframe = (
            f'<iframe src="{E(embed_url)}" width="100%" height="320" style="border:0" allowfullscreen '
            f'loading="lazy" referrerpolicy="strict-origin-when-cross-origin" '
            f'title="{E(place["name"])}の航空写真マップ"></iframe>'
        )
    else:
        iframe = ""
    btn = (
        f'<a class="klb-map-go" href="{E(dir_url)}" target="_blank" '
        f'rel="nofollow noopener noreferrer">🚗 {E(place["name"])}へ行く</a>'
    )
    return f'<div class="klb-map">{iframe}{btn}</div>'


def render_post(post: dict, posts: list[dict], cfg: dict, images: dict[str, bytes], version: str, maps_key: str = "") -> str:
    area = cfg["areas"][post["area"]]
    region_slug = cfg["regions"][area["region"]]
    facts = ""
    if post.get("facts"):
        facts = '<dl class="klb-facts">' + "".join(f'<div><dt>{E(f["label"])}</dt><dd>{E(f["value"])}</dd></div>' for f in post["facts"]) + "</dl>"
    map_html = _render_map(post, maps_key)
    lead = "".join(f"<p>{E(x)}</p>" for x in post["lead"].split("\n") if x.strip())
    sections = "".join(f'<section><h2>{E(s["heading"])}</h2>' + "".join(f"<p>{E(p)}</p>" for p in s["paragraphs"]) + "</section>" for s in post["sections"])
    sources = "".join(
        f'<li><a href="{E(s["url"])}" rel="nofollow noopener noreferrer" target="_blank">{E(s["title"])}</a>'
        f'<span>（{E(s["publisher"])}、{E(jp_date(s["checked"]).split("（")[0])}確認）</span></li>' for s in post["sources"])
    spot_links = "".join(f'<a href="/{s}.html">{E(SPOT_NAMES[s])}の波予報</a>'
                         + (f'<a href="/{s}_guide.html">{E(SPOT_NAMES[s])}のサーフガイド</a>' if s in GUIDE_SPOTS else "")
                         for s in area["spots"])
    others = [p for p in posts if p["_id"] != post["_id"]]
    others.sort(key=lambda p: (p["area"] != post["area"], cfg["areas"][p["area"]]["region"] != area["region"], [-ord(c) for c in p["_id"]]))
    related = "".join(_card(p, cfg, images, "h3", lazy=False) for p in others[:3])
    related_html = f'<section class="klb-related"><h2>ほかの地域の話題</h2><ul class="klb-list">{related}</ul></section>' if related else ""
    img = _image_url(post, images)
    body = ('<main class="klb klb-article-main" id="main">'
            f'<nav class="klb-crumbs" aria-label="現在地"><a href="/index.html">関西の波情報</a> › <a href="/local-blog/">地域ブログ</a> › <span>{E(area["name"])}</span></nav>'
            '<article class="klb-article">'
            f'<figure class="klb-figure"><img src="{img}" alt="{E(area["name"])}の話題のイメージ" width="1200" height="675"></figure>'
            f'<p class="klb-meta"><a class="klb-tag" href="/local-blog/?region={region_slug}">#{E(area["region"])}</a>'
            f'<span class="klb-cat">{E(cfg["categories"][post["category"]])}</span><time datetime="{post["date"]}">{E(jp_date(post["date"]))}</time></p>'
            f'<h1>{E(post["title"])}</h1><div class="klb-lead">{lead}</div>{facts}{map_html}{sections}'
            '<aside class="klb-note">日時・料金・駐車場などは変わることがあります。お出かけ前に下の出典（公式情報）で最新の案内を確認してください。</aside>'
            f'<section class="klb-sources"><h2>出典</h2><ol>{sources}</ol></section>'
            + (f'<nav class="klb-spot-links" aria-label="この地域のポイント">{spot_links}</nav>' if spot_links else "") +
            "</article>" + SHARE + related_html +
            '<p class="klb-back"><a href="/local-blog/">地域ブログの一覧へ →</a></p></main>')
    og_image = cfg["site"] + img if img.endswith(".webp") else ""
    return _page(cfg, f'{post["title"]}｜関西の地域ブログ｜関西サーファーKS', post["description"],
                 f'{cfg["site"]}/local-blog/{post["_id"]}/', body, version, og_image, "article")


def sitemap_xml(ordered: list[dict], cfg: dict) -> bytes:
    """The local blog's own sitemap: the list page and every post that is shown (newest first)."""
    site = "https://kansai.rss7.net"
    urls = [site + "/local-blog/"] + [f'{site}/local-blog/{p["_id"]}/' for p in ordered]
    body = "".join(f"  <url><loc>{E(u)}</loc></url>\n" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n").encode("utf-8")


def build(posts: dict[str, dict], cfg: dict, images: dict[str, bytes], now: dt.datetime | None = None, log=print, maps_key: str | None = None) -> dict[str, bytes]:
    """All files under local-blog/ (paths relative to the site root)."""
    now = now or now_jst()
    key = (os.environ.get("KS_GUIDE_MAPS_BROWSER_KEY", "") if maps_key is None else maps_key).strip()
    if key and not MAPS_KEY_RE.match(key):
        key = ""
    css = (HERE / "local-blog.css").read_bytes()
    js = (HERE / "local-blog.js").read_bytes()
    version = asset_version(css, js)
    good = valid_posts(posts, cfg, log)
    shown = [p for p in good.values() if is_visible(p, cfg, now)] if cfg.get("enabled", True) else []
    shown.sort(key=lambda p: p["_id"], reverse=True)
    # One post a day per desk (1日3本の試行中は部署ごとに1本、終われば1日1本): extras are skipped with a warning.
    seen, ordered = set(), []
    for p in shown:
        day = parse_date(p["date"])
        desk = desk_of(cfg, p["area"], day)
        if (p["date"], desk) in seen or sum(1 for d, _ in seen if d == p["date"]) >= posts_per_day(cfg, day):
            log(f"::warning::extra post on the same day skipped: {p['_id']}")
            continue
        seen.add((p["date"], desk))
        ordered.append(p)
    desk_rank = {key: i for i, key in enumerate(cfg.get("desks", {}))}
    ordered.sort(key=lambda p: (p["date"], -desk_rank.get(desk_of(cfg, p["area"], parse_date(p["date"])), 0)), reverse=True)
    img = {k: v for k, v in images.items() if k in {p["_id"] for p in ordered}}
    files: dict[str, bytes] = {
        "local-blog/local-blog.css": css,
        "local-blog/local-blog.js": js,
        "local-blog/filter-flow.js": FLOW_FILE.read_bytes(),
        "local-blog/posts.json": index_json(ordered, cfg, img),
        "local-blog/index.html": render_index(ordered, cfg, img, version).encode("utf-8"),
        "local-blog/sitemap.xml": sitemap_xml(ordered, cfg),
    }
    for p in ordered:
        files[f'local-blog/{p["_id"]}/index.html'] = render_post(p, ordered, cfg, img, version, key).encode("utf-8")
        files[f'local-blog/{p["_id"]}/art.svg'] = art_svg(p, cfg).encode("utf-8")
        if p["_id"] in img:
            files[f'local-blog/{p["_id"]}/{_hero_name(img[p["_id"]])}'] = img[p["_id"]]
    return files


def card_block(cfg: dict, area_key: str, version: str) -> str:
    """「関連記事」: the block placed just before the footer of spot and guide pages.
    local-blog.js fills it from posts.json on every view (same area first, then the same region tag,
    then the newest posts), so new posts show up without touching the page again."""
    area = cfg["areas"].get(area_key) if area_key else None
    label = area["region"] if area else ""
    region = cfg["regions"][label] if area else ""
    more = (f'<a class="klb-more" href="/local-blog/?region={E(region)}">#{E(label)}の記事をもっと見る →</a>'
            if region else "")
    return ('<!--ks-local-blog-cards--><section class="klb-block" data-klb-cards'
            f' data-area="{E(area_key)}" data-region="{E(region)}" aria-labelledby="klb-block-title">'
            f'<link rel="stylesheet" href="/local-blog/local-blog.css?v={version}">'
            '<h2 id="klb-block-title">関連記事</h2>'
            '<p class="klb-block-lead">関西の地域ブログから、この海の近くのイベント・グルメ・季節の話題を新しい順にお届けします。</p>'
            '<ul class="klb-list klb-block-list" data-klb-cards-list></ul>'
            '<p class="klb-block-links">' + more + '<a class="klb-more" href="/local-blog/">地域ブログの一覧へ →</a></p>'
            f'<script src="/local-blog/local-blog.js?v={version}" defer></script>'
            "</section><!--/ks-local-blog-cards-->")


def load_images(dirs: list[str | Path]) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for directory in dirs:
        base = Path(directory)
        if not base.is_dir():
            continue
        for file in sorted(base.glob("*.webp")):
            if file.is_symlink() or not ID_RE.match(file.stem):
                continue
            raw = file.read_bytes()
            if 1000 < len(raw) <= 450_000 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
                out[file.stem] = raw
    return out


# ---------------------------------------------------------------- CLI


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["plan", "validate", "build"])
    ap.add_argument("outdir", nargs="?")
    ap.add_argument("--dir", action="append", default=[])
    ap.add_argument("--images", action="append", default=[])
    ap.add_argument("--new")
    ap.add_argument("--today")
    args = ap.parse_args(argv)
    cfg = load_config()
    posts, problems = load_posts(args.dir)
    if args.command == "plan":
        today = parse_date(args.today) if args.today else now_jst().date()
        print(json.dumps(plan(posts, cfg, today), ensure_ascii=False, indent=2))
        return 0
    if args.command == "validate":
        bad = list(problems)
        for pid, post in sorted(posts.items()):
            bad += [f"{pid}: {e}" for e in validate_post(post, cfg)]
        if args.new:
            new_id = Path(args.new).stem
            if new_id not in posts:
                bad.append(f"{new_id}: the new file was not found in the given folders")
            else:
                bad += [f"{new_id}: {e}" for e in validate_new(posts[new_id], posts, cfg)]
        if bad:
            print("LOCAL_BLOG_NG")
            print("\n".join(bad))
            return 1
        print(f"LOCAL_BLOG_OK {len(posts)} posts")
        return 0
    if not args.outdir:
        ap.error("build needs OUTDIR")
    for p in problems:
        print("::warning::" + p)
    files = build(posts, cfg, load_images(args.images))
    out = Path(args.outdir)
    for rel, data in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"BUILT {len(files)} files, {sum(1 for k in files if k.endswith('/index.html')) - 1} posts")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
