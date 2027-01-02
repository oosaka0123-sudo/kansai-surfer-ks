#!/usr/bin/env python3
"""Generate exactly ONE WebP image via Gemini API for PR-based replacement.

Safety guarantees:
- Reads GEMINI_API_KEY only from the environment; never prints, logs, or stores it.
- Makes at most ONE HTTP request to the Gemini API (no automatic retries).
- Allows only explicitly whitelisted .webp target paths inside the repo.
- Validates model name against an explicit allowlist.
- Never modifies main or deploys to production (handled strictly via PR).
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from typing import Callable

DEFAULT_MODEL = "gemini-2.5-flash-image"
ALLOWED_MODELS = (
    "gemini-2.5-flash-image",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-image-preview",
)
TARGET_PATH_RE = re.compile(
    r"^(?:ks-morning-wave/assets|ks-writer-forecast/assets|blog-morning/img)/[A-Za-z0-9_./-]+\.webp$"
)
REF_PATH_RE = re.compile(
    r"^(?:ks-morning-wave/assets|ks-writer-forecast/assets|blog-morning/img)/[A-Za-z0-9_./-]+\.(?:webp|png|jpe?g)$"
)
MAX_REF_IMAGES = 3
MAX_PROMPT_CHARS = 1500
DEFAULT_WIDTH = 1200
DEFAULT_HEIGHT = 675
DEFAULT_MAX_BYTES = 450_000


def validate_target_path(path_str: str) -> pathlib.PurePosixPath:
    """Validate that target_path is a safe relative .webp path in an allowed directory."""
    cleaned = path_str.strip()
    if not cleaned or cleaned.startswith("/") or "\\" in cleaned:
        raise ValueError(f"target_path must be a relative POSIX path: {path_str!r}")
    parts = cleaned.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"target_path contains disallowed segment: {path_str!r}")
    if not TARGET_PATH_RE.fullmatch(cleaned):
        raise ValueError(
            "target_path must be a .webp file under ks-morning-wave/assets/, "
            f"ks-writer-forecast/assets/, or blog-morning/img/: {path_str!r}"
        )
    return pathlib.PurePosixPath(cleaned)


def validate_ref_paths(raw: str | None) -> list[pathlib.PurePosixPath]:
    """Validate optional comma- or space-separated reference image paths."""
    if not raw or not raw.strip():
        return []
    tokens = [t.strip() for t in re.split(r"[\s,]+", raw.strip()) if t.strip()]
    if len(tokens) > MAX_REF_IMAGES:
        raise ValueError(f"at most {MAX_REF_IMAGES} reference images are allowed")
    validated: list[pathlib.PurePosixPath] = []
    for token in tokens:
        if token.startswith("/") or "\\" in token:
            raise ValueError(f"ref_path must be a relative POSIX path: {token!r}")
        parts = token.split("/")
        if any(p in ("", ".", "..") for p in parts):
            raise ValueError(f"ref_path contains disallowed segment: {token!r}")
        if not REF_PATH_RE.fullmatch(token):
            raise ValueError(
                "ref_path must be a .webp/.png/.jpg/.jpeg file under "
                f"ks-morning-wave/assets/, ks-writer-forecast/assets/, or blog-morning/img/: {token!r}"
            )
        validated.append(pathlib.PurePosixPath(token))
    return validated


def _mime_for_path(path: pathlib.PurePosixPath) -> str:
    ext = path.suffix.lower()
    if ext == ".webp":
        return "image/webp"
    if ext == ".png":
        return "image/png"
    return "image/jpeg"


def validate_model(model: str | None) -> str:
    """Validate requested model against the explicit allowlist."""
    chosen = (model or "").strip() or DEFAULT_MODEL
    if chosen not in ALLOWED_MODELS:
        raise ValueError(
            f"unsupported model {chosen!r}; allowed: {', '.join(ALLOWED_MODELS)}"
        )
    return chosen


def validate_prompt(prompt: str) -> str:
    """Validate prompt is non-empty and within a conservative length bound."""
    cleaned = prompt.strip()
    if not cleaned:
        raise ValueError("prompt is required")
    if len(cleaned) > MAX_PROMPT_CHARS:
        raise ValueError(f"prompt exceeds max length ({MAX_PROMPT_CHARS} chars)")
    return cleaned


def extract_image_bytes(response: dict) -> bytes:
    """Extract the first inline image payload from a Gemini generateContent response."""
    for candidate in response.get("candidates") or []:
        content = candidate.get("content") or {}
        for part in content.get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data") or {}
            b64 = inline.get("data")
            mime = str(inline.get("mimeType") or inline.get("mime_type") or "")
            if b64 and mime.startswith("image/"):
                return base64.b64decode(b64)
    raise ValueError("no image data found in Gemini API response")


def call_gemini_once(
    api_key: str,
    model: str,
    prompt: str,
    *,
    ref_images: list[tuple[str, bytes]] | None = None,
    opener: Callable[..., object] = urllib.request.urlopen,
    timeout: int = 90,
) -> bytes:
    """Send exactly ONE image generation request with zero retries and no key leakage."""
    if not api_key or not api_key.strip():
        raise ValueError("GEMINI_API_KEY environment variable is not set")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    parts: list[dict[str, object]] = []
    for mime_type, raw_ref in ref_images or []:
        parts.append(
            {
                "inlineData": {
                    "mimeType": mime_type,
                    "data": base64.b64encode(raw_ref).decode("ascii"),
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
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key.strip(),
        },
        method="POST",
    )
    try:
        with opener(req, timeout=timeout) as resp:  # type: ignore[attr-defined]
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        # Never print response body or headers to avoid leaking sensitive details.
        raise RuntimeError(f"Gemini API request failed with HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        reason = type(exc.reason).__name__ if exc.reason is not None else "URLError"
        raise RuntimeError(f"Gemini API network error ({reason})") from None

    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Gemini API returned invalid JSON") from None

    return extract_image_bytes(parsed)


def convert_to_webp(
    raw_bytes: bytes,
    out_path: pathlib.Path,
    *,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> int:
    """Center-crop/resize to target dimensions and save as WebP within max_bytes."""
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(raw_bytes)) as img:
        rgb = ImageOps.exif_transpose(img).convert("RGB")
        fitted = ImageOps.fit(
            rgb,
            (width, height),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        for quality in (86, 80, 74, 68, 60):
            buf = io.BytesIO()
            fitted.save(buf, format="WEBP", quality=quality, method=6)
            data = buf.getvalue()
            if len(data) <= max_bytes:
                out_path.write_bytes(data)
                return len(data)
    raise ValueError(f"generated WebP exceeds max_bytes ({max_bytes})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate a single 1200x675 WebP image via Gemini API (no retries)."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("validate", "generate"):
        p = sub.add_parser(name)
        p.add_argument("--target-path", required=True)
        p.add_argument("--prompt", required=True)
        p.add_argument("--model", default=DEFAULT_MODEL)
        p.add_argument("--ref-paths", default="")

    args = parser.parse_args(argv)
    target = validate_target_path(args.target_path)
    prompt = validate_prompt(args.prompt)
    model = validate_model(args.model)
    ref_paths = validate_ref_paths(args.ref_paths)

    ref_images: list[tuple[str, bytes]] = []
    for rp in ref_paths:
        disk = pathlib.Path(str(rp))
        if not disk.is_file():
            raise FileNotFoundError(f"reference image not found: {rp}")
        ref_images.append((_mime_for_path(rp), disk.read_bytes()))

    if args.cmd == "validate":
        print(
            f"VALID target={target} model={model} "
            f"prompt_chars={len(prompt)} refs={len(ref_images)}"
        )
        return 0

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY is not set", file=sys.stderr)
        return 1

    raw_image = call_gemini_once(api_key, model, prompt, ref_images=ref_images)
    size = convert_to_webp(raw_image, pathlib.Path(str(target)))
    print(f"GENERATED target={target} model={model} refs={len(ref_images)} bytes={size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
