"""Homepage-only replacement of the existing regional footer links."""
import re

OLD = """  <div class="attr" data-ks-regional-sites="1" style="margin:8px 0 4px;font-size:0.68rem;letter-spacing:0.02em;line-height:1.5;">
    <a href="https://kanto.rss7.net/" style="color:inherit;font-size:inherit;padding:4px 6px;">関東サーファーKS</a> ·
    <a href="https://kyushu.rss7.net/" style="color:inherit;font-size:inherit;padding:4px 6px;">九州サーファーKS</a>
  </div>"""
NEW = """  <details id="ks-sister-sites" data-ks-regional-sites="1">
    <summary>全国の波情報・関連サイト</summary>
    <ul>
      <li><a href="https://kanto.rss7.net/" rel="nofollow">関東サーファーKS</a></li>
      <li><a href="https://kyushu.rss7.net/" rel="nofollow">九州サーファーKS</a></li>
      <li><a href="https://okinawa.rss7.net/" rel="nofollow">沖縄サーファーKS</a></li>
      <li><a href="https://tohoku.rss7.net/" rel="nofollow">東北サーファーKS</a></li>
    </ul>
  </details>"""
STYLE = """<style id="ks-sister-sites-style">
footer #ks-sister-sites {margin:4px auto;color:#94a3b8;text-align:center;font-size:.75rem;line-height:1.5;}
footer #ks-sister-sites summary {display:list-item;list-style-position:inside;width:fit-content;max-width:100%;margin:auto;padding:13px 8px;cursor:pointer;}
footer #ks-sister-sites ul {list-style:none;display:flex;flex-wrap:wrap;justify-content:center;gap:0 10px;margin:0;padding:0;}
footer #ks-sister-sites li {margin:0;padding:0;max-width:100%;}
footer #ks-sister-sites a {display:block;padding:12px 6px;color:inherit;font-size:inherit;text-decoration:underline;text-underline-offset:2px;}
footer #ks-sister-sites a:hover,footer #ks-sister-sites a:focus-visible {color:#fff;}
footer #ks-sister-sites summary:focus-visible,footer #ks-sister-sites a:focus-visible {outline:2px solid currentColor;outline-offset:2px;}
</style>
"""

def patch(original: bytes) -> bytes:
    newline = "\r\n" if b"\r\n" in original else "\n"
    old, new, style = (x.replace("\n", newline).encode("utf-8") for x in (OLD, NEW, STYLE))
    footers = list(re.finditer(rb"<footer(?:\s[^>]*)?>", original))
    if (len(footers) != 1 or original.count(b"</footer>") != 1
            or original.count(b"</head>") != 1 or original.count(old) != 1
            or original.count(b'data-ks-regional-sites="1"') != 1
            or b"ks-sister-sites" in original):
        raise ValueError("Expected one original homepage regional footer block; no duplicate or drift")
    at = original.index(old)
    if not original.index(b"</head>") < footers[0].end() <= at < at + len(old) <= original.index(b"</footer>"):
        raise ValueError("Regional links are not inside the homepage footer")
    return original.replace(old, new, 1).replace(b"</head>", style + b"</head>", 1)
