#!/usr/bin/env python3
"""Convert Kansai Surfer KS spot base photos to 2.5D Japanese anime film style via Gemini API.

Uses GEMINI_API_KEY from the environment (never logged or stored in files).
Skips kounohama/01.webp by default since it is already 2.5D anime-rendered.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent
SPOTS_DIR = ROOT / "assets" / "spots"
TARGET_SIZE = (1200, 675)

DEFAULT_MODELS = (
    "gemini-2.5-flash-image",
    "gemini-2.5-flash-image-preview",
    "gemini-3.1-flash-image-preview",
)

SPOT_DESCRIPTIONS = {
    "isonoura": "Isonoura Beach, Wakayama, Japan",
    "kounohama": "Kounohama (Ise-Shima), Mie, Japan",
    "ikumi": "Ikumi Beach, Kochi, Japan",
    "komatsu": "Komatsu Coast, Tokushima, Japan",
    "irago": "Irago Long Beach, Aichi, Japan",
    "shizunami": "Shizunami Beach, Shizuoka, Japan",
    "hamadutu": "Hamadutu Beach, Kyoto (Sea of Japan), Japan",
    "takahama": "Takahama Beach, Fukui (Sea of Japan), Japan",
    "hakuto": "Hakuto Coast, Tottori (Sea of Japan), Japan",
}


WRITER_REF = ROOT / "assets" / "writer" / "reference" / "nagisa-head-sheet.webp"
WRITER_BODY_REF = ROOT / "assets" / "writer" / "reference" / "nagisa-body-sheet.webp"


def build_prompt(spot_key: str) -> str:
    place = SPOT_DESCRIPTIONS.get(spot_key, f"{spot_key} coast, Japan")
    return (
        f"Create a single cohesive 2.5D Japanese anime film illustration (Makoto Shinkai / realistic painterly anime aesthetic) "
        f"set at {place}, using image 1 as the exact beach/coastline/wave background, image 2 as the face/hair reference, "
        "and image 3 as the EXACT full-body proportion reference for a 27-year-old Japanese female surfer (Nagisa Asakura). "
        "CRITICAL ANATOMY & PROPORTION RULE: Keep completely natural, realistic Japanese adult woman proportions "
        "matching image 3 — especially a NORMAL, COMPACT HUMAN NECK LENGTH where the chin sits naturally close to the "
        "collarbone and shoulders (NEVER elongate or stretch her neck, torso, or head-to-shoulder distance; no giraffe neck). "
        "Place Nagisa naturally standing on the right third of the sandy beach foreground (natural medium waist-up / "
        "three-quarter shot, slightly angled toward the waves while looking back toward the camera with a relaxed smile), "
        "matching her face from image 2 (short wavy ash-brown bob hair with light see-through bangs, warm natural smile, "
        "small beauty mark under her left lower lip, healthy lightly sun-kissed skin). "
        "She wears a sleek black winter surfer wetsuit with a LOW, SNUG neckline resting naturally right at her collarbone "
        "(NOT a tall stretched turtleneck collar) and holds a white shortboard comfortably under her arm, naturally lit by "
        "the same crisp morning coastal sunlight and sea breeze as the scene. "
        "Preserve the coastline, landmarks, mountain ridge, and clean ocean swells from image 1 on the left and center. "
        "Keep the top-left sky area clean and uncluttered for a headline overlay. "
        "NOT a pasted cutout or sticker — drawn in the exact same realistic 2.5D anime film style and lighting as the scenery. "
        "Strictly NO text, NO letters, NO numbers, NO logos, NO watermarks, NO UI."
    )


def image_to_png_b64(path: pathlib.Path) -> str:
    with Image.open(path) as im:
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def call_gemini_image(
    api_key: str,
    model: str,
    src_path: pathlib.Path,
    prompt: str,
    writer_ref: pathlib.Path | None = WRITER_REF,
    writer_body_ref: pathlib.Path | None = WRITER_BODY_REF,
    timeout: int = 90,
) -> bytes:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    parts: list[dict] = [
        {
            "inlineData": {
                "mimeType": "image/png",
                "data": image_to_png_b64(src_path),
            }
        }
    ]
    for ref in (writer_ref, writer_body_ref):
        if ref is not None and ref.is_file():
            parts.append(
                {
                    "inlineData": {
                        "mimeType": "image/png",
                        "data": image_to_png_b64(ref),
                    }
                }
            )
    parts.append({"text": prompt})
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "16:9"},
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.load(resp)
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    raise RuntimeError(f"Model {model} returned no image data")


def save_16_9_webp(raw_bytes: bytes, dst: pathlib.Path) -> int:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        im.load()
        fitted = ImageOps.fit(im.convert("RGB"), TARGET_SIZE, method=Image.LANCZOS, centering=(0.5, 0.5))
        buf = io.BytesIO()
        fitted.save(buf, "WEBP", quality=82, method=6)
        out = buf.getvalue()
    if len(out) < 1_000:
        raise RuntimeError("Generated WebP unexpectedly small")
    dst.write_bytes(out)
    return len(out)


def convert_one(
    api_key: str,
    models: tuple[str, ...],
    spot_key: str,
    img_path: pathlib.Path,
) -> tuple[str, int]:
    prompt = build_prompt(spot_key)
    last_err: Exception | None = None
    for model in models:
        try:
            raw = call_gemini_image(api_key, model, img_path, prompt)
            size = save_16_9_webp(raw, img_path)
            return model, size
        except urllib.error.HTTPError as exc:
            body_preview = ""
            try:
                body_preview = exc.read(300).decode("utf-8", errors="replace")
            except Exception:
                pass
            last_err = RuntimeError(f"model={model} HTTP {exc.code}: {body_preview}")
            if exc.code == 404:
                continue
            raise last_err from exc
        except Exception as exc:
            last_err = exc
            raise
    raise last_err or RuntimeError("No image model succeeded")


def collect_targets(
    spots_dir: pathlib.Path,
    only_spots: list[str] | None,
    include_kounohama: bool = True,
) -> list[tuple[str, pathlib.Path]]:
    targets: list[tuple[str, pathlib.Path]] = []
    for spot_dir in sorted(spots_dir.iterdir()):
        if not spot_dir.is_dir():
            continue
        spot_key = spot_dir.name
        if only_spots and spot_key not in only_spots:
            continue
        if spot_key == "kounohama" and not include_kounohama:
            continue
        for img in sorted(spot_dir.glob("*.webp")):
            targets.append((spot_key, img))
    return targets


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert KS spot base photos to 2.5D anime via Gemini API.")
    ap.add_argument("--spots-dir", type=pathlib.Path, default=SPOTS_DIR)
    ap.add_argument("--spots", nargs="*", default=None, help="Optional subset of spot keys to convert")
    ap.add_argument("--include-kounohama", action="store_true", help="Also regenerate kounohama/01.webp")
    ap.add_argument("--model", default=None, help="Explicit Gemini image model override")
    ap.add_argument("--delay-sec", type=float, default=2.0, help="Pause between API requests")
    ap.add_argument("--dry-run", action="store_true", help="List target images without calling API")
    args = ap.parse_args(argv)

    targets = collect_targets(args.spots_dir, args.spots, args.include_kounohama)
    if not targets:
        print("No target spot images selected.")
        return 0

    if args.dry_run:
        for spot_key, img in targets:
            print(f"DRY_RUN: {spot_key}/{img.name}")
        return 0

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable is not set", file=sys.stderr)
        return 1

    models = (args.model,) if args.model else DEFAULT_MODELS
    succeeded = 0
    for idx, (spot_key, img) in enumerate(targets, start=1):
        print(f"[{idx}/{len(targets)}] Converting {spot_key}/{img.name} ...", flush=True)
        model_used, size = convert_one(api_key, models, spot_key, img)
        print(f"  OK {spot_key}/{img.name} ({size} bytes, model={model_used})", flush=True)
        succeeded += 1
        if idx < len(targets) and args.delay_sec > 0:
            time.sleep(args.delay_sec)

    print(f"CONVERTED_25D: {succeeded}/{len(targets)} images")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
