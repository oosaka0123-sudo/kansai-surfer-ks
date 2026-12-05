"""Make regional forecast symbols independent of installed emoji fonts and label model detail."""
import re

SITE='https://kansai.rss7.net'
SHIMANTO=tuple(x+'.html' for x in ('ukibuchi','irino','futami','hirano','oki'))
SHIMANE=tuple('shimane-'+x+'.html' for x in ('koura','kumura','hane','senjo','otsuka'))
ORDER=SHIMANTO+SHIMANE
SHARED_GRID={'futami.html','hirano.html','irino.html'}
NOTE=b'<p class="ks10-note">'
DIR='風向は現在・日別は8方位、時刻別は16方位で表示します。'.encode()
GRID='沖合波浪モデルでは、入野・双海・平野が同じ格子を参照する場合があります。波高・周期・波向は各浜の実測ではありません。'.encode()
SCRIPT='''<script id="ks-regional-weather-svg">
(function(){
  const root=document.getElementById('ks10-body');
  if(!root)return;
  const shapes={
    '☀':['晴れ','M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0'],
    '⛅':['晴れ時々曇り','M10 5a4 4 0 0 0-5 5m1-7L5 2m-4 5h2m1 12a3 3 0 1 1 1-6 5 5 0 0 1 9-2 4 4 0 1 1 2 8Z'],
    '☁':['曇り','M6 18a4 4 0 0 1-1-7 6 6 0 0 1 11-1 4.2 4.2 0 1 1 1 8Z'],
    '🌫':['霧','M4 7h16M2 12h20M4 17h16'],
    '🌧':['雨','M6 14a3.5 3.5 0 0 1-1-7 5.5 5.5 0 0 1 11 0 3.5 3.5 0 0 1 2 7Zm2 3-2 4m7-4-2 4m7-4-2 4'],
    '🌨':['雪','M6 14a3.5 3.5 0 0 1-1-7 5.5 5.5 0 0 1 11 0 3.5 3.5 0 0 1 2 7Zm2 4v2m4-3v2m4-1v2'],
    '⛈':['雷雨','M6 13a3.5 3.5 0 0 1-1-7 5.5 5.5 0 0 1 11 0 3.5 3.5 0 0 1 2 7h-2m-5-2-2 5h4l-3 6']
  };
  function paint(){
    root.querySelectorAll('.ks10-weather').forEach(node=>{
      const shape=shapes[node.textContent.trim().replaceAll(String.fromCodePoint(0xfe0f),'')];
      if(!shape)return;
      const ns='http://www.w3.org/2000/svg';
      const vector=document.createElementNS(ns,'svg'),line=document.createElementNS(ns,'path');
      vector.setAttribute('width','16');vector.setAttribute('height','16');vector.setAttribute('viewBox','0 0 24 24');
      vector.setAttribute('aria-hidden','true');vector.setAttribute('focusable','false');
      vector.style.verticalAlign='middle';
      line.setAttribute('d',shape[1]);line.setAttribute('fill','none');line.setAttribute('stroke','currentColor');
      line.setAttribute('stroke-width','1.8');line.setAttribute('stroke-linejoin','round');line.setAttribute('stroke-linecap','round');
      vector.append(line);
      node.setAttribute('role','img');
      if(!node.hasAttribute('aria-label'))node.setAttribute('aria-label',shape[0]);
      if(!node.title)node.title=shape[0];
      node.replaceChildren(vector);
    });
  }
  paint();
  new MutationObserver(paint).observe(root,{childList:true,subtree:true});
})();
</script>
'''.encode()

def check(ok, message):
    if not ok: raise RuntimeError(message)

def transform(live):
    check(set(live)==set(ORDER),'Unexpected patch scope')
    out={}
    for path in ORDER:
        raw=live[path]
        check(raw.count(b'</body>')==1 and raw.count(NOTE)==1,'Unexpected note/body marker: '+path)
        check(raw.count(b'id="ks-regional-forecast-ui"')==1 and b'ks-regional-weather-svg' not in raw,'Unexpected regional UI state: '+path)
        check(raw.count((f'<link rel="canonical" href="{SITE}/{path}">').encode())==1 and b'noindex' not in b''.join(re.findall(rb'<meta[^>]+robots[^>]+>',raw,re.I)).lower(),'Search metadata changed: '+path)
        check(raw.count(b'id="ks-regional-ga4"')==1 and raw.count(b'id="ks10-body"')==1,'Analytics/forecast anchors changed: '+path)
        note=NOTE+DIR+(GRID if path in SHARED_GRID else b'')
        patched=raw.replace(NOTE,note,1).replace(b'</body>',SCRIPT+b'</body>',1)
        check(patched.replace(note,NOTE,1).replace(SCRIPT,b'',1)==raw,'Unrelated changes: '+path)
        out[path]=patched
    return out
