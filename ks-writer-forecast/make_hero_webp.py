#!/usr/bin/env python3
"""Compose a 1200x675 WebP wave-forecast hero image with badge and Japanese title.

Adapted from klb_make_webp.py for Kansai Surfer KS daily writer forecasts.
Supports random selection when a spot has multiple base images (e.g. isonoura).
"""
from __future__ import annotations

import argparse
import io
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

WIDTH = 1200
HEIGHT = 675
MAX_BYTES = 450_000
MIN_BYTES = 1_000

BADGE_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
)
TITLE_FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
)

NAVY = (11, 29, 42)
SHADOW_INK = (5, 17, 31, 230)
CREAM = (250, 246, 238, 255)
CREAM_SOFT = (242, 234, 217, 255)
CORAL = (240, 124, 100, 255)
OUTLINE = (242, 234, 217, 150)

ROOT = Path(__file__).resolve().parent
SPOTS_DIR = ROOT / "assets" / "spots"
IMAGE_EXTS = {".webp", ".jpg", ".jpeg", ".png"}


def resolve_font_path(candidates: tuple[str, ...]) -> str:
    for path in candidates:
        if Path(path).is_file():
            return path
    raise FileNotFoundError(f"No CJK font found in: {', '.join(candidates)}")


def list_spot_images(spot_key: str, spots_dir: Path = SPOTS_DIR) -> list[Path]:
    folder = spots_dir / spot_key
    if not folder.is_dir():
        raise FileNotFoundError(f"Spot asset directory not found: {folder}")
    files = sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )
    if not files:
        raise FileNotFoundError(f"No base images found in: {folder}")
    return files


def select_spot_image(
    spot_key: str,
    spots_dir: Path = SPOTS_DIR,
    seed: str | int | None = None,
) -> Path:
    """Pick a base image for `spot_key` (random across multiple photos when available)."""
    files = list_spot_images(spot_key, spots_dir=spots_dir)
    if len(files) == 1:
        return files[0]
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    return rng.choice(files)


def make_scrim(position: str) -> Image.Image:
    """Create a smooth dark-navy vertical+horizontal gradient overlay for any corner."""
    alpha_img = Image.new("L", (WIDTH, HEIGHT), 0)
    px = alpha_img.load()
    is_top = position.startswith("top-")
    is_right = position.endswith("-right")
    if is_top:
        max_y = 270
        for y in range(max_y):
            v = ((1.0 - y / max_y) ** 1.6) * 185.0
            for x in range(WIDTH):
                h = (0.55 + 0.45 * (x / WIDTH)) if is_right else (1.0 - 0.45 * (x / WIDTH))
                px[x, y] = int(v * h)
    else:
        start_y = 415
        span = HEIGHT - start_y
        for y in range(start_y, HEIGHT):
            v = (((y - start_y) / span) ** 1.6) * 200.0
            for x in range(WIDTH):
                h = (0.55 + 0.45 * (x / WIDTH)) if is_right else (1.0 - 0.45 * (x / WIDTH))
                px[x, y] = int(v * h)
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (*NAVY, 0))
    scrim.putalpha(alpha_img)
    return scrim


def fit_title_font(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    title_font_path: str,
    max_width: int = 1040,
) -> tuple[ImageFont.FreeTypeFont, int]:
    """Pick the largest Noto Serif CJK Bold size in [38..58] so every line fits."""
    for size in range(58, 37, -2):
        font = ImageFont.truetype(title_font_path, size, index=0)
        widest = max(
            draw.textbbox((0, 0), line, font=font, stroke_width=2)[2]
            - draw.textbbox((0, 0), line, font=font, stroke_width=2)[0]
            for line in lines
        )
        if widest <= max_width:
            return font, size
    font = ImageFont.truetype(title_font_path, 38, index=0)
    return font, 38


def measure_badge(
    draw: ImageDraw.ImageDraw,
    badge: str,
    font: ImageFont.FreeTypeFont,
) -> tuple[list[tuple[str, tuple[int, int, int, int]]], int, int, int]:
    parts = badge.split(None, 1)
    if len(parts) == 2 and parts[0].startswith("#"):
        segments = [(parts[0], CORAL), ("  " + parts[1].strip(), CREAM_SOFT)]
    else:
        segments = [(badge, CREAM_SOFT)]
    total_w = 0.0
    min_y, max_y = 0, 0
    first = True
    for text, _color in segments:
        total_w += draw.textlength(text, font=font)
        bb = draw.textbbox((0, 0), text, font=font)
        if first:
            min_y, max_y = bb[1], bb[3]
            first = False
        else:
            min_y = min(min_y, bb[1])
            max_y = max(max_y, bb[3])
    return segments, int(round(total_w)), min_y, max_y


DEFAULT_WRITER_AVATAR = ROOT / "assets" / "writer" / "avatar.webp"
CYAN_RING = (125, 226, 245, 255)


