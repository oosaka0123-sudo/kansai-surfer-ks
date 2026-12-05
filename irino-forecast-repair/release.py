"""Irino only. FTP control/data use TLS; never write shared files."""
import ftplib
from hashlib import sha256
import io
import os
import pathlib
import ssl
import subprocess
import sys
from urllib.request import Request, urlopen
from uuid import uuid4
from patch import BASE, CHILD, CHILD_JS, PARENT_JS, ROOT, transform

HOST='ftp.lolipop.jp'
SITE='https://kansai.rss7.net'
REMOTE_ROOT='/kansai'
ORDER=(PARENT_JS,CHILD_JS,CHILD,ROOT)
GUARD=('futami.html','ukibuchi.html','hirano.html','oki.html','shimane-koura.html','robots.txt','sitemap.xml')

def check(ok, message):
    if not ok: raise RuntimeError(message)

def public(path):
    u=f'{SITE}/{path}?irino_guard={uuid4().hex}'
    with urlopen(Request(u,headers={'Cache-Control':'no-cache','User-Agent':'KansaiSurfRelease/1.0'}),timeout=20) as r:
        check(r.url.split('?')[0]==u.split('?')[0], 'Unexpected redirect: '+path)
        raw=r.read(1024*1024+1)
    check(len(raw)<1024*1024,'Unexpected file size: '+path)
    return raw

def digest(b):
    return sha256(b).hexdigest() if b is not None else 'missing'

def split(p):
    path=pathlib.PurePosixPath(p)
    return REMOTE_ROOT if str(path.parent)=='.' else REMOTE_ROOT+'/'+str(path.parent),path.name

def connect():
    f=ftplib.FTP_TLS(context=ssl.create_default_context(),timeout=25)
    f.connect(HOST,21);f.login(os.environ['FTP_USER'],os.environ['FTP_PASS']);f.prot_p()
    return f

def find(ftp,p):
    d,name=split(p)
    ftp.cwd(d)
    names={pathlib.PurePosixPath(i).name for i in ftp.nlst()}
    if name not in names: return None
    raw=io.BytesIO()
    ftp.retrbinary('RETR '+name,raw.write)
    return raw.getvalue()

def write_atomic(ftp,p,b):
    d,name=split(p)
    ftp.cwd(d)
    stage='irino-'+uuid4().hex+'.stage'
    attempted=False
    try:
        attempted=True
        ftp.storbinary('STOR '+stage,io.BytesIO(b))
        got=io.BytesIO();ftp.retrbinary('RETR '+stage,got.write)
        check(got.getvalue()==b,'Stage differs: '+p)
        ftp.rename(stage,name)
        attempted=False
    finally:
        if attempted:
            names={pathlib.PurePosixPath(i).name for i in ftp.nlst()}
            if stage in names: ftp.delete(stage)
    check(find(ftp,p)==b,'FTPS readback differs: '+p)

def main():
    mode=os.environ.get('RELEASE_MODE')
    check(mode in {'preflight','publish'},'Unexpected mode')
    work=pathlib.Path('irino-release-report')
    work.mkdir(exist_ok=False)
    live={p:public(p) for p in BASE}
    after=transform(live)
    check(set(after)==set(ORDER),'Unexpected write scope')
    for p in (PARENT_JS, CHILD_JS):
        test=work/pathlib.PurePosixPath(p).name
        test.write_bytes(after[p]); subprocess.run(['node','--check',str(test)],check=True)
    keep={p:public(p) for p in GUARD}
    with connect() as ftp:
        before={p:find(ftp,p) for p in ORDER}
        check(before[ROOT]==live[ROOT] and before[CHILD]==live[CHILD],'FTPS/HTTPS baseline mismatch')
        check(all(before[p] is None for p in (PARENT_JS,CHILD_JS)),'New assets already present; stop without overwrite')
        for p in ('shimanto/unified.js','shimanto/hourly/adapter.js'):
            check(find(ftp,p)==live[p],'Shared source drift')
        for p in (ROOT,CHILD):
            dest=work/'before'/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(before[p])
        print('PREFLIGHT OK: two Irino HTML files match; two new scripts absent; no shared writes.',flush=True)
        if mode=='preflight':return
        touched=[]
        try:
            for p in ORDER:
                check(find(ftp,p)==before[p],'Concurrent edit: '+p)
                touched.append(p)
                write_atomic(ftp,p,after[p])
            for p in ORDER:
                check(public(p)==after[p],'HTTPS verification failed: '+p)
            for p in GUARD:
                check(public(p)==keep[p],'Protected route changed: '+p)
            for p in ('shimanto/unified.js','shimanto/hourly/adapter.js'):
                check(public(p)==live[p],'Shared script changed: '+p)
            print('PUBLISH OK: the four Irino paths matched over HTTPS; shared scripts and protected pages unchanged.',flush=True)
        except Exception:
            failed=[]
            with connect() as restore:
                for p in reversed(touched):
                    try:
                        cur=find(restore,p)
                        if cur==after[p]:
                            if before[p] is None:
                                d,name=split(p);restore.cwd(d);restore.delete(name)
                            else:
                                write_atomic(restore,p,before[p])
                        check(find(restore,p)==before[p],'Rollback conflict: '+p)
                    except Exception:
                        failed.append(p)
            print('Rollback '+('needs review: '+', '.join(failed) if failed else 'verified'),flush=True)
            raise

if __name__=='__main__':
    try: main()
    except Exception as exc:
        # Never output the FTPS server's authentication replies or environment values.
        msg=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        print(msg,file=sys.stderr);sys.exit(1)
