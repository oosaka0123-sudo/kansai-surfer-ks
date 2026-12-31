"""Exact homepage-only insertion or update of the point map before the spot list."""
import hashlib
from pathlib import Path

ANCHOR = b"<!-- ============ ALL SPOTS ============ -->"
START = b"<!-- ============ POINT MAP ============ -->"
FRAGMENT = Path(__file__).with_name("home_point_map.html").read_bytes()
# The nine-spot map from PR #424: the only published block that may be replaced.
PREVIOUS_SHA256 = "b989b2ed17b2a60e757d6a32320780ce41cb2a92de2e82a153d64e8921acc2d7"


def patch(original: bytes) -> bytes:
    if original.count(ANCHOR) != 1:
        raise ValueError("Expected one spot-list anchor")
    at = original.index(ANCHOR)
    if not original[at + len(ANCHOR):].lstrip().startswith(b'<section class="all-spots-section">'):
        raise ValueError("Spot-list anchor is not followed by the spot list")
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    start = at
    if b"ks-point-map" in original:
        if original.count(START) != 1 or original.index(START) > at:
            raise ValueError("Existing point map is not where it was published")
        start = original.index(START)
        block = original[start:at].replace(b"\r\n", b"\n")
        if hashlib.sha256(block).hexdigest() != PREVIOUS_SHA256:
            raise ValueError("Existing point map is not the reviewed previous version")
        if b"ks-point-map" in original[:start] + original[at:]:
            raise ValueError("Point map code found outside its block")
    return original[:start] + FRAGMENT.replace(b"\n", newline) + original[at:]
