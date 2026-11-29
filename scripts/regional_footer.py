"""Add regional links without replacing any existing footer or page content."""
import re
from pathlib import Path
FOOTER=re.compile(rb'<footer\b[^>]*>[\s\S]*?</footer>',re.I)
MARKER=b'data-ks-regional-sites="1"'
FRAGMENT=Path(__file__).with_name('ks-regional-footer.html').read_bytes().rstrip(b'\r\n')
URLS=(b'https://kanto.rss7.net/',b'https://kyushu.rss7.net/')
COPYRIGHT=re.compile(rb'(?m)^[ \t]*<div\b[^>]*class="attr"[^>]*>[^<\r\n]*(?:\xc2\xa9|&copy;)[^\r\n]*?</div>',re.I)
def patch(data):
    matches=list(FOOTER.finditer(data))
    if len(matches)!=1: raise ValueError('expected one literal footer')
    m=matches[0]; f=m.group()
    found=[f.count(url) for url in URLS]
    if found==[1,1]: return data
    if any(found) or MARKER in f: raise ValueError('partial or duplicate regional links')
    anchors=list(COPYRIGHT.finditer(f))
    pos=m.start()+anchors[0].start() if len(anchors)==1 else m.end()-len(b'</footer>')
    nl=b'\r\n' if b'\r\n' in f else b'\n'
    addition=FRAGMENT.replace(b'\n',nl)+nl
    result=data[:pos]+addition+data[pos:]
    assert result[:pos]+result[pos+len(addition):]==data
    assert all(FOOTER.search(result).group().count(url)==1 for url in URLS)
    return result
