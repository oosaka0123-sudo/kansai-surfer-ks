from pathlib import Path
import re, subprocess, sys
BASE='06fefca64a2b1e021742f84eec16f0352e2b8ee6'
SPOT='isonoura.html'
STYLE=rb'<style id="ks10-square-motion-style">[\s\S]*?</style>'
HEAD=rb'<h2 class="section-title ks10-title" id="ks10-title">[\s\S]*?</h2>'
def norm(s): return s.replace(b'\r\n',b'\n')
def unique(pattern,data):
    m=re.findall(pattern,data)
    if len(m)!=1: raise ValueError('unique match required')
    return m[0]
def baseline(): return subprocess.check_output(['git','show',BASE+':'+SPOT])
def patch(data,base):
    old=unique(STYLE,data)
    if norm(old)!=norm(unique(STYLE,base)) or norm(unique(HEAD,data))!=norm(unique(HEAD,base)):
        raise ValueError('heading or original motion differs from approved baseline')
    nl=b'\r\n' if b'\r\n' in old else b'\n'
    new=norm(old)
    if new.count(b'background:currentColor')!=1: raise ValueError('unexpected background')
    new=new.replace(b'background:currentColor',b'background:var(--ks10-c1)')
    new,n=re.subn(rb'(animation:ks10-square-[1-5] 2\.4s \.2s ease-in-out infinite,ks10-square-fade \.4s 0\.[1-4]s ease-out both)(?=\})',rb'\1,ks10-color-cross 2.4s .2s steps(1,end) infinite',new)
    if n!=5: raise ValueError('five animation rules required')
    palette=b'''
#ks10-title .ks10-square-motion>span:nth-child(odd){--ks10-c1:#ffa826;--ks10-c2:#19d1ed}
#ks10-title .ks10-square-motion>span:nth-child(even){--ks10-c1:#19d1ed;--ks10-c2:#ffa826}
@keyframes ks10-color-cross{0%{background:var(--ks10-c1)}50%,100%{background:var(--ks10-c2)}}
'''
    new=new.replace(b'@media(prefers-reduced-motion:reduce)',palette+b'@media(prefers-reduced-motion:reduce)')
    new=new.replace(b'\n',nl)
    out=data.replace(old,new,1)
    assert out.replace(new,old,1)==data
    assert re.findall(rb'@keyframes ks10-square-[^\n\r]+',old)==re.findall(rb'@keyframes ks10-square-[^\n\r]+',new)
    return out
def main():
    mode=sys.argv[1]; base=baseline(); p=Path(SPOT)
    if mode=='source': p.write_bytes(patch(p.read_bytes(),base))
    elif mode=='test':
        current=p.read_bytes()
        expected=patch(base,base)
        # Compare the original pilot's exact heading and motion style, not unrelated HTML.
        assert norm(unique(STYLE,expected))==norm(unique(STYLE,current))
        assert norm(unique(HEAD,expected))==norm(unique(HEAD,current))
        old_style=unique(STYLE,base)
        current_style=unique(STYLE,current)
        # Reapply to the current document and prove all surrounding bytes survive.
        restored=current.replace(current_style,old_style,1)
        assert norm(patch(restored,base))==norm(current)
        assert unique(HEAD,base)==unique(HEAD,p.read_bytes())
        for altered in [base.replace(b'background:currentColor;border-radius:1px',b'background:red;border-radius:1px'),p.read_bytes()]:
            try: patch(altered,base)
            except ValueError: pass
            else: raise AssertionError('must reject modified motion')
        print('PASS: five paths, original fade, heading, scope and color cross')
    elif mode=='release':
        stage=Path(sys.argv[2]); live=(stage/'before'/SPOT).read_bytes()
        assert norm(patch(base,base))==norm(p.read_bytes())
        (stage/'expected'/SPOT).write_bytes(patch(live,base))
        print('PASS: live motion baseline and isolated patch')
    else: raise ValueError(mode)
if __name__=='__main__': main()
