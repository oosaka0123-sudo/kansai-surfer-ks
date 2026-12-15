from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[1]
MENU=(ROOT/'hokuriku/menu-fragment.html').read_bytes()
FOOT=(ROOT/'hokuriku/footer-fragment.html').read_bytes()
def patch(data):
    assert data.count(b'id="mobileMenu"')==1,'menu missing or duplicate'
    if b'data-ks-hokuriku-menu=' in data or b'data-ks-hokuriku-footer=' in data:
        assert MENU in data and FOOT in data,'partial or different existing nav'
        return data
    anchor=re.search(rb'<div\b[^>]*class=["\x27]mm-section["\x27][^>]*>\s*'+ 'その他'.encode()+rb'\s*</div>',data)
    assert anchor and anchor.start()>data.index(b'id="mobileMenu"'),'other menu anchor missing'
    assert data.count(b'</footer>')==1,'footer missing or duplicate'
    a=data[:anchor.start()]+MENU+data[anchor.start():]
    a=a.replace(b'</footer>',FOOT+b'</footer>',1)
    assert a.replace(MENU,b'',1).replace(FOOT,b'',1)==data
    return a
if __name__=='__main__':
    p=ROOT/'index.html'
    b=p.read_bytes();a=patch(b);assert patch(a)==a
    p.write_bytes(a);print('INDEX_NAV_ONLY_OK')
