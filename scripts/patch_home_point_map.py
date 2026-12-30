"""Exact homepage-only insertion of the nine-spot point map before the spot list."""
from pathlib import Path

ANCHOR = b"<!-- ============ ALL SPOTS ============ -->"
FRAGMENT = Path(__file__).with_name("home_point_map.html").read_bytes()


def patch(original: bytes) -> bytes:
    if original.count(ANCHOR) != 1 or b"ks-point-map" in original:
        raise ValueError("Expected one spot-list anchor and no existing point map")
    at = original.index(ANCHOR)
    if not original[at + len(ANCHOR):].lstrip().startswith(b'<section class="all-spots-section">'):
        raise ValueError("Spot-list anchor is not followed by the spot list")
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    return original[:at] + FRAGMENT.replace(b"\n", newline) + original[at:]
