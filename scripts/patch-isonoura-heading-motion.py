from pathlib import Path
import sys, subprocess, re
BASE='4db36336bbcefeb38ed678ff33bf4adfad47550e'
SPOT='isonoura.html'
OLD=b'<i class="fa-solid fa-calendar-week ico" aria-hidden="true"></i>'
NEW=b'<span class="ico ks10-square-motion" aria-hidden="true">'+b'<span></span>'*5+b'</span>'
HEAD=rb'<h2 class="section-title ks10-title" id="ks10-title">[\s\S]*?</h2>'
CREDIT=b'''/* From Uiverse.io by Nawsome - https://uiverse.io/Nawsome/slimy-tiger-93
MIT License, Copyright (c) Nawsome */'''
paths=[
 [(0,0,0),(8.333,0,1),(100,0,1)],
 [(0,0,1),(8.333,0,2),(16.67,1,2),(25,1,1),(83.33,1,1),(91.67,1,0),(100,0,0)],
 [(0,1,1),(16.67,1,1),(25,1,0),(33.33,2,0),(41.67,2,1),(66.67,2,1),(75,2,2),(83.33,1,2),(91.67,1,1),(100,1,1)],
 [(0,2,1),(33.33,2,1),(41.67,2,2),(50,3,2),(58.33,3,1),(100,3,1)],
 [(0,3,1),(50,3,1),(58.33,3,0),(66.67,2,0),(75,2,1),(100,2,1)]
]
def css():
 s=['<style id="ks10-square-motion-style">', CREDIT.decode(),
 '#ks10-title .ks10-square-motion{--ks10-square:6px;--ks10-offset:7px;position:relative;display:inline-block;width:27px;height:20px;flex:0 0 27px;align-self:center;line-height:1;pointer-events:none}',
 '#ks10-title .ks10-square-motion>span{position:absolute;display:block;width:var(--ks10-square);height:var(--ks10-square);background:currentColor;border-radius:1px;padding:0;margin:0}']
 for i,p in enumerate(paths,1):
  _,x,y=p[0];delay=[.1,.1,.2,.3,.4][i-1]
  s.append(f'#ks10-title .ks10-square-motion>span:nth-child({i}){{left:calc({x} * var(--ks10-offset));top:calc({y} * var(--ks10-offset));animation:ks10-square-{i} 2.4s .2s ease-in-out infinite,ks10-square-fade .4s {delay}s ease-out both}}')
  s.append(f'@keyframes ks10-square-{i}{{'+''.join(f'{t}%{{left:calc({x} * var(--ks10-offset));top:calc({y} * var(--ks10-offset))}}' for t,x,y in p)+'}')
 s.extend(['@keyframes ks10-square-fade{0%{transform:scale(.75);opacity:0}100%{transform:scale(1);opacity:1}}','@media(prefers-reduced-motion:reduce){#ks10-title .ks10-square-motion>span{animation:none!important}}','</style>',''])
 return '\n'.join(s).encode()
def heading(data):
 matches=re.findall(HEAD,data)
 if len(matches)!=1:raise ValueError('unique heading required')
 return matches[0]
def patch(data,base=None):
 old=heading(data)
 if old.count(OLD)!=1 or b'ks10-square-motion' in data or data.count(b'</head>')!=1:raise ValueError('unexpected baseline')
 if base is not None and old!=heading(base):raise ValueError('heading changed')
 new=old.replace(OLD,NEW,1)
 style=css().replace(b'\n',b'\r\n') if b'\r\n' in data else css()
 out=data.replace(old,new,1).replace(b'</head>',style+b'</head>',1)
 assert out.replace(style,b'',1).replace(new,old,1)==data
 return out
def main():
 mode=sys.argv[1]
 if mode=='source':
  p=Path(SPOT);p.write_bytes(patch(p.read_bytes()))
 elif mode=='test':
  base=subprocess.check_output(['git','show',BASE+':'+SPOT]);new=Path(SPOT).read_bytes()
  assert patch(base).replace(b'\r\n',b'\n')==new.replace(b'\r\n',b'\n')
  assert heading(new)==heading(base).replace(OLD,NEW,1)
  assert new.count(CREDIT.replace(b'\n',b'\r\n'))==1 or new.count(CREDIT)==1
  for altered in [base.replace(OLD,b'<i class="other"></i>',1),new]:
   try:patch(altered,base)
   except ValueError:pass
   else:raise AssertionError('must reject changed heading')
  print('pilot scope and attribution verified')
 elif mode=='release':
  stage=Path(sys.argv[2]);base=subprocess.check_output(['git','show',BASE+':'+SPOT])
  live=(stage/'before'/SPOT).read_bytes();new=Path(SPOT).read_bytes()
  assert patch(base).replace(b'\r\n',b'\n')==new.replace(b'\r\n',b'\n')
  (stage/'expected'/SPOT).write_bytes(patch(live,base));print('scoped pilot verified')
 else:raise ValueError(mode)
if __name__=='__main__':main()
