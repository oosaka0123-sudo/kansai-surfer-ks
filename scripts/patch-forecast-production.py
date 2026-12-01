from pathlib import Path
import subprocess,sys
SPOTS='isonoura kounohama ikumi komatsu irago shizunami hamadutu takahama hakuto'.split()
BASE='fdede861ecdb85263287328e51236d227f57d8d1'
def block(raw):
    n=raw.replace(b'\r\n',b'\n')
    start=b'    var running=false'
    end=b'\n    render(null,null);'
    if n.count(start)!=1: raise ValueError('unexpected load marker')
    i=n.index(start);j=n.index(end,i)
    b=n[i:j]
    if b.count(b'forecast_days=10') not in (1,2) or b.count(b'async function load(){')!=1: raise ValueError('unexpected forecast block')
    return b
def patch(raw,old,new):
    oldblock=block(old);newblock=block(new)
    matches=[(oldblock,newblock),(oldblock.replace(b'\n',b'\r\n'),newblock.replace(b'\n',b'\r\n'))]
    found=[(a,b) for a,b in matches if raw.count(a)==1]
    if len(found)!=1: raise ValueError('production forecast block changed; refusing upload')
    a,b=found[0]
    if a==b: raise ValueError('empty change')
    out=raw.replace(a,b,1)
    if out.count(b)!=1 or out.replace(b,a,1)!=raw: raise ValueError('scope verification failed')
    return out
def main():
    stage=Path(sys.argv[1])
    for s in SPOTS:
        p=s+'.html'
        before=(stage/'before'/p).read_bytes()
        old=subprocess.check_output(['git','show',BASE+':'+p])
        new=Path(p).read_bytes()
        out=patch(before,old,new)
        target=stage/'expected'/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(out)
        print('scoped patch verified:',p)
if __name__=='__main__':main()