def draw_writer_badge(
    base: Image.Image,
    avatar_path: Path,
    badge_font: ImageFont.FreeTypeFont,
    label: str = "波予想：朝倉 渚",
) -> Image.Image:
    """Composite circular writer portrait and crisp name pill in bottom-right corner."""
    avatar_size = 168
    margin_r = 34
    margin_b = 26

    # Measure name pill placed just below/overlapping bottom of avatar circle
    measure = ImageDraw.Draw(base)
    label_font = ImageFont.truetype(badge_font.path, 22, index=0)
    lbb = measure.textbbox((0, 0), label, font=label_font)
    lw = lbb[2] - lbb[0]
    lh = lbb[3] - lbb[1]
    pill_pad_x, pill_pad_y = 14, 7
    pill_w = lw + pill_pad_x * 2
    pill_h = lh + pill_pad_y * 2

    # Position circle centered above the pill, anchored to bottom-right
    pill_right = WIDTH - margin_r
    pill_left = pill_right - pill_w
    pill_bottom = HEIGHT - margin_b
    pill_top = pill_bottom - pill_h

    cx = (pill_left + pill_right) // 2
    if cx + avatar_size // 2 > WIDTH - margin_r:
        cx = WIDTH - margin_r - avatar_size // 2
    circle_left = cx - avatar_size // 2
    circle_bottom = pill_top + 14  # slight overlap for polished broadcast badge look
    circle_top = circle_bottom - avatar_size

    # Soft drop shadow behind avatar circle
    shadow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse(
        [circle_left - 4, circle_top + 4, circle_left + avatar_size + 4, circle_top + avatar_size + 10],
        fill=(4, 14, 24, 190),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=10))
    base = Image.alpha_composite(base, shadow)

    # Circular avatar crop
    with Image.open(avatar_path) as av_im:
        av = ImageOps.fit(
            ImageOps.exif_transpose(av_im).convert("RGBA"),
            (avatar_size, avatar_size),
            method=Image.LANCZOS,
            centering=(0.5, 0.25),
        )
    mask = Image.new("L", (avatar_size, avatar_size), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, avatar_size - 1, avatar_size - 1], fill=255)

    av_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    av_layer.paste(av, (circle_left, circle_top), mask)
    ad = ImageDraw.Draw(av_layer)
    ad.ellipse(
        [circle_left - 3, circle_top - 3, circle_left + avatar_size + 2, circle_top + avatar_size + 2],
        outline=CYAN_RING,
        width=4,
    )
    ad.ellipse(
        [circle_left, circle_top, circle_left + avatar_size - 1, circle_top + avatar_size - 1],
        outline=CREAM,
        width=2,
    )
    base = Image.alpha_composite(base, av_layer)

    # Name pill
    pill_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill_layer)
    pd.rounded_rectangle(
        [pill_left, pill_top, pill_right, pill_bottom],
        radius=pill_h // 2,
        fill=(*NAVY, 232),
        outline=CYAN_RING,
        width=2,
    )
    pd.text(
        (pill_left + pill_pad_x - lbb[0], pill_top + pill_pad_y - lbb[1]),
        label,
        font=label_font,
        fill=CREAM,
    )
    return Image.alpha_composite(base, pill_layer)


