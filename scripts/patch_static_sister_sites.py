"""Footer-only patch for verified static Kansai public pages (no PHP or generators)."""
import re
from patch_home_sister_sites import OLD, NEW, STYLE

MARK = b'ks-sister-sites'
OLD_MARK = b'data-ks-regional-sites="1"'
HOSTS = tuple(('https://' + h + '.rss7.net/').encode() for h in ('kanto','kyushu','okinawa','tohoku'))
GROUPS = {
    "primary": tuple(x+".html" for x in "isonoura kounohama ikumi komatsu irago shizunami hamadutu takahama hakuto".split()),
    "regional": tuple(x+".html" for x in "ukibuchi irino futami hirano oki shimane-hane shimane-koura shimane-kumura shimane-otsuka shimane-senjo hokuriku-mikuni-itsuki hokuriku-mikuni-shinko hokuriku-ohama hokuriku-tokumitsu".split()) + ("shimanto/index.html",),
    "guides": tuple(x+"_guide.html" for x in "isonoura kounohama ikumi komatsu irago shizunami hamadutu takahama hakuto hokuriku-mikuni-itsuki".split()),
    "other": ("about.html","contact.html","privacy.html","gear/index.html","line/index.html","forecast-10day/index.html"),
}
ALL = {p:g for g,paths in GROUPS.items() for p in paths}
COPY = '  <div class="attr">© 2026 関西サーファー.ks · MADE IN OSAKA</div>'.encode()
NAKAMA = b'  <div class="attr" data-ks-nakama-link="1"'

def patch(data: bytes) -> bytes:
    newline = "\r\n" if b"\r\n" in data else "\n"
    old,new,style = (x.replace("\n",newline).encode() for x in (OLD,NEW,STYLE))
    foot = list(re.finditer(rb"<footer(?:\s[^>]*)?>[\s\S]*?</footer>",data))
    if (len(foot)!=1 or data.count(b"</footer>")!=1 or data.count(b"</head>")!=1
            or data.index(b"</head>") >= foot[0].start()):
        raise ValueError("Expected one head and one literal footer")
    f=foot[0].group()
    if b'img/logo-ks-white.png' not in f or f.count(COPY)!=1:
        raise ValueError("Not an approved KS footer")
    if MARK in data:
        if (data.count(new)==1 and data.count(style)==1 and f.count(new)==1 and
                all(f.count(h)==1 for h in HOSTS) and f.count(OLD_MARK)==1):
            return data
        raise ValueError("Unrecognized existing accordion")
    if OLD_MARK in data:
        if data.count(OLD_MARK)!=1 or f.count(old)!=1 or any(f.count(h)!=1 for h in HOSTS[:2]) or any(h in f for h in HOSTS[2:]):
            raise ValueError("Unrecognized old regional block")
        updated=data[:foot[0].start()]+f.replace(old,new,1)+data[foot[0].end():]
        assert updated.replace(new,old,1)==data
    else:
        if any(h in f for h in HOSTS):
            raise ValueError("Unrecognized regional link")
        if f.count(NAKAMA)>1:
            raise ValueError("Duplicate placement anchor")
        anchor=NAKAMA if NAKAMA in f else COPY
        at=foot[0].start()+f.index(anchor)
        insert=new+newline.encode()
        updated=data[:at]+insert+data[at:]
        assert updated[:at]+updated[at+len(insert):]==data
    final=updated.replace(b"</head>",style+b"</head>",1)
    assert final.replace(style,b"",1)==updated and patch(final)==final
    return final
