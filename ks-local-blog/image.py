"""3. 画像部: 関西の地域ブログの記事ごとに1枚の画像を Google Gemini API で作り、
キャラクター（季節服・多彩構図）＋地域/カテゴリバッジ＋短めタイトル入りの 1200x675 WebP を生成する。

  - モデル gemini-2.5-flash-image、Flex 枠（service_tier "flex"、1枚およそ6円）
  - 1記事1枚、日本時間の1日に1枚まで（1日3本の試行期間 config.json の desks_until まで＝2027-01-15 までは、
    部署ごとに1枚・1日3枚まで）。
    通常運用では API を呼ぶ前に ledger.json に日付（2枚目からは「日付#2」「日付#3」）を予約し、
    ワークフローがその予約をコンテンツブランチに push してから呼ぶ（二重課金防止）
  - 1日の呼び出しは2回まで。2回目は 429/503 のあと60秒待ってからだけ。200 の答えは二度と呼ばない
  - 失敗したとき、または GEMINI_API_KEY が無いときは何も作らず、記事は SVG のイラストのまま
  - リポジトリ同梱のキャラクター三面図リファレンスを参照し、記事の季節・場所・カテゴリに合う服装と
    同日3本で重複しないランダム構図（配置・画角・ポーズ）で生成し、キャラと反対側の隅に短めタイトルを合成する

  python3 -E image.py reserve    --dir=POSTS --images=IMAGES [--today=YYYY-MM-DD]
  python3 -E image.py svg        --dir=POSTS --post=ID
  python3 -E image.py generate   --dir=POSTS --images=IMAGES --post=ID [--input=PNG]
  python3 -E image.py regenerate --dir=POSTS --images=IMAGES --post=ID   # 明示的な手動差し替え用
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import localblog  # noqa: E402

MODEL = "gemini-2.5-flash-image"
ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
MAX_CALLS = 2
MAX_BYTES = 450_000
MAX_RAW = 12_000_000
MAX_INPUT = 4_000_000
WIDTH = 1200
HEIGHT = 675

CHAR_REF_CANDIDATES = (
    REPO_ROOT / "ks-writer-forecast" / "assets" / "writer" / "reference" / "nagisa-head-sheet.webp",
    REPO_ROOT / "ks-writer-forecast" / "assets" / "writer" / "reference" / "nagisa-body-sheet.webp",
)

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

SCENES = {
    "isonoura": "a calm sandy bay on the northern Wakayama coast near Kada, with small green islands offshore",
    "kounohama": "a long sandy beach on the Shima peninsula in Ise-Shima, with pine trees and a rocky headland",
    "ikumi": "a sandy beach in a small bay on the southeastern Shikoku coast, surrounded by steep green hills",
    "komatsu": "a long straight beach backed by a pine forest near Tokushima city, facing the Kii Channel",
    "irago": "the tip of the Atsumi peninsula at Cape Irago, a long beach and coastal fields with a white lighthouse in the distance",
    "shizunami": "a wide sandy beach on the Shizuoka coast facing Suruga Bay, with a small fishing harbor and breakwater",
    "hamadutu": "a long sandy beach on the Tango coast of the Sea of Japan, with gentle green hills",
    "takahama": "a clear-water beach on the Wakasa Bay coast of the Sea of Japan, with a coastal headland and quiet town",
    "hakuto": "the Tottori coast near Hakuto and the Tottori Sand Dunes on the Sea of Japan, with wide wind-sculpted sand ridges",
    "osaka": "historic shrine grounds and waterfront heritage in southern Osaka near Osaka Bay, with vermilion pillars, stone lanterns, and pines",
    "kyoto": "a quiet old street of wooden machiya houses and green hills in Kyoto",
    "hyogo": "the Kobe and Awaji Island waterfront on the Seto Inland Sea, with harbor lights and sea views",
    "nara": "gentle green hills, quiet historic alleys, and old wooden temple roofs in Nara",
    "shiga": "the calm shore of Lake Biwa and historic canal-side white-walled storehouses in Shiga",
    "nanki": "the Nanki coast of southern Wakayama, with white rock cliffs and a deep blue Pacific sea",
    "shimanto": "the clear blue Shimanto River with a low concrete submersible bridge (chinkabashi) and peaceful hills in western Kochi",
    "mikuni": "the Echizen coast near Mikuni in Fukui on the Sea of Japan, with dramatic dark columnar rock cliffs",
    "kanazawa": "historic Kanazawa castle park, traditional stone walls, and the Sea of Japan coast nearby",
    "kochi": "a historic white-walled hillside castle and coastal pines in Kochi overlooking the Pacific region",
    "shimane": "a dramatic rocky cape with a tall white historic stone lighthouse overlooking the deep blue Sea of Japan in Izumo, Shimane",
    "kansai": "the scenic coast and historic towns of western Japan with green hills and blue sea",
}
THEMES = {
    "event": "a vibrant local seasonal event or festival atmosphere (lanterns, outdoor exhibits, or blooming seasonal displays, no crowds)",
    "gourmet": "delicious local specialty food served on a rustic wooden table outdoors near the coast, no shop front or signs",
    "town": "a charming quiet local town street, waterfront promenade, or museum exhibition atmosphere, no shop signs",
    "season": "rich seasonal natural scenery (flowers, waterfalls, river, coastal cliffs, or crisp seasonal light)",
    "culture": "quiet historic Japanese shrine, castle, lighthouse, or traditional stone pathway with rich cultural atmosphere",
    "ocean": "clean sparkling ocean, coastal headland, and crisp sea breeze",
}

OUTFITS_BY_SEASON = {
    "winter": (
        "a deep navy wool coat over a cream turtleneck knit, a soft plaid scarf, dark jeans, and brown boots",
        "a camel corduroy jacket over a warm heather-gray hoodie, soft cream scarf, dark trousers, and ankle boots",
        "a soft olive-green quilted winter jacket over a cream chunky knit sweater, beige scarf, denim jeans, and boots",
        "a cozy cream fleece jacket with a navy ribbed scarf, warm knit gloves, and winter casual trousers",
        "a charcoal windproof winter parka with a soft cream knit scarf, dark jeans, and outdoor boots",
        "a burgundy wool coat over a white rib sweater with a warm cream scarf and dark pants",
    ),
    "spring": (
        "a light beige trench-style spring jacket over a striped cotton shirt, denim jeans, and sneakers",
        "a soft sage-green light cardigan over a white tee, relaxed casual pants, and light walking shoes",
        "a light denim jacket over a pastel knit top, casual skirt or chinos, and canvas sneakers",
    ),
    "summer": (
        "an airy white linen button-up shirt loosely worn over a casual tank top, light cotton shorts, and sandals",
        "a relaxed pale-blue summer cotton T-shirt, breezy wide-leg linen trousers, and casual sandals",
        "a light cream short-sleeve open-collar resort shirt, casual denim shorts, and canvas slip-ons",
    ),
    "autumn": (
        "a warm rust-colored light mountain parka over a white long-sleeve tee, denim jeans, and sneakers",
        "a cozy oatmeal sweatshirt with a light plaid overshirt, dark casual pants, and boots",
        "a soft camel knit cardigan over a cream blouse, corduroy pants, and ankle boots",
    ),
}

# Three guaranteed-distinct clusters so 3 posts on the same day never share placement, shot scale, or title corner.
COMPOSITION_CLUSTERS = (
    # Cluster 0: Character on LEFT third -> Title in TOP-RIGHT corner
    (
        {
            "position": "top-right",
            "framing": "Medium 50mm waist-up walking shot, character placed in the left third of the frame",
            "pose": "walking naturally along the scenic path while glancing gently over her shoulder toward the camera with a warm relaxed smile, one hand holding a plain canvas tote",
            "space": "Leave clean uncluttered sky and soft distant background in the upper-right area for text overlay.",
        },
        {
            "position": "top-right",
            "framing": "Close-up 85mm portrait shot (chest-up with creamy soft bokeh background), character placed in the left third of the frame",
            "pose": "leaning slightly near the seasonal scenery or coastal breeze with a soft natural smile, gently holding her scarf or hair",
            "space": "Leave clean uncluttered natural sky or softly blurred sunlit scenery in the upper-right area for text overlay (never a black void, vignette fade, or empty dark border).",
        },
        {
            "position": "top-right",
            "framing": "Wide-angle 24mm full-body scenic shot, character placed smaller in the left-center midground to showcase the grand landscape",
            "pose": "standing in a relaxed three-quarter stride admiring the scenery and turning slightly with a bright smile as the breeze moves her hair",
            "space": "Leave wide clean uncluttered sky in the upper-right area for text overlay.",
        },
    ),
    # Cluster 1: Character on RIGHT third -> Title in TOP-LEFT corner
    (
        {
            "position": "top-left",
            "framing": "Wide-angle 24mm scenic full-body to three-quarter shot, character placed in the right third of the frame",
            "pose": "walking forward along the scenic walkway and turning back over her shoulder with a cheerful natural smile",
            "space": "Leave clean uncluttered sky and open scenery in the upper-left area for text overlay.",
        },
        {
            "position": "top-left",
            "framing": "Medium 50mm seated side-profile to three-quarter shot, character placed in the right third of the frame",
            "pose": "sitting calmly on a stone ledge or wooden bench admiring the view in gentle three-quarter profile with a peaceful smile",
            "space": "Leave clean uncluttered sky and open distance in the upper-left area for text overlay.",
        },
        {
            "position": "top-left",
            "framing": "Low-angle 28mm dynamic scenic shot, character placed in the right third looking slightly up toward the landmark",
            "pose": "pausing mid-stroll with one hand lightly touching her scarf against the breeze, turning with a natural welcoming smile",
            "space": "Leave clean uncluttered sky in the upper-left area for text overlay.",
        },
    ),
    # Cluster 2: Character in RIGHT or LEFT midground -> Title in BOTTOM-LEFT or BOTTOM-RIGHT corner
    (
        {
            "position": "bottom-left",
            "framing": "Dramatic wide-angle 28mm three-quarter shot (knee-up), character placed in the right third of the frame",
            "pose": "gazing across the expansive landscape in diagonal three-quarter profile, lightly brushing windswept hair from her cheek with a serene smile",
            "space": "Leave calm darker water, foliage, or shaded foreground in the lower-left corner unobstructed for text overlay.",
        },
        {
            "position": "bottom-right",
            "framing": "Slightly high-angle 50mm lifestyle shot, character placed in the left third of the frame",
            "pose": "holding a warm paper cup or enjoying the local atmosphere with a relaxed candid smile looking toward the scenery",
            "space": "Leave calm shaded ground, stone path, or dark water in the lower-right corner unobstructed for text overlay.",
        },
        {
            "position": "bottom-left",
            "framing": "Medium-wide 35mm scenic shot, character placed in the upper-right midground along the scenic trail",
            "pose": "pausing gently beside the railing or stone path with both hands clasped loosely in front, smiling naturally toward the camera",
            "space": "Leave calm shaded foreground or water surface in the lower-left corner unobstructed for text overlay.",
        },
    ),
)


def season(date: str) -> str:
    m = int(date[5:7])
    return "spring" if 3 <= m <= 5 else "summer" if 6 <= m <= 8 else "autumn" if 9 <= m <= 11 else "winter"


def _post_hash(pid: str) -> int:
    return int(hashlib.sha256(pid.encode("utf-8")).hexdigest()[:8], 16)


def select_layout(post: dict, posts: dict | None = None) -> tuple[dict, str]:
    """Deterministically pick a varied composition preset & outfit (no same-day duplicates)."""
    pid = str(post.get("_id") or f"{post.get('date', '2026-12-31')}-{post.get('slug', 'post')}")
    date = str(post.get("date", "2026-12-31"))
    h = _post_hash(pid)
    day_seed = _post_hash(date)
    if posts:
        same_day = sorted(k for k, v in posts.items() if isinstance(v, dict) and v.get("date") == date)
        day_idx = same_day.index(pid) if pid in same_day else (h % 3)
    else:
        day_idx = h % 3
    cluster_idx = (day_seed + day_idx) % len(COMPOSITION_CLUSTERS)
    cluster = COMPOSITION_CLUSTERS[cluster_idx]
    preset = cluster[(h // 7) % len(cluster)]
    outfits = OUTFITS_BY_SEASON.get(season(date), OUTFITS_BY_SEASON["winter"])
    outfit = outfits[(day_seed + day_idx) % len(outfits)]
    return preset, outfit


def load_character_refs() -> list[bytes]:
    """Load bundled character turnaround sheets as PNG bytes when available."""
    out: list[bytes] = []
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return out
    for path in CHAR_REF_CANDIDATES:
        if not path.is_file():
            continue
        try:
            with Image.open(path) as im:
                rgb = ImageOps.exif_transpose(im).convert("RGB")
                buf = io.BytesIO()
                rgb.save(buf, format="PNG")
                out.append(buf.getvalue())
        except Exception:
            continue
    return out


def make_short_title(post: dict, cfg: dict | None = None) -> str:
    """Create a crisp Japanese headline (max ~14 chars) suitable for a corner overlay."""
    title = str(post.get("title", "")).strip()
    place_name = str((post.get("place") or {}).get("name") or "").strip()
    area_name = ""
    if cfg and post.get("area") in cfg.get("areas", {}):
        area_name = str(cfg["areas"][post["area"]].get("name") or "").strip()

    quoted = [re.sub(r"20\d{2}$", "", q.strip()).strip() for q in re.findall(r"「([^」]+)」", title) if q.strip()]
    quoted = [q for q in quoted if q]
    best = ""
    for q in quoted:
        if 4 <= len(q) <= 14:
            best = q
            break
    # Prefer full place_name when it already expands on the quoted name (e.g. "鳥取砂丘 砂の美術館" over "砂の美術館").
    if best and place_name and best in place_name and len(best) < len(place_name) <= 14:
        best = place_name
    if not best and 3 <= len(place_name) <= 14:
        if quoted and quoted[0] not in place_name and len(place_name) + 1 + len(quoted[0]) <= 14:
            best = f"{place_name}・{quoted[0]}"
        else:
            best = place_name
    if best and len(best) <= 7 and area_name and area_name not in best and len(area_name) + 1 + len(best) <= 14:
        best = f"{area_name}・{best}"
    if best:
        return best

    # Fallback: take first meaningful clause from title and wrap cleanly if needed
    first = re.split(r"[\u3000\s｜|]", title)[0].strip()
    first = re.sub(r"^[「『]|[」』]$", "", first)
    if len(first) <= 14:
        return first
    return first[:13] + "…"


def make_badge(post: dict, cfg: dict) -> str:
    area_cfg = cfg.get("areas", {}).get(post.get("area"), {})
    region = str(area_cfg.get("region") or "関西").strip()
    cat_name = str(cfg.get("categories", {}).get(post.get("category"), "")).strip()
    return f"#{region}  {cat_name}" if cat_name else f"#{region}"


def prompt(post: dict, with_input: bool = True, posts: dict | None = None) -> str:
    scene = SCENES.get(post.get("area"), SCENES["kansai"])
    theme = THEMES.get(post.get("category"), THEMES["ocean"])
    title = str(post.get("title", "")).replace('"', "").replace("\n", " ").replace("\r", " ")
    place_name = str((post.get("place") or {}).get("name") or "").strip()
    preset, outfit = select_layout(post, posts)
    sea = season(post["date"])
    style = (
        "Semi-realistic Japanese anime-inspired scenic illustration in 16:9 widescreen aspect ratio, "
        "blending natural photographic lighting and rich natural textures with detailed Makoto Shinkai-style "
        "Japanese anime background art"
    )
    place_hint = f" Primary featured landmark/location: {place_name}." if place_name else ""
    ref_note = (
        "Use the attached character turnaround reference sheets for the exact young Japanese woman character: "
        if with_input
        else "Feature a young Japanese woman traveler: "
    )
    return (
        f"{style}. {ref_note}"
        "ash-brown light short bob hair with airy see-through bangs, warm hazel eyes, natural gentle smile, "
        "tiny beauty mark below the left corner of her mouth, slim realistic adult build. "
        "CRITICAL ANATOMY RULE: Keep completely natural, realistic Japanese adult woman proportions matching the "
        "reference sheets — especially a NORMAL, COMPACT HUMAN NECK LENGTH where the chin sits naturally close to "
        "the collarbone and shoulders (NEVER elongate or stretch her neck or torso; no giraffe neck). "
        f"Outfit ({sea}, strictly no swimwear): {outfit}. "
        f"Composition & camera: {preset['framing']}. Pose & expression: {preset['pose']}. "
        f'Primary visual subject & scenery (faithfully depict this specific place/subject in {sea}, do NOT draw any text): "{title}".{place_hint} '
        f"Regional atmosphere: {scene}. Category mood: {theme}. "
        f"{preset['space']} "
        "Strictly no other people, no crowds, no bystanders, no text, no letters, no numbers, "
        "no signs, no logos, no brand names, no flags, and no realistic depiction of any real shop front."
    )


def request_body(text: str, input_png: bytes = b"", ref_pngs: list[bytes] | None = None) -> bytes:
    parts: list[dict] = [{"text": text}]
    for raw in (ref_pngs or ()):
        if raw:
            parts.append({"inlineData": {"mimeType": "image/png", "data": base64.b64encode(raw).decode()}})
    if input_png:
        parts.append({"inlineData": {"mimeType": "image/png", "data": base64.b64encode(input_png).decode()}})
    return json.dumps({
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}},
        "service_tier": "flex",
    }, ensure_ascii=False).encode("utf-8")


def read_input(path: str) -> bytes:
    if not path:
        return b""
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        return b""
    raw = p.read_bytes()
    if len(raw) > MAX_INPUT or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return b""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:
            if im.format != "PNG" or not 400 <= im.width <= 2000:
                return b""
    except Exception:
        return b""
    return raw


def extract(answer: bytes) -> bytes:
    data = json.loads(answer)
    for part in (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []):
        inline = part.get("inlineData") or part.get("inline_data")
        if not isinstance(inline, dict):
            continue
        mime = inline.get("mimeType") or inline.get("mime_type") or ""
        if mime not in ("image/png", "image/jpeg", "image/webp"):
            continue
        b64 = inline.get("data") or ""
        if not b64 or len(b64) > MAX_RAW * 4 / 3 + 16:
            raise ValueError("image missing or too large")
        return base64.b64decode(b64, validate=True)
    raise ValueError("answer holds no image")


def _find_font(candidates: tuple[str, ...]) -> str | None:
    for path in candidates:
        if Path(path).is_file():
            return path
    return None


def _make_scrim(position: str):
    from PIL import Image
    alpha_img = Image.new("L", (WIDTH, HEIGHT), 0)
    px = alpha_img.load()
    is_top = position.startswith("top-")
    is_right = position.endswith("-right")
    if is_top:
        max_y = 260
        for y in range(max_y):
            v = ((1.0 - y / max_y) ** 1.6) * 185.0
            for x in range(WIDTH):
                h = (0.35 + 0.65 * (x / WIDTH)) if is_right else (1.0 - 0.65 * (x / WIDTH))
                px[x, y] = int(v * h)
    else:
        start_y = 420
        span = HEIGHT - start_y
        for y in range(start_y, HEIGHT):
            v = (((y - start_y) / span) ** 1.6) * 200.0
            for x in range(WIDTH):
                h = (0.35 + 0.65 * (x / WIDTH)) if is_right else (1.0 - 0.65 * (x / WIDTH))
                px[x, y] = int(v * h)
    scrim = Image.new("RGBA", (WIDTH, HEIGHT), (*NAVY, 0))
    scrim.putalpha(alpha_img)
    return scrim


def overlay_title(img, title: str, badge: str = "", position: str = "top-left"):
    """Composite corner scrim, region/category pill badge, coral accent bar, and crisp Japanese title."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    title_font_path = _find_font(TITLE_FONT_CANDIDATES)
    badge_font_path = _find_font(BADGE_FONT_CANDIDATES) or title_font_path
    if not title_font_path or not badge_font_path or not title.strip():
        return img

    lines = [ln.strip() for ln in title.replace("\\n", "\n").splitlines() if ln.strip()]
    if not lines:
        return img

    is_top = position.startswith("top-")
    is_right = position.endswith("-right")
    base = img.convert("RGBA")
    base = Image.alpha_composite(base, _make_scrim(position))

    measure_draw = ImageDraw.Draw(base)
    badge_font = ImageFont.truetype(badge_font_path, 24, index=0)

    # Cap headline width to 580px (less than half of 1200px) so corner text never reaches across onto the character.
    max_width = 580
    title_font = ImageFont.truetype(title_font_path, 38, index=0)
    title_size = 38
    for size in range(52, 33, -2):
        candidate = ImageFont.truetype(title_font_path, size, index=0)
        widest = max(
            measure_draw.textbbox((0, 0), line, font=candidate, stroke_width=2)[2]
            - measure_draw.textbbox((0, 0), line, font=candidate, stroke_width=2)[0]
            for line in lines
        )
        if widest <= max_width:
            title_font = candidate
            title_size = size
            break

    line_gap = int(round(title_size * 0.24))
    line_metrics = []
    for line in lines:
        bb = measure_draw.textbbox((0, 0), line, font=title_font, stroke_width=2)
        line_metrics.append((line, bb[0], bb[1], bb[2] - bb[0], bb[3] - bb[1]))
    total_title_h = sum(m[4] for m in line_metrics) + line_gap * (len(line_metrics) - 1)

    pad_x, pad_y = 18, 9
    badge_h = 0
    badge_info = None
    if badge.strip():
        parts = badge.strip().split(None, 1)
        if len(parts) == 2 and parts[0].startswith("#"):
            segments = [(parts[0], CORAL), ("  " + parts[1].strip(), CREAM_SOFT)]
        else:
            segments = [(badge.strip(), CREAM_SOFT)]
        total_w = 0.0
        min_y, max_y = 0, 0
        first = True
        for seg_text, _col in segments:
            total_w += measure_draw.textlength(seg_text, font=badge_font)
            bb = measure_draw.textbbox((0, 0), seg_text, font=badge_font)
            if first:
                min_y, max_y = bb[1], bb[3]
                first = False
            else:
                min_y = min(min_y, bb[1])
                max_y = max(max_y, bb[3])
        bw = int(round(total_w))
        bh = (max_y - min_y) + pad_y * 2
        badge_h = bh
        badge_info = (segments, bw, min_y, max_y, bh)

    left_x = 44
    right_x = WIDTH - 44
    if is_top:
        cur_y = 38
        badge_y = cur_y
        if badge_info is not None:
            cur_y += badge_h + 14
        title_top_y = cur_y
    else:
        bottom_margin = 40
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
    return base.convert("RGB")


