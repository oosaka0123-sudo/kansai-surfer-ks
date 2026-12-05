import pathlib,re,sys
from urllib.parse import urlsplit
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parent.parent
SPOTS=('isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto')
REGION=('ukibuchi','irino','futami','hirano','oki')
SHIMANE=('koura','kumura','hane','senjo','otsuka')
NAMES=('\u53e4\u6d66','\u4e45\u6751','\u6ce2\u6839','\u5343\u7573','\u5927\u585a')
PAGES=['index.html',*[x+'.html' for x in SPOTS],*[x+'_guide.html' for x in SPOTS],*[x+'.html' for x in REGION],*['shimane-'+x+'.html' for x in SHIMANE],'about.html','contact.html','privacy.html','gear/index.html','line/index.html']
LINKS=['/shimane-'+x+'.html' for x in SHIMANE]
LABEL='\u5cf6\u6839\u30a8\u30ea\u30a2'
MENU='<div class="mm-section" data-ks-shimane-menu="1" style="font-size:12px">'+LABEL+'</div>\n'+''.join(f'<a href="{u}" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>{n}</span></a>\n' for u,n in zip(LINKS,NAMES))
FOOT='<nav data-ks-shimane-footer="1" aria-label="'+LABEL+'" style="display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:2px 10px;margin:4px auto 14px;padding:0 10px;font-size:0.75rem;line-height:1.5;color:var(--cream-soft,#d3dce3);">\n<span style="color:var(--teal-pale,#7de2f5);font-size:0.68rem;letter-spacing:0.06em;white-space:nowrap;">'+LABEL+'</span>'+''.join(f'<a href="{u}" style="font-size:inherit;color:inherit;line-height:1.5;padding:5px 4px;white-space:nowrap;">{n}</a>' for u,n in zip(LINKS,NAMES))+'\n</nav>\n'
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':
   h=dict(attrs).get('href','')
   if urlsplit(h).netloc not in ('','kansai.rss7.net'):return
   self.links.append('/'+urlsplit(h).path.lstrip('/'))
def links(s):
 p=Links();p.feed(s);return [x for x in p.links if x in LINKS]
def patch(data):
 s=data.decode('utf-8')
 m=list(re.finditer(r'<div\b[^>]*\bid=["\x27]mobileMenu["\x27][^>]*>',s,re.I))
 assert len(m)==1,'mobileMenu missing/duplicate'
 other=list(re.finditer(r'<div\b[^>]*class=["\x27]mm-section["\x27][^>]*>\s*\u305d\u306e\u4ed6\s*</div>',s[m[0].end():],re.I))
 assert len(other)==1,'other section missing/duplicate'
 pos=m[0].end()+other[0].start()
 old=links(s[m[0].end():pos]); assert not old or old==LINKS,old
 menu_changed=not old
 if menu_changed:s=s[:pos]+MENU+s[pos:]
 f=list(re.finditer(r'<footer\b[^>]*>.*?</footer>',s,re.I|re.S));assert len(f)==1,'footer missing/duplicate'
 body=f[0].group();old=links(body);assert not old or old==LINKS,old
 foot_changed=not old
 if foot_changed:
  g=list(re.finditer(r'<div\b[^>]*class=["\x27]footer-links["\x27][^>]*>\s*<span\b[^>]*>[^<]*(?:<i\b[^>]*></i>)?\s*GUIDE\s*</span>',body,re.I))
  assert len(g)==1,'guide footer anchor missing/duplicate'
  pos=f[0].start()+g[0].start();s=s[:pos]+FOOT+s[pos:]
 after=s.encode('utf-8')
 restored=after
 if foot_changed:restored=restored.replace(FOOT.encode(),b'',1)
 if menu_changed:restored=restored.replace(MENU.encode(),b'',1)
 assert restored==data,'outside nav changed'
 return after
if __name__=='__main__':
 if sys.argv[1]=='manifest':print('\n'.join(PAGES))
 elif sys.argv[1]=='prepare':
  w=pathlib.Path(sys.argv[2]); changed=[]
  for p in PAGES:
   before=(w/'before'/p).read_bytes()
   try:after=patch(before);assert patch(after)==after
   except Exception as e:raise RuntimeError(p) from e
   (w/'after'/p).write_bytes(after)
   if before!=after:changed.append(p)
   print('PATCH' if before!=after else 'EXISTING',p)
  (w/'changed').write_text(''.join(x+'\n' for x in changed),encoding='ascii')
 elif sys.argv[1]=='source':
  for p in PAGES:
   f=ROOT/p
   if f.is_file():
    b=f.read_bytes();a=patch(b)
    if b!=a:f.write_bytes(a);print('SOURCE',p)