def compose(
    src: Path,
    dst: Path,
    title: str,
    badge: str = "",
    position: str = "top-left",
    preview_png: Path | None = None,
    writer_avatar: Path | None = DEFAULT_WRITER_AVATAR,
    writer_label: str = "波予想：朝倉 渚",
) -> tuple[int, int]:
    lines = [ln.strip() for ln in title.replace("\\n", "\n").splitlines() if ln.strip()]
    if not lines:
        raise ValueError("title must not be empty")

    badge_font_path = resolve_font_path(BADGE_FONT_CANDIDATES)
    title_font_path = resolve_font_path(TITLE_FONT_CANDIDATES)

    is_top = position.startswith("top-")
    is_right = position.endswith("-right")

    with Image.open(src) as im:
        fitted = ImageOps.fit(
            ImageOps.exif_transpose(im).convert("RGB"),
            (WIDTH, HEIGHT),
            method=Image.LANCZOS,
            centering=(0.5, 0.5),
        )
        base = fitted.convert("RGBA")

    base = Image.alpha_composite(base, make_scrim(position))

    measure_draw = ImageDraw.Draw(base)
    badge_font = ImageFont.truetype(badge_font_path, 24, index=0)
    title_font, title_size = fit_title_font(measure_draw, lines, title_font_path, max_width=1040)
    line_gap = int(round(title_size * 0.24))

    line_metrics = []
    for line in lines:
        bb = measure_draw.textbbox((0, 0), line, font=title_font, stroke_width=2)
        line_metrics.append((line, bb[0], bb[1], bb[2] - bb[0], bb[3] - bb[1]))
    total_title_h = sum(m[4] for m in line_metrics) + line_gap * (len(line_metrics) - 1)

    pad_x, pad_y = 20, 10
    badge_h = 0
    badge_info = None
    if badge.strip():
        segments, bw, b_top, b_bot = measure_badge(measure_draw, badge.strip(), badge_font)
        bh = (b_bot - b_top) + pad_y * 2
        badge_h = bh
        badge_info = (segments, bw, b_top, b_bot, bh)

    left_x = 48
    right_x = WIDTH - 48

    if is_top:
        cur_y = 42
        badge_y = cur_y
        if badge_info is not None:
            cur_y += badge_h + 16
        title_top_y = cur_y
    else:
        bottom_margin = 44
        title_top_y = HEIGHT - bottom_margin - total_title_h
        badge_y = title_top_y - 14 - badge_h

    if badge_info is not None:
        segments, bw, b_top, _b_bot, bh = badge_info
        pill_w = bw + pad_x * 2
        pill_left = (right_x - pill_w) if is_right else left_x
        pill_right = pill_left + pill_w
        pill_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pill_layer)
        pd.rounded_rectangle(
            [pill_left, badge_y, pill_right, badge_y + bh],
            radius=20,
            fill=(*NAVY, 210),
            outline=OUTLINE,
            width=2,
        )
        tx = pill_left + pad_x
        ty = badge_y + pad_y - b_top
        for seg_text, seg_color in segments:
            pd.text((tx, ty), seg_text, font=badge_font, fill=seg_color)
            tx += pd.textlength(seg_text, font=badge_font)
        base = Image.alpha_composite(base, pill_layer)

    shadow_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    y_cursor = title_top_y
    positions = []
    for line, x_off, top_off, line_w, lh in line_metrics:
        draw_x = ((right_x - 20) - line_w - x_off) if is_right else (left_x + 20)
        draw_y = y_cursor - top_off
        positions.append((line, draw_x, draw_y))
        sd.text((draw_x, draw_y + 4), line, font=title_font, fill=SHADOW_INK, stroke_width=2, stroke_fill=SHADOW_INK)
        y_cursor += lh + line_gap
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=7))
    base = Image.alpha_composite(base, shadow_layer)

    fg_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg_layer)
    bar_pad = 3
    bar_left = (right_x - 6) if is_right else left_x
    fd.rounded_rectangle(
        [bar_left, title_top_y + bar_pad, bar_left + 6, title_top_y + total_title_h - bar_pad],
        radius=3,
        fill=CORAL,
    )
    for line, draw_x, draw_y in positions:
        fd.text((draw_x, draw_y), line, font=title_font, fill=CREAM, stroke_width=2, stroke_fill=(*NAVY, 220))
    base = Image.alpha_composite(base, fg_layer)

    if writer_avatar is not None and writer_avatar.is_file():
        base = draw_writer_badge(base, writer_avatar, badge_font, label=writer_label)

    final_rgb = base.convert("RGB")
    if preview_png is not None:
        preview_png.parent.mkdir(parents=True, exist_ok=True)
        final_rgb.save(preview_png, "PNG")

    dst.parent.mkdir(parents=True, exist_ok=True)
    saved_q = 0
    saved_len = 0
    for q in (82, 76, 70, 62, 54):
        buf = io.BytesIO()
        final_rgb.save(buf, "WEBP", quality=q, method=6)
        out = buf.getvalue()
        if MIN_BYTES < len(out) <= MAX_BYTES:
            dst.write_bytes(out)
            saved_q = q
            saved_len = len(out)
            break
    else:
        raise SystemExit(f"WebP exceeded {MAX_BYTES} bytes even at quality=54")

    raw = dst.read_bytes()
    assert MIN_BYTES < len(raw) <= MAX_BYTES and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", "invalid WebP"
    with Image.open(dst) as check:
        assert check.format == "WEBP" and check.size == (WIDTH, HEIGHT), f"unexpected output {check.format} {check.size}"
    return saved_len, saved_q


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compose KS writer wave-forecast hero WebP.")
    src_group = ap.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--input", type=Path, help="Explicit base image path")
    src_group.add_argument("--spot", help="Spot key under assets/spots/<spot> (random when multiple)")
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--title", required=True)
    ap.add_argument("--badge", default="")
    ap.add_argument("--position", choices=("top-left", "top-right", "bottom-left", "bottom-right"), default="top-left")
    ap.add_argument("--seed", default=None, help="Optional RNG seed for reproducible spot image selection")
    ap.add_argument("--spots-dir", type=Path, default=SPOTS_DIR)
    ap.add_argument("--preview-png", type=Path, default=None)
    args = ap.parse_args(argv)

    src = args.input if args.input is not None else select_spot_image(args.spot, spots_dir=args.spots_dir, seed=args.seed)
    saved_len, saved_q = compose(src, args.output, args.title, args.badge, args.position, args.preview_png)
    print(f"VERIFIED: src={src.name} WEBP ({WIDTH}, {HEIGHT}) {saved_len} bytes quality={saved_q} -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
