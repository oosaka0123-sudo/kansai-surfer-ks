#!/usr/bin/env python3
"""One header image per day for the Kansai daily blog (/daily/).

At most one Gemini (gemini-2.5-flash-image) image is made per day, for the
Claude post of that day. The GPT page of the same day shows the same image.
Any failure (no key, API error, bad image) leaves the day on the SVG fallback
drawn by svg_fallback(); the page never breaks.

The once-a-day limit is kept on the server, not here: the publish workflow
lists /kansai/daily/ and uploads DATE/hero-attempt.txt *before* calling
Gemini, so a later run of the same day never calls it again, even if the
first call failed. A second image for a day, or another model, needs the
owner's approval.

Commands (used by .github/workflows/daily-blog-publish.yml):
  plan --listing FILE --posts-dir DIR --today YYYY-MM-DD --dates-out FILE
      Reads an lftp `find` listing of /kansai/daily, writes the days that
      already have hero.jpg to --dates-out and prints GENERATE=yes|no.
  generate --post FILE --out FILE
      Calls Gemini once (GEMINI_API_KEY) and writes a JPEG. Exit 0 = image
      written, exit 2 = no image (SVG stays). Never prints the key.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import io
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

MODEL = "gemini-2.5-flash-image"
ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
IMAGE_NAME = "hero.jpg"
ATTEMPT_NAME = "hero-attempt.txt"
MAX_BYTES = 700_000
WIDTH = 1280
CAPTION = "画像はAI（Gemini）で作ったイメージです。実際の波の様子ではありません。"
DAY_RE = re.compile(r"(20\d{2}-\d{2}-\d{2})/(" + re.escape(IMAGE_NAME) + "|" + re.escape(ATTEMPT_NAME) + r")$")

PROMPT = (
    "Photorealistic wide landscape photo for a Japanese surf report blog header. "
    "Scene: a quiet surf beach on the Kansai coast of Japan (Wakayama / Mie style coastline, "
    "pine trees or low green hills, sandy beach) on a {season} morning, natural light, "
    "gentle rideable waves, one or two small distant surfers seen from far away at most. "
    "Mood keyword from today's article title: {mood}. "
    "No text, no letters, no numbers, no logos, no watermarks, no signs, no close-up people, "
    "no recognizable faces, no famous landmarks. Calm, honest, documentary style, deep navy and teal tones."
)


def season(month: int) -> str:
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(month, "autumn")


def build_prompt(post: dict) -> str:
    month = int(post["date"][5:7])
    title = re.sub(r"[<>{}\"`]", "", post.get("title", ""))[:80]
    return PROMPT.format(season=season(month), mood=title or "calm sea")


def parse_listing(text: str) -> tuple[set[str], set[str]]:
    """Return (days with hero.jpg, days already attempted) from an lftp listing."""
    images, attempts = set(), set()
    for line in text.splitlines():
        m = DAY_RE.search(line.strip())
        if m:
            (images if m.group(2) == IMAGE_NAME else attempts).add(m.group(1))
    return images, attempts | images


def should_generate(today: str, posts_dir: pathlib.Path, listing: str) -> bool:
    _, attempted = parse_listing(listing)
    return (posts_dir / f"{today}.md").is_file() and today not in attempted


def extract_image(response: dict) -> bytes:
    for cand in response.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            data = (part.get("inlineData") or part.get("inline_data") or {})
            if data.get("data") and str(data.get("mimeType") or data.get("mime_type") or "").startswith("image/"):
                return base64.b64decode(data["data"])
    raise ValueError("no image in Gemini response")


def to_jpeg(raw: bytes) -> bytes:
    from PIL import Image  # installed by the workflow; missing -> SVG fallback

    img = Image.open(io.BytesIO(raw))
    img.load()
    if img.width < 600 or img.height < 300:
        raise ValueError(f"image too small: {img.width}x{img.height}")
    img = img.convert("RGB")
    if img.width > WIDTH:
        img = img.resize((WIDTH, round(img.height * WIDTH / img.width)), Image.LANCZOS)
    for quality in (82, 72, 62):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
        if buf.tell() <= MAX_BYTES:
            return buf.getvalue()
    raise ValueError("image too large after compression")


def request_image(api_key: str, prompt: str, timeout: int = 120) -> bytes:
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}},
    }).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "Content-Type": "application/json", "x-goog-api-key": api_key})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return extract_image(json.loads(res.read()))


def generate(post_file: pathlib.Path, out: pathlib.Path, api_key: str, fetch=request_image) -> bool:
    import daily_blog

    try:
        post = daily_blog.parse(post_file.read_text(encoding="utf-8"), post_file.name)
        jpeg = to_jpeg(fetch(api_key, build_prompt(post)))
    except urllib.error.HTTPError as exc:
        print(f"GEMINI_IMAGE_FAILED: HTTP {exc.code}", file=sys.stderr)
        return False
    except Exception as exc:  # noqa: BLE001 - any failure keeps the SVG
        print(f"GEMINI_IMAGE_FAILED: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr)
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(jpeg)
    print(f"GEMINI_IMAGE_OK {out.name} {len(jpeg)} bytes")
    return True


def svg_fallback(day: str, title: str) -> str:
    """Small inline SVG (no script) whose waves change a little with the date."""
    h = hashlib.sha256(day.encode()).digest()
    sky = ("#0a1520", "#0e2233", "#122a3d")[h[0] % 3]
    sun_x = 140 + h[1] * 3
    waves = []
    for i, (color, base) in enumerate((("#14415c", 300), ("#0f6c8c", 345), ("#2a9bb8", 390), ("#e8eef1", 430))):
        amp = 8 + h[2 + i] % 14
        length = 120 + h[6 + i] % 80
        d = f"M0 {base}"
        x = 0
        while x < 1200:
            d += f" q{length / 2:.0f} {-amp} {length} 0"
            x += length
        d += " V630 H0 Z"
        waves.append(f"<path d=\"{d}\" fill=\"{color}\" opacity=\"{0.95 - i * 0.12:.2f}\"/>")
    label = html.escape(title)
    return (
        f"<svg class=\"hero-svg\" viewBox=\"0 0 1200 630\" role=\"img\" aria-label=\"{label}\" "
        f"xmlns=\"http://www.w3.org/2000/svg\"><rect width=\"1200\" height=\"630\" fill=\"{sky}\"/>"
        f"<circle cx=\"{sun_x}\" cy=\"170\" r=\"62\" fill=\"#f2c14e\" opacity=\".85\"/>{''.join(waves)}</svg>"
    )


def hero_html(day: str, title: str, src: str | None) -> str:
    if src:
        return (f"<figure class=\"hero\"><img src=\"{html.escape(src)}\" width=\"1280\" height=\"720\" "
                f"alt=\"{html.escape(title)}のイメージ画像\" loading=\"eager\" decoding=\"async\">"
                f"<figcaption>{html.escape(CAPTION)}</figcaption></figure>")
    return f"<figure class=\"hero\">{svg_fallback(day, title)}</figure>"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--listing", type=pathlib.Path, required=True)
    p.add_argument("--posts-dir", type=pathlib.Path, required=True)
    p.add_argument("--today", required=True)
    p.add_argument("--dates-out", type=pathlib.Path, required=True)
    g = sub.add_parser("generate")
    g.add_argument("--post", type=pathlib.Path, required=True)
    g.add_argument("--out", type=pathlib.Path, required=True)
    args = ap.parse_args(argv)
    if args.cmd == "plan":
        listing = args.listing.read_text(encoding="utf-8") if args.listing.is_file() else ""
        images, _ = parse_listing(listing)
        args.dates_out.write_text("".join(f"{d}\n" for d in sorted(images)), encoding="utf-8")
        print("GENERATE=" + ("yes" if should_generate(args.today, args.posts_dir, listing) else "no"))
        return 0
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("GEMINI_IMAGE_SKIPPED: GEMINI_API_KEY is not set", file=sys.stderr)
        return 2
    return 0 if generate(args.post, args.out, key) else 2


if __name__ == "__main__":
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    sys.exit(main())
