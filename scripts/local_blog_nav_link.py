#!/usr/bin/env python3
"""Add 「地域ブログ」 (/local-blog/) to the site-wide mobile menu and footer.

The link goes right after the existing 「ブログ」 link, in the same markup the
local blog pages already use, so every page shows the same unified header and
footer. Pages that already carry the link, or whose menu/footer do not have
exactly one 「ブログ」 link, are left byte-for-byte unchanged, so the script can
be run any number of times.

  python3 scripts/local_blog_nav_link.py repo            # patch pages in this repository
  python3 scripts/local_blog_nav_link.py tree SRC DST    # patch a mirrored production tree
  python3 scripts/local_blog_nav_link.py test            # self test
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

# Same markup as ks-local-blog/localblog.py MENU_LINK / FOOTER_LINK.
MENU_MARKER = "data-ks-local-blog-link"
FOOTER_MARKER = "data-ks-local-blog-legal"
MENU_LINK = ('<a href="/local-blog/" data-ks-local-blog-link><span class="mm-left"><i class="fa-solid fa-map-location-dot"></i>'
             '地域ブログ</span></a>')
FOOTER_LINK = ('<a href="https://kansai.rss7.net/local-blog/" data-ks-local-blog-legal><i class="fa-solid fa-map-location-dot" '
               'aria-hidden="true"></i> 地域ブログ</a>')

MENU_RX = re.compile(
    r'(?P<indent>[ \t]*)<a href="(?:https://kansai\.rss7\.net)?/?blog/index\.php"><span class="mm-left">'
    r'<i class="fa-solid fa-newspaper"></i>ブログ</span></a>')
FOOTER_RX = re.compile(
    r'(?P<indent>[ \t]*)<a href="(?:https://kansai\.rss7\.net)?/?blog/index\.php"><i class="fa-solid fa-newspaper" '
    r'aria-hidden="true"></i> ブログ</a>')


def _insert_after(text: str, rx: re.Pattern, link: str) -> str | None:
    found = list(rx.finditer(text))
    if len(found) != 1:
        return None
    m = found[0]
    return text[: m.end()] + "\n" + m.group("indent") + link + text[m.end():]


def _inside_open_php(text: str, at: int) -> bool:
    prev_open = max(text.rfind("<?php", 0, at), text.rfind("<?", 0, at))
    return prev_open > text.rfind("?>", 0, at)


def patch_page(text: str, is_php: bool = False) -> str | None:
    """Return the patched page, or None to leave the file alone."""
    out = text
    for rx, link, marker in ((MENU_RX, MENU_LINK, MENU_MARKER), (FOOTER_RX, FOOTER_LINK, FOOTER_MARKER)):
        if marker in out:
            continue
        m = list(rx.finditer(out))
        if len(m) == 1 and is_php and _inside_open_php(out, m[0].start()):
            continue
        new = _insert_after(out, rx, link)
        if new is not None:
            out = new
    return None if out == text else out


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
    # production workflow still adds the link to the live files. The local
    # blog adds its own links to the shell it reads from rider/common.php.
    skip = ("prototype/", "blog-posts", "line-preview/", "shimane", "rider/", "tests/")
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
        '<header class="top-bar"></header>\n<nav class="mobile-menu">\n'
        '  <a href="blog/index.php"><span class="mm-left"><i class="fa-solid fa-newspaper"></i>ブログ</span></a>\n'
        '  <a href="https://suzuri.jp/kansaisurfer">ショップ</a>\n</nav>\n<main>x</main>\n<footer>\n'
        '    <a href="https://kansai.rss7.net/blog/index.php"><i class="fa-solid fa-newspaper" aria-hidden="true"></i> ブログ</a>\n'
        '    <a href="https://suzuri.jp/kansaisurfer">ショップ</a>\n</footer>\n'
    )
    once = patch_page(page)
    assert once is not None
    assert once.count(MENU_LINK) == 1 and once.count(FOOTER_LINK) == 1
    assert once.index("ブログ</span></a>") < once.index(MENU_LINK) < once.index("<main>")
    assert once.index("</footer>") > once.index(FOOTER_LINK) > once.index("<footer>")
    assert "\n  " + MENU_LINK in once and "\n    " + FOOTER_LINK in once, "indent must follow the 「ブログ」 line"
    assert patch_page(once) is None, "second run must change nothing"
    # Absolute menu link variant.
    abs_menu = page.replace('href="blog/index.php"><span', 'href="/blog/index.php"><span')
    assert patch_page(abs_menu).count(MENU_LINK) == 1
    # Only the footer present: footer gets it, nothing else changes.
    foot_only = "<footer>\n" + page.split("<footer>\n", 1)[1]
    r = patch_page(foot_only)
    assert r is not None and MENU_LINK not in r and r.count(FOOTER_LINK) == 1
    # Two blog links or none: untouched.
    twice = page.replace("<main>x</main>", '<main><a href="blog/index.php"><span class="mm-left"><i class="fa-solid fa-newspaper"></i>ブログ</span></a></main>')
    r = patch_page(twice)
    assert r is not None and MENU_LINK not in r and FOOTER_LINK in r
    assert patch_page("<p>no links</p>") is None
    # Inside open PHP code: untouched.
    php = "<?php $s='" + page.split("<footer>", 1)[1].split("</footer>")[0] + "'; ?>"
    assert patch_page(php, is_php=True) is None
    # Already-linked local blog markup (as built by localblog.py) is untouched.
    built = once
    assert patch_page(built) is None
    # Every committed page that has the 「ブログ」 links also has 「地域ブログ」 right after.
    for f in repo_files():
        text = f.read_text(encoding="utf-8")
        for rx, link in ((MENU_RX, MENU_LINK), (FOOTER_RX, FOOTER_LINK)):
            m = list(rx.finditer(text))
            if len(m) != 1 or (f.suffix == ".php" and _inside_open_php(text, m[0].start())):
                continue
            assert text.count(link) == 1, f"{f}: 地域ブログ link missing"
            assert text.index(link) > m[0].end(), f"{f}: 地域ブログ link not after ブログ"
    print("PASS: 地域ブログ menu/footer link placement, idempotence and repo pages")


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
        print(f"LOCAL_BLOG_LINK_FILES_CHANGED={len(rows)}")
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
