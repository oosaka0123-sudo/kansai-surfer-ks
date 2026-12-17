"""Stage a reviewed Haiku morning article locally; never publish or call a model."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sys

import daily_blog

JST = dt.timezone(dt.timedelta(hours=9))


def stage(material, article, out):
    date = dt.date.fromisoformat(material["date"])
    if material["slot"] != "morning" or material["search_model"] != "GPT-6.2 Astra":
        raise ValueError("requires a verified Astra morning handoff")
    if material["ranking_status"] != "held":
        raise ValueError("only no-ranking drafts are supported by this handoff")
    if article["model"] != "claude-haiku-5-5" or not article["response_id"]:
        raise ValueError("a reviewed Haiku response receipt is required")
    digest = hashlib.sha256(json.dumps(material, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if article["material_sha256"] != digest:
        raise ValueError("article receipt does not match the research material")
    for value in (material["checked_at"], article["updated_at"]):
        stamp = dt.datetime.fromisoformat(value)
        if stamp.tzinfo is None or stamp.astimezone(JST).date() != date:
            raise ValueError("timestamp is not on the morning article date")
    if dt.datetime.fromisoformat(article["updated_at"]) < dt.datetime.fromisoformat(material["checked_at"]):
        raise ValueError("article timestamp precedes research")
    weather = material["osaka_weather"].strip()
    body = article["body"].strip()
    if not weather or not body.startswith(weather + "\n\n"):
        raise ValueError("the verified Osaka weather must appear first")
    if re.search(r"\d\s*(?:位|点)|BEST\s*9|\d(?:\.\d+)?\s*m(?:/s)?\b", body, re.I):
        raise ValueError("unverified scores, rankings or wave figures are not allowed")
    title = article["title"]
    if any(c in title for c in "\r\n") or "---sources---" in body:
        raise ValueError("unexpected metadata or source delimiter")
    sources = material["sources"]
    if not isinstance(sources, list) or not sources or not all(
            isinstance(url, str) and re.fullmatch(r"https://[^\s]+", url) for url in sources):
        raise ValueError("verified source URLs are required")
    name = f"{date.isoformat()}.md"
    raw = (f"---\ntitle: {title}\ndate: {date}\nplace: Kansai\n"
           f"updated_at: {article['updated_at']}\n---\n{body}\n---sources---\n"
           + "\n".join(sources) + "\n")
    errors = daily_blog.validate(daily_blog.parse(raw, name), name)
    if errors:
        raise ValueError("; ".join(errors))
    out.mkdir(parents=True, exist_ok=True)
    path = out / name
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(raw)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("material", "article", "out"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    try:
        print(stage(json.loads(args.material.read_text(encoding="utf-8")),
                    json.loads(args.article.read_text(encoding="utf-8")), args.out))
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print(f"Draft not staged: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())