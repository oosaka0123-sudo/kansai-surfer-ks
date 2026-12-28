"""Insert the local blog panel, or upgrade the exact existing homepage panel to photos."""
from pathlib import Path
import re
import sys

MARK = b'id="ks-local-home-grid"'
ANCHOR = re.compile(rb'(?m)^[ \t]*<!-- ============ ' + "ブログ一覧（フッター上）".encode() + rb' ============ -->\r?\n(?=[ \t]*<section\b)')
ISONOURA_ANCHOR = re.compile(rb'(?m)^[ \t]*<!-- ' + "磯ノ浦 関連ブログ".encode() + rb' -->\r?\n(?=[ \t]*<section\b)')
ISONOURA_BLOCK = re.compile(rb'<!--ks-local-blog-cards--><section\b[^>]*data-area="isonoura"[^>]*>[^\x00]*?</section><!--/ks-local-blog-cards-->')
STYLE = """<style id="ks-local-home-grid-style">
#ks-local-home-grid {padding-top:32px;padding-bottom:20px;}
#ks-local-home-grid .section-title {margin-bottom:16px;}
#ks-local-home-grid .section-title a {color:inherit;text-decoration:none;}
#ks-local-home-grid ul {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;list-style:none;padding:0;margin:0;}
#ks-local-home-grid li {min-width:0;margin:0;}
#ks-local-home-grid li a {display:block;height:100%;box-sizing:border-box;padding:12px;border:1px solid rgba(180,200,205,.23);border-radius:10px;color:var(--cream-soft,#eee5d3);font-size:.9rem;line-height:1.55;overflow-wrap:anywhere;text-decoration:none;}
#ks-local-home-grid li a:hover,#ks-local-home-grid li a:focus-visible {color:var(--coral-soft,#ff8369);border-color:currentColor;}
</style>
"""
PANEL = """  <section class="section" id="ks-local-home-grid" aria-labelledby="ks-local-home-title">
    <h2 class="section-title" id="ks-local-home-title"><a href="/local-blog/">地域ブログ</a></h2>
    <ul id="ks-local-home-titles"></ul>
    <script>
    (function () {
      "use strict";
      const list = document.getElementById("ks-local-home-titles");
      if (!list || !window.fetch) return;
      function refresh() {
        fetch("/local-blog/posts.json", {cache:"no-store",credentials:"omit"})
          .then(function (r) {if (!r.ok) throw Error("local blog");return r.json();})
          .then(function (data) {
            if (!data || data.schema !== "kansai-local-blog-index-v1" || !Array.isArray(data.posts)) return;
            const seen = new Set(), frag = document.createDocumentFragment();
            const posts = data.posts.slice().sort(function(a,b) {
              const region = list.getAttribute("data-region");
              const score = p => !region ? 0 : p && p.area === "isonoura" ? 0 : p && p.region_slug === region ? 1 : 2;
              return score(a)-score(b) || String(b && b.date || "").localeCompare(String(a && a.date || ""));
            });
            let count = 0;
            for (const post of posts) {
              if (!post || typeof post.url !== "string" ||
                  !/^\\/local-blog\\/[a-z0-9-]+\\/$/.test(post.url) ||
                  typeof post.title !== "string" || !post.title.trim() || seen.has(post.url)) continue;
              seen.add(post.url);
              const item = document.createElement("li"), link = document.createElement("a");
              link.href = post.url; link.textContent = post.title;
              item.appendChild(link);frag.appendChild(item);
              if (++count === 4) break;
            }
            if (count) list.replaceChildren(frag);
          }).catch(function () {});
      }
      refresh();
      window.addEventListener("pageshow",function(e){if(e.persisted) refresh();});
    })();
    </script>
  </section>
"""

# Preserve original constants for recognizing the already-published panel.
# The photo variant is deliberately homepage-only.
HOME_STYLE = STYLE.replace("</style>", '''#ks-local-home-grid li a {padding:0;overflow:hidden;}
#ks-local-home-grid .ks-region-thumb {display:block;width:100%;max-width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#0b1b26;}
#ks-local-home-grid .ks-region-title {display:block;padding:10px 12px;overflow-wrap:anywhere;}
</style>''', 1)
OLD_LINK = "              link.href = post.url; link.textContent = post.title;"
PHOTO_LINK = r'''              link.href = post.url;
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
HOME_PANEL = PANEL.replace(OLD_LINK, PHOTO_LINK, 1)


def upgrade_home(original: bytes, newline: str) -> bytes:
    # Replace exact original style and panel at their original anchors only.
    old_style, new_style, old_panel, new_panel = (
        value.replace("\n", newline).encode("utf-8")
        for value in (STYLE, HOME_STYLE, PANEL, HOME_PANEL))
    anchors = list(ANCHOR.finditer(original))
    if (original.count(MARK) != 1 or original.count(b'id="ks-local-home-grid-style"') != 1
            or original.count(old_style) != 1 or original.count(old_panel) != 1
            or len(anchors) != 1 or original.count(b"</head>") != 1
            or original.index(old_style) + len(old_style) != original.index(b"</head>")
            or original.index(old_panel) + len(old_panel) != anchors[0].start()
            or "最新ブログ記事".encode() not in original[anchors[0].start():anchors[0].start()+600]):
        raise ValueError("Expected exactly the original homepage regional panel and anchors")
    return original.replace(old_style, new_style, 1).replace(old_panel, new_panel, 1)

def patch(original: bytes, target="home") -> bytes:
    if target not in ("home", "isonoura"):
        raise ValueError("Unexpected page target")
    newline = "\r\n" if b"\r\n" in original else "\n"
    if MARK in original or b'id="ks-local-home-grid-style"' in original:
        if target != "home":
            raise ValueError("Existing Isonoura local blog panel: no replacement")
        return upgrade_home(original, newline)
    if target == "isonoura":
        matches = list(ISONOURA_BLOCK.finditer(original))
        if len(matches) != 1:
            raise ValueError("Expected exactly one existing Isonoura local blog panel")
        m = matches[0]
        original = original[:m.start()] + original[m.end():]
    anchors = list((ANCHOR if target == "home" else ISONOURA_ANCHOR).finditer(original))
    if len(anchors) != 1 or original.count(b"</head>") != 1:
        raise ValueError("Expected exactly one blog section anchor and head")
    pos = anchors[0].start()
    if ("最新ブログ記事" if target == "home" else "磯ノ浦 関連ブログ").encode() not in original[pos:pos+600]:
        raise ValueError("Blog section title missing")
    style = (HOME_STYLE if target == "home" else STYLE).replace("\n", newline).encode("utf-8")
    panel = HOME_PANEL if target == "home" else PANEL
    if target == "isonoura":
        panel = panel.replace('id="ks-local-home-titles"', 'id="ks-local-home-titles" data-region="wakayama"')
    panel = panel.replace("\n", newline).encode("utf-8")
    return (original[:pos] + panel + original[pos:]).replace(b"</head>", style + b"</head>", 1)

if __name__ == "__main__":
    before, after = map(Path, sys.argv[1:3])
    after.write_bytes(patch(before.read_bytes(), sys.argv[3] if len(sys.argv)>3 else "home"))
