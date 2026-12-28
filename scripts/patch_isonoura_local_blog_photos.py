"""Add existing regional article thumbnail images to Isonoura only."""
from pathlib import Path
import sys

STYLE_END = b"#ks-local-home-grid li a:hover,#ks-local-home-grid li a:focus-visible {color:var(--coral-soft,#ff8369);border-color:currentColor;}\n</style>"
STYLE_WITH_PHOTOS = STYLE_END.replace(b"\n</style>", b"""
#ks-local-home-grid [data-region="wakayama"] li a {padding:0;overflow:hidden;}
#ks-local-home-grid [data-region="wakayama"] .ks-region-thumb {display:block;width:100%;max-width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#0b1b26;}
#ks-local-home-grid [data-region="wakayama"] .ks-region-title {display:block;padding:10px 12px;overflow-wrap:anywhere;}
</style>""")
LINK_LINE = b"              link.href = post.url; link.textContent = post.title;"
LINK_WITH_PHOTOS = br'''              link.href = post.url;
              if (typeof post.image === "string" && post.image.startsWith(post.url) &&
                  /^\/local-blog\/[a-z0-9-]+\/[a-z0-9-]+\.(?:webp|png|jpe?g|svg)$/.test(post.image)) {
                const image = document.createElement("img");
                image.className = "ks-region-thumb";
                image.src = post.image; image.alt = ""; image.width = 1200; image.height = 675;
                image.loading = "lazy"; image.decoding = "async";
                link.appendChild(image);
              }
              const title = document.createElement("span");
              title.className = "ks-region-title"; title.textContent = post.title;
              link.appendChild(title);'''

def patch(original: bytes) -> bytes:
    required = (b'id="ks-local-home-titles" data-region="wakayama"',
                b'id="ks-local-home-grid-style"', b'id="isonouraBlogGrid"')
    if not all(original.count(x) == 1 for x in required):
        raise ValueError("Not the exact Isonoura regional panel")
    if b"ks-region-thumb" in original:
        raise ValueError("Isonoura photo enhancement already present")
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    old_style, new_style = (x.replace(b"\n", newline) for x in (STYLE_END,STYLE_WITH_PHOTOS))
    old_link, new_link = (x.replace(b"\n", newline) for x in (LINK_LINE,LINK_WITH_PHOTOS))
    if original.count(old_style) != 1 or original.count(old_link) != 1:
        raise ValueError("Expected unique style and render line")
    return original.replace(old_style,new_style,1).replace(old_link,new_link,1)

if __name__ == "__main__":
    before, after = map(Path,sys.argv[1:3])
    after.write_bytes(patch(before.read_bytes()))
