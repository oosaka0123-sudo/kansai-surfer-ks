"""Append search and measurement settings to the ten existing public forecast pages."""
import re
import xml.etree.ElementTree as ET

SITE='https://kansai.rss7.net'
PAGES=tuple(x+'.html' for x in ('ukibuchi','irino','futami','hirano','oki','shimane-koura','shimane-kumura','shimane-hane','shimane-senjo','shimane-otsuka'))
MAP='sitemap.xml'
ORDER=(*PAGES, MAP)
GAID='G-YVG6H5HXMJ'
TAG=b'<meta name="robots" content="noindex,follow">'
ANALYTICS=b"""<script id="ks-regional-ga4">
(function(w,d){
  var id='G-YVG6H5HXMJ';
  if(w.__ksRegionalGa4 || typeof w.gtag==='function' || d.querySelector('script[src*="googletagmanager.com"]')) return;
  w.__ksRegionalGa4=true;
  w.dataLayer=w.dataLayer||[];
  w.gtag=function(){w.dataLayer.push(arguments);};
  w.gtag('js',new Date());
  w.gtag('config',id);
  var tag=d.createElement('script');
  tag.async=true;
  tag.src='https://www.googletagmanager.com/gtag/js?id='+id;
  d.head.appendChild(tag);
})(window,document);
</script>
"""
NS='{http://www.sitemaps.org/schemas/sitemap/0.9}'

def check(ok, message):
    if not ok: raise RuntimeError(message)

def locations(blob):
    xml=ET.fromstring(blob)
    check(xml.tag==NS+'urlset','Unexpected sitemap type')
    return [item.findtext(NS+'loc') for item in xml.findall(NS+'url')]

def transform(live):
    check(set(live)==set(ORDER),'Unexpected patch scope')
    out={}
    for p in PAGES:
        raw=live[p]
        canonical=(f'<link rel="canonical" href="{SITE}/{p}">').encode()
        check(raw.count(canonical)==1,'Unexpected canonical: '+p)
        check(raw.count(TAG)==1 and len(re.findall(rb'<meta\b[^>]*noindex[^>]*>',raw,re.I))==1,'Unexpected robots rule: '+p)
        check(raw.count(b'</head>')==1 and b'nofollow' not in raw.lower(), 'Unsafe head: '+p)
        check(not re.search(rb'googletagmanager|google-analytics\.com|G-YVG6H5HXMJ|\bgtag\s*\(|nami_common\.js',raw,re.I),'Existing analytics: '+p)
        out[p]=raw.replace(TAG,b'',1).replace(b'</head>', ANALYTICS+b'</head>',1)
        check(out[p].replace(ANALYTICS,b'',1)==raw.replace(TAG,b'',1),'Out of scope edit: '+p)
    raw=live[MAP]
    old=locations(raw)
    new=[f'{SITE}/{p}' for p in PAGES]
    check(len(old)>100 and not set(old).intersection(new),'Unexpected sitemap already has a destination')
    check(raw.count(b'</urlset>')==1 and all(v and v.startswith(SITE+'/') for v in old),'Unexpected sitemap contents')
    nl=b'\r\n' if b'\r\n' in raw else b'\n'
    added=nl.join(b'  <url><loc>'+x.encode()+b'</loc></url>' for x in new)+nl
    out[MAP]=raw.replace(b'</urlset>',added+b'</urlset>',1)
    check(locations(out[MAP])==old+new and out[MAP].replace(added,b'',1)==raw,'Unexpected sitemap changes')
    return out
