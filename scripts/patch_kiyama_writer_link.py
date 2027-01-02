#!/usr/bin/env python3
"""Update the profile link and avatar URL in a verified Kiyama writer card.

All other bytes must remain unchanged; unknown cards or duplicate cards fail closed.
"""
from __future__ import annotations
import argparse
from pathlib import Path
try:
    from scripts.publish_morning_wave import _kiyama_writer_card, KIYAMA_PROFILE_LINK_HTML, KIYAMA_AVATAR_VERSION
except ModuleNotFoundError:
    from publish_morning_wave import _kiyama_writer_card, KIYAMA_PROFILE_LINK_HTML, KIYAMA_AVATAR_VERSION

def patch(data: bytes) -> bytes:
    # Compare the full card, not a global string replacement.
    new = _kiyama_writer_card().encode("utf-8")
    link = KIYAMA_PROFILE_LINK_HTML.encode("utf-8")
    version = KIYAMA_AVATAR_VERSION.encode("ascii")
    old = new.replace(link, b"", 1).replace(b"writer-kiyama-avatar.webp" + version, b"writer-kiyama-avatar.webp", 1)
    marker = b'<section class="ks-writer-card"'
    if data.count(marker) != 1 or new.count(link) != 1 or new.count(b"writer-kiyama-avatar.webp" + version) != 1:
        raise ValueError("Expected one canonical Kiyama writer card")
    if data.count(new) == 1 and data.count(link) == 1:
        return data
    if data.count(old) != 1 or link in data:
        raise ValueError("Writer card drift or existing noncanonical profile link")
    patched = data.replace(old, new, 1)
    if patched.replace(new, old, 1) != data:
        raise ValueError("Unexpected additional byte change")
    return patched

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    a = p.parse_args()
    a.destination.write_bytes(patch(a.source.read_bytes()))

if __name__ == "__main__":
    main()
