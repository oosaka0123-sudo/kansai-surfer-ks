"""Deterministic abstract SVG eyecatch for the KS daily research article.

Claude Haiku only chooses the *art direction* (colours, wave energy, swell
period, wind, sky).  This module turns those validated numbers into a
lightweight, script-free SVG, so the picture is always well-formed and safe,
while still changing every day with the waves and the weather.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from dataclasses import dataclass
from xml.sax.saxutils import escape

WIDTH, HEIGHT = 1200, 630
HEX = re.compile(r"#[0-9a-fA-F]{6}\Z")
WINDS = ("offshore", "onshore", "cross", "calm")
SKIES = ("clear", "cloudy", "rain", "storm")
DEFAULT_PALETTE = ["#0b2a4a", "#1f6f8b", "#cfe8ef", "#f2b950"]


@dataclass(frozen=True)
class Art:
    palette: tuple
    wave_energy: int
    swell_period_sec: int
    wind: str
    sky: str
    alt_text: str


def normalise(raw: dict) -> Art:
    """Validate and clamp model-chosen art direction. Never raises on bad
    colours: invalid values fall back to the KS default palette."""
    palette = [c for c in (raw.get("palette") or []) if isinstance(c, str) and HEX.match(c)]
    if len(palette) < 4:
        palette = (palette + DEFAULT_PALETTE)[:4] if palette else list(DEFAULT_PALETTE)
    palette = tuple(c.lower() for c in palette[:4])

    def clamp(value, lo, hi, default):
        try:
            return max(lo, min(hi, int(value)))
        except (TypeError, ValueError):
            return default

    wind = raw.get("wind") if raw.get("wind") in WINDS else "calm"
    sky = raw.get("sky") if raw.get("sky") in SKIES else "clear"
    alt = str(raw.get("alt_text") or "その日の波と空を表した抽象画")[:80]
    return Art(palette, clamp(raw.get("wave_energy"), 1, 5, 2),
               clamp(raw.get("swell_period_sec"), 4, 20, 9), wind, sky, alt)


def _rgb(hex_colour):
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def _wave_path(rng, base_y, amplitude, wavelength, lean, chop):
    """Closed path for one wave band built from smooth cubic segments."""
    phase = rng.uniform(0, wavelength)
    x = -phase
    points = []
    up = True
    while x < WIDTH + wavelength:
        jitter = rng.uniform(0.75, 1.15)
        y = base_y + (-amplitude if up else amplitude) * jitter
        if chop:
            y += rng.uniform(-chop, chop)
        points.append((x, y))
        x += wavelength / 2
        up = not up
    d = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        span = x1 - x0
        c1x = x0 + span * (0.42 + lean)
        c2x = x1 - span * (0.42 - lean)
        d.append(f"C{c1x:.1f},{y0:.1f} {c2x:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
    d.append(f"L{WIDTH + wavelength:.1f},{HEIGHT} L{points[0][0]:.1f},{HEIGHT} Z")
    return " ".join(d)


def render(art: Art, seed_text: str) -> str:
    seed = int(hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:12], 16)
    rng = random.Random(seed)
    deep, mid, light, accent = art.palette

    sky_top = light
    if art.sky == "storm":
        sky_top = _mix(light, deep, 0.55)
    elif art.sky in ("cloudy", "rain"):
        sky_top = _mix(light, mid, 0.25)

    lean = {"offshore": -0.12, "onshore": 0.14, "cross": 0.05, "calm": 0.0}[art.wind]
    chop = {"onshore": 6.0, "cross": 3.0}.get(art.wind, 0.0) * (art.wave_energy / 3)
    amp_scale = 0.55 if art.wind == "calm" else 1.0
    wavelength = 140 + art.swell_period_sec * 26
    layers = 3 + art.wave_energy

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{escape(art.alt_text, {chr(34): "&quot;"})}" '
        'preserveAspectRatio="xMidYMid slice">',
        f"<title>{escape(art.alt_text)}</title>",
        "<defs>",
        f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky_top}"/>'
        f'<stop offset="0.62" stop-color="{_mix(sky_top, mid, 0.5)}"/><stop offset="1" stop-color="{deep}"/></linearGradient>',
        f'<radialGradient id="glow"><stop offset="0" stop-color="{accent}" stop-opacity="0.95"/>'
        f'<stop offset="0.45" stop-color="{accent}" stop-opacity="0.35"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>',
    ]
    if art.sky in ("rain", "storm"):
        angle = {"offshore": -18, "onshore": 18, "cross": 10, "calm": 0}[art.wind]
        gap = 14 if art.sky == "storm" else 22
        out.append(
            f'<pattern id="rain" width="{gap}" height="{gap * 3}" patternUnits="userSpaceOnUse" '
            f'patternTransform="rotate({angle})"><line x1="0" y1="0" x2="0" y2="{gap * 1.4}" '
            f'stroke="{light}" stroke-width="1.2" stroke-opacity="0.35"/></pattern>')
    out.append("</defs>")
    out.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#sky)"/>')

    # Editorial dot grid, upper left.
    dots = []
    for row in range(5):
        for col in range(9):
            dots.append(f'<circle cx="{70 + col * 22}" cy="{64 + row * 22}" r="1.8"/>')
    out.append(f'<g fill="{light}" fill-opacity="0.45">{"".join(dots)}</g>')

    # Sun / moon orb.
    orb_x = rng.randint(760, 1000)
    orb_y = rng.randint(130, 200)
    orb_opacity = {"clear": 1.0, "cloudy": 0.45, "rain": 0.18, "storm": 0.0}[art.sky]
    if orb_opacity:
        out.append(f'<circle cx="{orb_x}" cy="{orb_y}" r="230" fill="url(#glow)" opacity="{orb_opacity}"/>')
        out.append(f'<circle cx="{orb_x}" cy="{orb_y}" r="{rng.randint(64, 84)}" fill="{accent}" opacity="{orb_opacity * 0.9:.2f}"/>')

    # Thin geometric ring, offset from the orb, as a design accent.
    out.append(f'<circle cx="{orb_x - rng.randint(30, 60)}" cy="{orb_y + rng.randint(10, 40)}" r="{rng.randint(120, 150)}" '
               f'fill="none" stroke="{accent}" stroke-opacity="0.35" stroke-width="1.4"/>')

    # Soft cloud bands.
    if art.sky in ("cloudy", "rain", "storm"):
        cloud = _mix(light, deep, 0.35 if art.sky == "storm" else 0.1)
        for _ in range(3 if art.sky == "cloudy" else 4):
            out.append(
                f'<ellipse cx="{rng.randint(150, 1050)}" cy="{rng.randint(90, 230)}" rx="{rng.randint(220, 380)}" '
                f'ry="{rng.randint(22, 40)}" fill="{cloud}" opacity="{rng.uniform(0.18, 0.32):.2f}"/>')

    # Topographic contour lines across the sky.
    contour = []
    for i in range(7):
        y = 70 + i * 34 + rng.uniform(-6, 6)
        a = rng.uniform(6, 14)
        segs = [f"M0,{y:.1f}"]
        for k in range(1, 7):
            x = k * 200
            segs.append(f"Q{x - 100},{y + (a if k % 2 else -a):.1f} {x},{y:.1f}")
        contour.append(f'<path d="{" ".join(segs)}"/>')
    out.append(f'<g fill="none" stroke="{light}" stroke-opacity="0.22" stroke-width="1">{"".join(contour)}</g>')

    if art.sky in ("rain", "storm"):
        out.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#rain)"/>')

    # Wave bands, back to front.
    top, bottom = 300, 560
    for i in range(layers):
        t = i / max(1, layers - 1)
        base = top + (bottom - top) * t
        amplitude = (8 + art.wave_energy * 9) * (0.55 + 0.45 * t) * amp_scale
        fill = _mix(_mix(mid, light, 0.25), deep, t)
        opacity = 0.5 + 0.45 * t
        path = _wave_path(rng, base, amplitude, wavelength * (0.8 + 0.4 * t), lean, chop)
        out.append(f'<path d="{path}" fill="{fill}" fill-opacity="{opacity:.2f}"/>')
        # Fine highlight along every crest gives the bands a printed, layered look.
        out.append(f'<path d="{path}" fill="none" stroke="{light}" stroke-opacity="{0.10 + 0.12 * (1 - t):.2f}" '
                   f'stroke-width="1.2"/>')
        if art.wave_energy >= 3 and i >= layers - 2:
            out.append(f'<path d="{path}" fill="none" stroke="{light}" stroke-opacity="0.45" '
                       f'stroke-width="1.6" stroke-dasharray="2 10" stroke-linecap="round"/>')

    # Thin accent horizon line.
    out.append(f'<line x1="70" y1="{top - 28}" x2="{70 + 40 * art.wave_energy + 120}" y2="{top - 28}" '
               f'stroke="{accent}" stroke-width="3" stroke-linecap="round" opacity="0.85"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"