def to_webp(raw: bytes, title: str = "", badge: str = "", position: str = "top-left") -> bytes:
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG", "JPEG", "WEBP"):
            raise ValueError("not a PNG, JPEG or WebP image")
        w, h = im.size
        if w < 512 or h < 256 or w > 8000 or h > 8000:
            raise ValueError(f"unexpected image size {w}x{h}")
        if not 1.2 <= w / h <= 2.4:
            raise ValueError("image is not a wide landscape")
        img = ImageOps.fit(
            ImageOps.exif_transpose(im).convert("RGB"),
            (WIDTH, HEIGHT),
            method=Image.LANCZOS,
            centering=(0.5, 0.5),
        )
    if title.strip():
        img = overlay_title(img, title=title, badge=badge, position=position)
    for q in (82, 76, 70, 60, 50):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=q, method=6)  # a fresh image: no metadata is carried over
        out = buf.getvalue()
        if out and len(out) <= MAX_BYTES:
            return out
    raise ValueError("image too large even at low quality")


def valid_file(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    raw = path.read_bytes()
    if not 1000 <= len(raw) <= MAX_BYTES or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        return False
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:
            return im.format == "WEBP" and 400 <= im.width <= 2000 and im.height >= 200
    except Exception:
        return False


def load_ledger(images: Path) -> dict:
    f = images / "ledger.json"
    if not f.is_file():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("ledger is not an object")
    return data


def save_ledger(images: Path, ledger: dict) -> None:
    images.mkdir(parents=True, exist_ok=True)
    keep = dict(sorted(ledger.items())[-360:])  # about four months at three a day
    tmp = images / "ledger.json.tmp"
    tmp.write_text(json.dumps(keep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(images / "ledger.json")


def day_slots(ledger: dict, today: str) -> list[str]:
    return [k for k in ledger if k == today or k.startswith(today + "#")]


def daily_limit(today: str) -> int:
    cfg = localblog.load_config()
    return localblog.posts_per_day(cfg, localblog.parse_date(today))


def reserve(posts: dict, images: Path, today: str, limit: int | None = None) -> tuple[str, str]:
    ledger = load_ledger(images)
    limit = daily_limit(today) if limit is None else limit
    slots = day_slots(ledger, today)
    if len(slots) >= limit:
        return "", f"today's {limit} image(s) are already used"
    taken = {ledger[k].get("post") for k in slots if isinstance(ledger[k], dict)}
    for pid, post in sorted(posts.items()):
        if post.get("date") != today or pid in taken or (images / f"{pid}.webp").exists():
            continue
        key = today if not slots else f"{today}#{len(slots) + 1}"
        ledger[key] = {"post": pid, "status": "reserved", "calls": 0, "model": MODEL, "tier": "flex"}
        save_ledger(images, ledger)
        return pid, ""
    return "", "no post dated today without an image"


def _render_and_save(
    posts: dict,
    pid: str,
    images: Path,
    call,
    sleep,
    input_png: bytes = b"",
    use_char_refs: bool = True,
    short_title_override: str = "",
) -> tuple[str, int, str]:
    cfg = localblog.load_config()
    post = posts[pid]
    ref_pngs = load_character_refs() if use_char_refs else []
    effective_input = b"" if ref_pngs else input_png
    has_visual_ref = bool(ref_pngs) or bool(effective_input)
    preset, _outfit = select_layout(post, posts)
    text = prompt(post, has_visual_ref, posts=posts)
    body = request_body(text, input_png=effective_input, ref_pngs=ref_pngs)
    headline = short_title_override.strip() or make_short_title(post, cfg)
    badge = make_badge(post, cfg)

    result = "failed: no answer"
    calls_made = 0
    for n in range(1, MAX_CALLS + 1):
        calls_made = n
        status, answer = call(body)
        if status == 200:
            try:
                webp = to_webp(extract(answer), title=headline, badge=badge, position=preset["position"])
                out = images / f"{pid}.webp"
                tmp = images / f"{pid}.webp.tmp"
                images.mkdir(parents=True, exist_ok=True)
                tmp.write_bytes(webp)
                tmp.replace(out)
                if not valid_file(out):
                    out.unlink()
                    raise ValueError("saved image failed validation")
                result = "ok"
            except Exception as exc:  # noqa: BLE001
                result = "failed: " + str(exc)
            break  # a 200 answer may be billed: never ask again
        result = f"failed: HTTP {status}"
        if status not in (429, 503) or n == MAX_CALLS:
            break
        sleep(60)
    input_mode = "char_refs" if ref_pngs else ("svg" if input_png else "none")
    return result, calls_made, input_mode


def generate(posts: dict, pid: str, images: Path, today: str, call, sleep, input_png: bytes = b"") -> str:
    ledger = load_ledger(images)
    keys = [k for k in day_slots(ledger, today) if isinstance(ledger[k], dict) and ledger[k].get("post") == pid]
    key = keys[0] if keys else today
    entry = ledger.get(key)
    if not isinstance(entry, dict) or entry.get("post") != pid or entry.get("status") != "reserved" or int(entry.get("calls", 0)) != 0:
        return f"failed: no fresh reservation for {pid} today"
    if pid not in posts:
        return "failed: post not found"
    # Mark first call before sending the paid request so an abrupt crash cannot double-pay.
    entry["calls"] = 1
    ledger[key] = entry
    save_ledger(images, ledger)
    result, calls_made, input_mode = _render_and_save(
        posts, pid, images, call, sleep, input_png=input_png, use_char_refs=True
    )
    entry["calls"] = calls_made
    entry["status"] = "ok" if result == "ok" else "failed"
    entry["note"] = result[:160]
    entry["input"] = input_mode
    ledger[key] = entry
    save_ledger(images, ledger)
    return result


def regenerate(
    posts: dict,
    pid: str,
    images: Path,
    call,
    sleep,
    short_title_override: str = "",
) -> str:
    """Explicit manual regeneration of a specific post's hero WebP (owner-approved backfill)."""
    if pid not in posts:
        return "failed: post not found"
    result, calls_made, input_mode = _render_and_save(
        posts,
        pid,
        images,
        call,
        sleep,
        input_png=b"",
        use_char_refs=True,
        short_title_override=short_title_override,
    )
    ledger = load_ledger(images)
    key = f"regen:{pid}"
    ledger[key] = {
        "post": pid,
        "status": "ok" if result == "ok" else "failed",
        "calls": calls_made,
        "model": MODEL,
        "tier": "flex",
        "input": input_mode,
        "note": result[:160],
    }
    save_ledger(images, ledger)
    return result


def http_call(key: str):
    def call(body: bytes):
        # The key goes in a header, never in the URL, so it cannot show up in logs.
        req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
            "Content-Type": "application/json", "x-goog-api-key": key, "X-Server-Timeout": "600"})
        try:
            with urllib.request.urlopen(req, timeout=660) as r:  # Flex requests can wait in a queue
                return r.status, r.read(MAX_RAW * 2)
        except urllib.error.HTTPError as exc:
            return exc.code, b""
        except OSError:
            return 0, b""
    return call


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["reserve", "svg", "generate", "regenerate"])
    ap.add_argument("--dir", action="append", default=[])
    ap.add_argument("--images")
    ap.add_argument("--post", default="")
    ap.add_argument("--input", default="")
    ap.add_argument("--short-title", default="")
    ap.add_argument("--today")
    args = ap.parse_args(argv)
    cfg = localblog.load_config()
    posts, _ = localblog.load_posts(args.dir)
    posts = localblog.valid_posts(posts, cfg, log=lambda m: print(m, file=sys.stderr))
    today = args.today or localblog.now_jst().date().isoformat()
    if args.command == "svg":
        if args.post not in posts:
            print("post not found", file=sys.stderr)
            return 1
        sys.stdout.write(localblog.art_svg(posts[args.post], cfg))
        return 0
    images = Path(args.images or "")
    if not args.images:
        print("--images is required", file=sys.stderr)
        return 2
    if args.command == "reserve":
        pid, reason = reserve(posts, images, today)
        if not pid:
            print("No image today: " + reason, file=sys.stderr)
        print(pid)
        return 0
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        print("GEMINI_API_KEY is not set; keeping the SVG.", file=sys.stderr)
        print("failed: no key")
        return 0
    if args.command == "regenerate":
        print(regenerate(posts, args.post, images, http_call(key), time.sleep, short_title_override=args.short_title))
        return 0
    input_png = read_input(args.input)
    print(generate(posts, args.post, images, today, http_call(key), time.sleep, input_png))
    return 0  # a failed image never fails the blog: the SVG stays


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
