from pathlib import Path
import re,sys,subprocess
SPOTS='isonoura kounohama ikumi komatsu irago shizunami hamadutu takahama hakuto'.split()
BASE='2bff896d1a254ba1fdbe50466ef623f407f47fca'
STYLE=b'''<style id="ks-guide-glow-style">
/* From Uiverse.io by bhaveshxrawat - https://uiverse.io/bhaveshxrawat/dangerous-quail-58
MIT License, Copyright (c) bhaveshxrawat (Bhavesh Rawat) */
@property --ks-guide-glow-angle {
  syntax: "<angle>";
  inherits: false;
  initial-value: 0deg;
}
@keyframes ks-guide-glow-spin {
  from { --ks-guide-glow-angle: 0deg; }
  to { --ks-guide-glow-angle: 360deg; }
}
@supports (background: conic-gradient(from 0deg, #00b7ff, #ff30ff)) {
  a.ks-guide-glow {
    --ks-guide-glow-angle: 0deg;
    background: linear-gradient(120deg,#24242c,#102532) padding-box,
      conic-gradient(from var(--ks-guide-glow-angle),#00b7ff,transparent 20%,#ff30ff 50%,transparent 70%,#00b7ff) border-box !important;
    border-color: transparent !important;
    border-radius: 3px;
    animation: ks-guide-glow-spin 3s linear infinite;
  }
}
a.ks-guide-glow:focus-visible { outline: 2px solid #b6eaff; outline-offset: 3px; }
@media (prefers-reduced-motion: reduce) {
  a.ks-guide-glow { animation: none; }
}
</style>
'''
def anchor(data,spot):
    pattern=rb'<a\b[^>]*href="'+spot.encode()+rb'_guide\.html"[^>]*>[\s\S]*?</a>'
    matches=re.findall(pattern,data)
    if len(matches)!=1:raise ValueError(f'{spot}: ambiguous guide anchor')
    return matches[0]
def patch(data,spot,base=None):
    old=anchor(data,spot)
    if base is not None and old.replace(b'\r\n',b'\n')!=anchor(base,spot).replace(b'\r\n',b'\n'):raise ValueError(f'{spot}: live guide changed')
    if b'ks-guide-glow' in data or data.count(b'</head>')!=1:raise ValueError(f'{spot}: unexpected existing style or head')
    opening,body=old.split(b'>',1)
    if b'class="' in opening:
        newopening=opening.replace(b'class="',b'class="ks-guide-glow ',1)
    else:newopening=opening.replace(b'<a ',b'<a class="ks-guide-glow" ',1)
    new=newopening+b'>'+body
    style=STYLE.replace(b'\n',b'\r\n') if b'\r\n' in data else STYLE
    out=data.replace(old,new,1).replace(b'</head>',style+b'</head>',1)
    assert out.replace(style,b'',1).replace(new,old,1)==data
    return out
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='source':
        for s in SPOTS:
            p=Path(s+'.html');p.write_bytes(patch(p.read_bytes(),s));print('source',s)
    elif mode=='release':
        stage=Path(sys.argv[2])
        for s in SPOTS:
            p=s+'.html';old=subprocess.check_output(['git','show',BASE+':'+p]);live=(stage/'before'/p).read_bytes()
            expected=patch(old,s).replace(b'\r\n',b'\n')
            assert expected==Path(p).read_bytes().replace(b'\r\n',b'\n'),f'{s}: source mismatch'
            (stage/'expected'/p).write_bytes(patch(live,s,old));print('scoped',s)
    else:raise ValueError(mode)
