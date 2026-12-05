"""Repair clock and forecast-bar presentation, without modifying forecast sources."""
from hashlib import sha256
import re

SITE='https://kansai.rss7.net'
SHIMANTO=tuple(x+'.html' for x in ('ukibuchi','irino','futami','hirano','oki'))
SHIMANE=tuple('shimane-'+x+'.html' for x in ('koura','kumura','hane','senjo','otsuka'))
ORDER=SHIMANTO+SHIMANE
CLOCK_OLD=b'<span class="tag-live" id="clockTag"><span class="dot"></span>LIVE --:--</span>'
CLOCK_NEW=b'<span class="tag-live" id="clockTag"><span class="dot" aria-hidden="true"></span><time id="ks-regional-jst">JST</time></span>'
CLOCK_SCRIPT=b'''<script id="ks-regional-live-clock">
(function(){
  const element=document.getElementById('ks-regional-jst');
  if(!element) return;
  const jst=new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const update=()=>{const now=new Date();element.dateTime=now.toISOString();element.textContent='JST '+jst.format(now);};
  update();setInterval(update,1000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)update();});
})();
</script>
'''
STYLE=b'''<style id="ks-regional-forecast-ui">
#ks10-forecast.ks10-section .ks10-track{box-sizing:border-box;padding:0 0 5px}
#ks10-forecast.ks10-section .ks10-fill{top:auto;height:4px;bottom:1px;border-radius:3px;pointer-events:none}
</style>
'''

def check(ok, message):
    if not ok: raise RuntimeError(message)

def transform(live):
    check(set(live)==set(ORDER),'Unexpected patch scope')
    out={}
    for path in ORDER:
        raw=live[path]
        check(raw.count(b'</head>')==1 and raw.count(b'</body>')==1,'Unexpected head/body: '+path)
        check(b'ks-regional-forecast-ui' not in raw and b'ks-regional-live-clock' not in raw,'Already patched: '+path)
        check(raw.count((f'<link rel="canonical" href="{SITE}/{path}">').encode())==1 and b'noindex' not in b''.join(re.findall(rb'<meta[^>]+robots[^>]+>',raw,re.I)).lower(),'Search metadata changed: '+path)
        check(raw.count(b'id="ks-regional-ga4"')==1 and raw.count(b'id="ks10-body"')==1,'Analytics/forecast anchors changed: '+path)
        check(raw.count(b'#ks10-forecast .ks10-fill{position:absolute;top:0;bottom:0;left:0;')==1,'Unexpected daily bar CSS: '+path)
        patched=raw.replace(b'</head>',STYLE+b'</head>',1)
        if path in SHIMANTO:
            check(raw.count(CLOCK_OLD)==1,'Unexpected clock marker: '+path)
            patched=patched.replace(CLOCK_OLD,CLOCK_NEW,1).replace(b'</body>',CLOCK_SCRIPT+b'</body>',1)
        undo=patched.replace(STYLE,b'',1)
        if path in SHIMANTO: undo=undo.replace(CLOCK_SCRIPT,b'',1).replace(CLOCK_NEW,CLOCK_OLD,1)
        check(sha256(raw).digest()==sha256(undo).digest(),'Unrelated changes: '+path)
        out[path]=patched
    return out
