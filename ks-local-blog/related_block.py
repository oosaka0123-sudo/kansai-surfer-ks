#!/usr/bin/env python3
"""Put the 「関連記事」 block (local blog posts of the page's area tag) right before the footer
of every spot page (/キー.html) and surf guide page (/キー_guide.html).

The block is filled by /local-blog/local-blog.js from /local-blog/posts.json on every view,
so posts published later appear on their own. Running again only refreshes the block
(for example after local-blog.css/js changed); pages that already match are untouched.

  python3 -E ks-local-blog/related_block.py repo            # patch pages in this repository
  python3 -E ks-local-blog/related_block.py tree SRC DST    # patch a mirrored production tree
  python3 -E ks-local-blog/related_block.py test            # self test
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import localblog  # noqa: E402

BLOCK_RX = re.compile(r"<!--ks-local-blog-cards-->.*?<!--/ks-local-blog-cards-->\n?", re.S)
FOOTER_RX = re.compile(r"^<footer\b[^>]*>", re.M)


def spot_areas(cfg: dict) -> dict[str, str]:
    out = {}
    for key, area in cfg["areas"].items():
        for spot in area.get("spots", []):
            out[spot] = key
    return out


def page_area(name: str, areas: dict[str, str]) -> str | None:
    """Area key for a spot or guide page file name, None for any other page."""
    if "/" in name or not name.endswith(".html"):
        return None
    stem = name[: -len(".html")]
    if stem.endswith("_guide"):
        stem = stem[: -len("_guide")]
    return areas.get(stem)


def version() -> str:
    return localblog.asset_version((HERE / "local-blog.css").read_bytes(), (HERE / "local-blog.js").read_bytes())


def patch_page(text: str, block: str) -> str | None:
    """Return the page with exactly one block just before its footer, or None to leave it alone."""
    # Isonoura's owner-selected compact panel is deliberately above its wave-blog
    # section. Do not restore or duplicate the legacy footer panel.
    if 'id="ks-local-home-titles" data-region="wakayama"' in text and 'id="ks-local-home-grid"' in text:
        return None
    body = BLOCK_RX.sub("", text)
    found = list(FOOTER_RX.finditer(body))
    if len(found) != 1:
        return None
    at = found[0].start()
    after = body[:at] + block + "\n" + body[at:]
    return None if after == text else after


def patch_tree(src: pathlib.Path, dst: pathlib.Path) -> list[str]:
    cfg, ver = localblog.load_config(), version()
    areas, changed = spot_areas(cfg), []
    for f in sorted(src.glob("*.html")):
        area = page_area(f.name, areas)
        if not area or not f.is_file():
            continue
        try:
            before = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        after = patch_page(before, localblog.card_block(cfg, area, ver))
        if after is None:
            continue
        (dst / f.name).write_text(after, encoding="utf-8")
        changed.append(f.name)
    return changed


def repo_pages() -> list[pathlib.Path]:
    root = HERE.parent
    names = subprocess.run(["git", "ls-files", "*.html"], cwd=root, check=True, capture_output=True, text=True).stdout.split()
    areas = spot_areas(localblog.load_config())
    # Shimane pages are guarded by their own scope check: production gets the block from the workflow.
    return [root / n for n in names if page_area(n, areas) and not n.startswith("shimane")]


def patch_repo() -> list[str]:
    cfg, ver = localblog.load_config(), version()
    areas, changed = spot_areas(cfg), []
    for f in repo_pages():
        after = patch_page(f.read_text(encoding="utf-8"), localblog.card_block(cfg, page_area(f.name, areas), ver))
        if after is not None:
            f.write_text(after, encoding="utf-8")
            changed.append(f.name)
    return changed


def self_test() -> None:
    cfg, ver = localblog.load_config(), version()
    areas = spot_areas(cfg)
    # Every menu spot has an area, and guide pages map like their spot page.
    for spot in localblog.SPOT_NAMES:
        assert spot in areas, f"{spot}: no area"
    assert page_area("hokuriku-mikuni-itsuki.html", areas) == "mikuni"
    assert page_area("hakuto_guide.html", areas) == "hakuto"
    # Shimane pages get the block in production (tree), not in the repo.
    for spot in ("koura", "kumura", "hane", "senjo", "otsuka"):
        assert page_area(f"shimane-{spot}.html", areas) == "shimane"
    assert page_area("index.html", areas) is None and page_area("blog/x.html", areas) is None
    block = localblog.card_block(cfg, "mikuni", ver)
    assert 'data-area="mikuni"' in block and 'data-region="hokuriku"' in block
    assert "<h2 id=\"klb-block-title\">関連記事</h2>" in block
    assert 'href="/local-blog/?region=hokuriku">#北陸の記事をもっと見る' in block
    assert f"local-blog.js?v={ver}" in block
    page = "<html><body><main>x</main>\n<footer>\n<p>f</p>\n</footer>\n<script>var s='<footer>';</script></body></html>\n"
    once = patch_page(page, block)
    assert once is not None and once.count("<!--ks-local-blog-cards-->") == 1
    assert once.index("</main>") < once.index("<!--ks-local-blog-cards-->") < once.index("\n<footer>")
    assert patch_page(once, block) is None, "second run must change nothing"
    newer = patch_page(once, block.replace(ver, "0000000000"))
    assert newer is not None and newer.count("<!--ks-local-blog-cards-->") == 1 and "0000000000" in newer
    assert patch_page("<p>no footer</p>", block) is None
    assert patch_page("<footer></footer>\n<footer></footer>", block) is None
    # Committed spot and guide pages carry exactly one current block before their footer.
    for f in repo_pages():
        text = f.read_text(encoding="utf-8")
        if len(FOOTER_RX.findall(BLOCK_RX.sub("", text))) != 1:
            continue
        if f.name == "isonoura.html" and 'id="ks-local-home-titles" data-region="wakayama"' in text:
            assert 'id="ks-local-home-grid"' in text and not BLOCK_RX.search(text)
            assert text.index('id="ks-local-home-grid"') < text.index('id="isonouraBlogGrid"')
            assert patch_page(text, block) is None
            continue
        want = localblog.card_block(cfg, page_area(f.name, areas), ver)
        assert text.count(want) == 1, f"{f.name}: 関連記事 block missing or stale"
        assert text.index(want) < FOOTER_RX.search(text).start(), f"{f.name}: block not before the footer"
    # The production check greps for markers that the block really carries.
    wf = (HERE.parent / ".github/workflows/add-local-blog-related.yml").read_text(encoding="utf-8")
    marks = re.findall(r"grep -qF '([^']+)' \"\$W/page.html\"", wf)
    assert marks and all(m in block for m in marks), f"production check markers not in block: {marks}"
    print("PASS: 関連記事 block placement, refresh, idempotence and repo pages")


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
        print(f"RELATED_FILES_CHANGED={len(rows)}")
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
