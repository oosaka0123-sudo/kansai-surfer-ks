import os, sys, pathlib, hashlib, json, ssl, ftplib, urllib.request, io
from contextlib import contextmanager
P=pathlib.Path
FILES=['shimane/hourly/app.js', 'shimane/hourly/adapter.js', 'shimane/hourly/hane.html', 'shimane/hourly/koura.html', 'shimane/hourly/kumura.html', 'shimane/hourly/otsuka.html', 'shimane/hourly/senjo.html']
MANIFEST='shimane/axis-rollout/manifest.json'
def sha(b): return hashlib.sha256(b).hexdigest()
def http(p):
    with urllib.request.urlopen('https://kansai.rss7.net/'+p+'?axis-rollout='+os.environ.get('GITHUB_RUN_ID','check'),timeout=25) as r:return r.read()
@contextmanager
def ftp():
    with ftplib.FTP_TLS(context=ssl.create_default_context(),timeout=25) as f:
        f.connect('ftp.lolipop.jp',21)
        f.login(os.environ['FTP_USER'],os.environ['FTP_PASS'])
        f.prot_p()
        yield f
def get(f,p):
    b=io.BytesIO();f.retrbinary('RETR /kansai/'+p,b.write);return b.getvalue()
def put(f,p,b):f.storbinary('STOR /kansai/'+p,io.BytesIO(b))
m=json.loads(P(MANIFEST).read_text())
assert set(m)==set(FILES)
candidate={p:P(p).read_bytes() for p in FILES}
assert all(sha(candidate[p])==m[p]['after'] for p in FILES)
if sys.argv[1]=='check':
    print('Manifest verified',len(FILES));sys.exit(0)
stage=P(os.environ['RUNNER_TEMP'])/('axis-'+'shimane')
if sys.argv[1]=='backup':
    with ftp() as f:
        for p in FILES:
            b=get(f,p)
            assert sha(b)==m[p]['before'] and http(p)==b,p
            out=stage/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(b)
    print('Backed up',len(FILES))
elif sys.argv[1]=='publish':
    before={p:(stage/p).read_bytes() for p in FILES}
    assert all(sha(before[p])==m[p]['before'] for p in FILES)
    touched=[]
    try:
        with ftp() as f:
            for p in FILES: assert get(f,p)==before[p],p
            order=sorted(FILES,key=lambda p: (0 if p.endswith('/app.js') else 1 if p.endswith('.js') else 2,p))
            for p in order:
                touched.append(p);put(f,p,candidate[p])
                assert get(f,p)==candidate[p],p
                assert http(p)==candidate[p],p
                print('VERIFIED',p,flush=True)
    except Exception:
        if touched:
            with ftp() as f:
                for p in reversed(touched):
                    put(f,p,before[p]);assert get(f,p)==before[p],p
            print('Restored',len(touched),flush=True)
        raise
else: raise ValueError('Unknown mode')
