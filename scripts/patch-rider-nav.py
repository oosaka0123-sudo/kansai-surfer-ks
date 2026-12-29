from pathlib import Path
import re, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'KS\u30e9\u30a4\u30c0\u30fc\u52df\u96c6'
MENU = ('  <a href="/rider/" data-ks-rider-link="menu"><span class="mm-left"><i class="fa-solid fa-users" aria-hidden="true"></i>'+LABEL+'</span></a>\n').encode()
FOOT = ('    <a href="/rider/" data-ks-rider-link="footer"><i class="fa-solid fa-users" aria-hidden="true"></i> '+LABEL+'</a>\n').encode()
PC = ('    <a href="/rider/" data-ks-rider-link="desktop">'+LABEL+'</a>\n').encode()
PC_FALLBACK = ('  <a href="/rider/" data-ks-rider-link="desktop" class="nav-pc" style="color:var(--cream,#fff);text-decoration:none;white-space:nowrap;flex:0 0 auto">'+LABEL+'</a>\n').encode()
SURF = re.compile(rb'<div\b[^>]*class=["\x27]mm-section["\x27][^>]*>\s*'+ '\u30b5\u30fc\u30d5\u30dd\u30a4\u30f3\u30c8'.encode()+rb'\s*</div>')
FOOT_GROUP = re.compile(rb'<div\b[^>]*class=["\x27]footer-links["\x27][^>]*>.*?</div>',re.S)
PC_NAV = re.compile(rb'<nav\b[^>]*class=["\x27]nav-pc["\x27][^>]*>.*?</nav>',re.S)
def insert(b,pos,frag):
    start=b.rfind(b'\n',0,pos)+1
    if not b[start:pos].strip():pos=start
    else:frag=b'\n'+frag
    return b[:pos]+frag+b[pos:],frag
def patch(b, menu=True, foot=True):
    orig=b
    added=[]
    if menu:
        assert len(re.findall(rb'\bid=["\x27]mobileMenu["\x27]',b))==1, 'menu anchor'
        if MENU not in b:
            assert b'data-ks-rider-link="menu"' not in b,'menu marker conflict'
            matches=list(SURF.finditer(b)); assert len(matches)==1,'surf section'
            pos=matches[0].start()
            assert pos>b.find(b'id="mobileMenu"')>=0,'menu order'
            b,frag=insert(b,pos,MENU);added.append(frag)
        nav=list(PC_NAV.finditer(b));assert len(nav)<=1,'desktop nav duplicate'
        if nav and PC not in b:
            assert b'data-ks-rider-link="desktop"' not in b,'desktop marker conflict'
            b,frag=insert(b,nav[0].end()-len(b'</nav>'),PC);added.append(frag)
        elif not nav and PC_FALLBACK not in b:
            assert b'data-ks-rider-link="desktop"' not in b,'desktop marker conflict'
            headers=list(re.finditer(rb'<header\b[^>]*>.*?</header>',b,re.S));assert len(headers)==1,'header anchor'
            buttons=list(re.finditer(rb'<button\b[^>]*\bid=["\x27]hamburger["\x27][^>]*>',headers[0].group()));assert len(buttons)==1,'hamburger anchor'
            b,frag=insert(b,headers[0].start()+buttons[0].start(),PC_FALLBACK);added.append(frag)
    if foot:
        matches=list(re.finditer(rb'<footer\b[^>]*>.*?</footer>',b,re.S));assert len(matches)==1,'footer anchor'
        if FOOT not in b:
            assert b'data-ks-rider-link="footer"' not in b,'footer marker conflict'
            group=FOOT_GROUP.search(matches[0].group());assert group,'footer links'
            pos=matches[0].start()+group.end()-len(b'</div>')
            b,frag=insert(b,pos,FOOT);added.append(frag)
    restored=b
    for frag in reversed(added):restored=restored.replace(frag,b'',1)
    assert restored==orig,'non-navigation change'
    return b

SPOTS='isonoura kounohama ikumi komatsu irago shizunami hamadutu takahama hakuto'.split()
PAGES=['index.html',*[x+'.html' for x in SPOTS],*[x+'_guide.html' for x in SPOTS],
       *[x+'.html' for x in 'ukibuchi irino futami hirano oki'.split()],
       *['shimane-'+x+'.html' for x in 'koura kumura hane senjo otsuka'.split()],
       *['hokuriku-'+x+'.html' for x in 'mikuni-itsuki mikuni-shinko tokumitsu ohama'.split()],
       'hokuriku-mikuni-itsuki_guide.html','about.html','contact.html','privacy.html','gear/index.html','line/index.html','forecast-10day/index.html','blog/index.php','daily/']
def source():
    files=[(ROOT/x,True,True) for x in PAGES if (ROOT/x).is_file()]
    files += [(ROOT/'scripts/ks_shell/header.html',True,False),(ROOT/'scripts/ks_shell/footer.html',False,True),(ROOT/'rider/common.php',True,True)]
    results=[]
    for p,m,f in files:
        b=p.read_bytes();base=b
        a=patch(base,m,f);assert patch(a,m,f)==a
        results.append((p,b,a))
    for p,b,a in results:
        if b!=a:p.write_bytes(a)
        print('SOURCE OK',p.relative_to(ROOT))
def audit_one(p):
    try:
        with urlopen(Request('https://kansai.rss7.net/'+p,headers={'User-Agent':'KS navigation QA'}),timeout=12) as r:b=r.read()
        a=patch(b);assert patch(a)==a
        return p,'OK'
    except Exception as e:return p,'SKIP '+str(e)
if __name__=='__main__':
    if sys.argv[1]=='source':source()
    elif sys.argv[1]=='manifest':print('\n'.join(PAGES))
    elif sys.argv[1]=='audit':
        with ThreadPoolExecutor(max_workers=6) as pool:
            results=list(pool.map(audit_one,PAGES))
        for p,s in results:print(s,p,flush=True)
        if any(s!='OK' for p,s in results):sys.exit(1)
    elif sys.argv[1]=='patch':
        p=Path(sys.argv[2]);b=p.read_bytes();a=patch(b);assert patch(a)==a;Path(sys.argv[3]).write_bytes(a)
