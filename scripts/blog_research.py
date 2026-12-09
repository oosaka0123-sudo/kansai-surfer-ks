#!/usr/bin/env python3
"""Turn the daily KS research file into the JSON the production blog generator reads.

Input : blog-research/YYYY-MM-DD.md   (the daily "KSリサーチ", 7 numbered sections,
        the same plain-text format the research routine used to send by mail)
Output: blog-research.json            (uploaded to /kansai/data/blog-research.json)

The production generator (/kansai/admin/auto_wave_today.php, Claude Haiku 5.5)
uses this JSON only when it is verified and dated today (JST); otherwise it
writes the article exactly as before. The source list (section 7) is kept out
of the text given to the model so URLs and media names never reach the article.
No search API is called here: the research is gathered by the research routine.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys

SCHEMA_VERSION = "ks-blog-research-v1"
JST = dt.timezone(dt.timedelta(hours=9))
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESEARCH_DIR = ROOT / "blog-research"

SECTION_TITLES = {
    1: "日付と全体の傾向",
    2: "関西の波",
    3: "関西の天気",
    4: "日本のプロ大会",
    5: "WSL",
    6: "画像の雰囲気",
    7: "出典の一覧",
}
REQUIRED_SECTIONS = (1, 2, 3, 4, 5, 6)
SPOTS = ["磯ノ浦", "国府の浜", "生見", "小松海岸", "伊良湖", "静波", "浜詰", "高浜", "白兎"]
MAX_TEXT_CHARS = 8000


def split_sections(text: str) -> dict[int, str]:
    sections: dict[int, str] = {}
    current = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^\s*([1-7])\.\s*(.+?)\s*$", line)
        if m and SECTION_TITLES[int(m.group(1))] in m.group(2):
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current, buf = int(m.group(1)), []
            continue
        if current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    return sections


def wave_rows(section: str) -> dict[str, str]:
    """Map each KS spot to its wave-size cell ('' if the spot line is missing)."""
    rows = {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) < 2:
            continue
        for spot in SPOTS:
            if spot in cells[0]:
                rows[spot] = cells[1]
    return rows


def build(text: str, date: dt.date, now: dt.datetime) -> tuple[dict, list[str]]:
    """Return (payload, problems). verified is True only when problems is empty."""
    problems: list[str] = []
    sections = split_sections(text)
    for i in REQUIRED_SECTIONS:
        if not sections.get(i):
            problems.append(f"missing section {i}. {SECTION_TITLES[i]}")

    first = sections.get(1, "")
    if date.isoformat() not in first and f"{date.month}月{date.day}日" not in first:
        problems.append(f"section 1 does not name the date {date.isoformat()}")

    rows = wave_rows(sections.get(2, ""))
    missing_spots = [s for s in SPOTS if s not in rows]
    if missing_spots:
        problems.append("spot lines missing: " + ", ".join(missing_spots))
    unknown_spots = [s for s, size in rows.items() if size in ("", "不明")]

    body = "\n\n".join(
        f"{i}. {SECTION_TITLES[i]}\n{sections[i]}" for i in REQUIRED_SECTIONS if sections.get(i)
    )
    if re.search(r"https?://", body):
        problems.append("URL found outside the source list (section 7)")
    if len(body) > MAX_TEXT_CHARS:
        problems.append(f"research text too long ({len(body)} > {MAX_TEXT_CHARS} chars)")

    sources = re.findall(r"https?://\S+", sections.get(7, ""))
    payload = {
        "schema_version": SCHEMA_VERSION,
        "date": date.isoformat(),
        "generated_at": now.isoformat(timespec="seconds"),
        "verified": not problems,
        "needs_review": ("【要確認】" in text) or len(unknown_spots) * 2 >= len(SPOTS),
        "unknown_spots": unknown_spots,
        "image_mood": sections.get(6, "").strip(),
        "research_text": body,
        "source_count": len(sources),  # backend metadata only; URLs are not exported
    }
    return payload, problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build blog-research.json from a KS research file.")
    ap.add_argument("--date", help="YYYY-MM-DD (default: today in JST)")
    ap.add_argument("--research", type=pathlib.Path, help="default: blog-research/<date>.md")
    ap.add_argument("--output", type=pathlib.Path, required=True)
    args = ap.parse_args(argv)

    now = dt.datetime.now(JST)
    date = dt.date.fromisoformat(args.date) if args.date else now.date()
    research = args.research or RESEARCH_DIR / f"{date.isoformat()}.md"
    if not research.is_file():
        print(f"ERROR: research file not found: {research}", file=sys.stderr)
        return 1

    payload, problems = build(research.read_text(encoding="utf-8"), date, now)
    if problems:
        print("ERROR: research rejected; nothing written:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"BLOG_RESEARCH_READY date={payload['date']} unknown={payload['unknown_spots']} "
        f"needs_review={payload['needs_review']} chars={len(payload['research_text'])}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
