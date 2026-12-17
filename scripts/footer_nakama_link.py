#!/usr/bin/env python3
"""Add the small 「大阪サーフィン仲間募集」 link to the site-wide footer.

The link block goes just above the © line of each page footer. Pages that
already carry it are left byte-for-byte unchanged, so the script can be run
any number of times.

  python3 scripts/footer_nakama_link.py repo            # patch footers in this repository
  python3 scripts/footer_nakama_link.py tree SRC DST    # patch a mirrored production tree
  python3 scripts/footer_nakama_link.py test            # self test
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

URL = "https://preview.surf-nakama-osaka.pages.dev/mypage/"
LABEL = "大阪サーフィン仲間募集"
MARKER = 'data-ks-nakama-link="1"'
BLOCK = (
    f'<div class="attr" {MARKER} style="margin:8px 0 4px;font-size:0.68rem;letter-spacing:0.02em;line-height:1.5;">\n'
    f'    <a href="{URL}" target="_blank" rel="noopener" style="color:inherit;font-size:inherit;padding:4px 6px;">{LABEL}</a>\n'
    f'  </div>\n  '
)

FOOTER_RX = re.compile(r"<footer\b[^>]*>.*?</footer>", re.I | re.S)
COPYRIGHT_RX = re.compile(r'<div class="attr">\s*©')


def patch_footer(footer: str) -> str:
    """Return the footer with the link block placed above the © line."""
    if MARKER in footer:
        return footer
    m = COPYRIGHT_RX.search(footer)
    if m:
        at = m.start()
        return footer[:at] + BLOCK + footer[at:]
    at = footer.lower().rfind("</footer>")
    return footer[:at] + "  " + BLOCK.rstrip() + "\n" + footer[at:]


def patch_page(text: str, is_php: bool = False) -> str | None:
    """Patch the single literal page footer. None means: leave the file alone."""
    found = list(FOOTER_RX.finditer(text))
    if len(found) != 1:
        return None
    m = found[0]
    if is_php:
        # A footer written while PHP code is open (for example in a string)
        # is not a rendered page footer.
        prev_open = max(text.rfind("<?php", 0, m.start()), text.rfind("<?", 0, m.start()))
        if prev_open > text.rfind("?>", 0, m.start()):
            return None
    new_footer = patch_footer(m.group(0))
    if new_footer == m.group(0):
        return None
    after = text[: m.start()] + new_footer + text[m.end():]
    assert after[: m.start()] == text[: m.start()]
    assert after[m.start() + len(new_footer):] == text[m.end():]
    return after


def patch_tree(src: pathlib.Path, dst: pathlib.Path) -> list[str]:
    changed = []
    for f in sorted(src.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in {".html", ".php"}:
            continue
        try:
            before = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        after = patch_page(before, f.suffix.lower() == ".php")
        if after is None:
            continue
        rel = f.relative_to(src)
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(after, encoding="utf-8")
        changed.append(str(rel))
    return changed


def repo_files() -> list[pathlib.Path]:
    root = pathlib.Path(__file__).resolve().parent.parent
    names = subprocess.run(
        ["git", "ls-files", "*.html", "*.php"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.split()
    # Shimane pages and rider/common.php are guarded by their own CI (scope
    # check / pinned blob), so their committed copies stay as they are; the
    # production workflow still adds the link to the live files.
    skip = ("prototype/", "blog-posts", "line-preview/", "shimane", "rider/")
    return [root / n for n in names if not n.startswith(skip)]


def patch_repo() -> list[str]:
    changed = []
    for f in repo_files():
        before = f.read_text(encoding="utf-8")
        after = patch_page(before, f.suffix == ".php")
        if after is not None:
            f.write_text(after, encoding="utf-8")
            changed.append(str(f))
    return changed


def self_test() -> None:
    page = (
        "<html><body><main>x</main>\n<footer>\n  <div class=\"footer-links\">a</div>\n"
        "  <div class=\"attr\">© 2026 関西サーファー.ks · MADE IN OSAKA</div>\n</footer></body></html>\n"
    )
    once = patch_page(page)
    assert once is not None and once.count(MARKER) == 1
    assert once.index(URL) < once.index("©"), "link must sit above the © line"
    assert once.index(URL) > once.index("<footer>")
    assert "font-size:0.68rem" in once
    assert patch_page(once) is None, "second run must change nothing"
    # No © line: placed at the end of the footer.
    bare = patch_page("<footer><p>x</p></footer>")
    assert bare is not None and bare.index(URL) < bare.index("</footer>")
    # Two footers or none: untouched.
    assert patch_page("<footer></footer><footer></footer>") is None
    assert patch_page("<p>no footer</p>") is None
    # Footer inside open PHP code: untouched.
    assert patch_page("<?php $s='<footer></footer>'; ?>", is_php=True) is None
    assert patch_page("<?php echo 1; ?>\n<footer></footer>", is_php=True) is not None
    # Every committed page footer carries exactly one link above ©.
    for f in repo_files():
        text = f.read_text(encoding="utf-8")
        found = list(FOOTER_RX.finditer(text))
        if len(found) != 1 or (f.suffix == ".php" and patch_page(text.replace(MARKER, "x"), True) is None):
            continue
        footer = found[0].group(0)
        assert footer.count(MARKER) == 1, f"{f}: footer link missing"
        c = COPYRIGHT_RX.search(footer)
        if c:
            assert footer.index(URL) < c.start(), f"{f}: link not above ©"
    print("PASS: footer nakama link placement, idempotence and repo pages")


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "repo":
        for name in patch_repo():
            print("PATCH " + name)
    elif cmd == "tree" and len(argv) == 4:
        src, dst = pathlib.Path(argv[2]), pathlib.Path(argv[3])
        dst.mkdir(parents=True, exist_ok=True)
        rows = patch_tree(src, dst)
        (dst / "_changed.txt").write_text("".join(r + "\n" for r in rows), encoding="utf-8")
        print(f"FOOTER_FILES_CHANGED={len(rows)}")
        for r in rows:
            print("PATCH " + r)
    elif cmd == "test":
        self_test()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
