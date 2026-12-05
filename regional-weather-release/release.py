"""Restricted FTPS release for regional clock and bar UI only."""
import ftplib
import io
import os
import pathlib
import ssl
import sys
from urllib.request import Request, urlopen
from uuid import uuid4
from patch import ORDER, check, transform

HOST='ftp.lolipop.jp'
SITE='https://kansai.rss7.net'
REMOTE_ROOT='/kansai'
GUARD=('index.html','isonoura.html','robots.txt','sitemap.xml','shimanto/hourly/irino.html','shimane/hourly/koura.html')

def public(path):
    u=f'{SITE}/{path}?regional_weather_guard={uuid4().hex}'
    with urlopen(Request(u,headers={'Cache-Control':'no-cache','User-Agent':'KansaiSurfRelease/1.0'}),timeout=20) as r:
        check(r.url.split('?')[0]==u.split('?')[0], 'Unexpected redirect: '+path)
        if path in ORDER:
            check('noindex' not in (r.headers.get('X-Robots-Tag') or '').lower(), 'Robots header blocks '+path)
        raw=r.read(1024*1024+1)
    check(len(raw)<1024*1024,'Unexpected file size: '+path)
    return raw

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
    stage='ks-regional-'+uuid4().hex+'.stage'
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
    work=pathlib.Path('regional-weather-release-report/before')
    work.mkdir(parents=True,exist_ok=False)
    live={p:public(p) for p in ORDER}
    after=transform(live)
    keep={p:public(p) for p in GUARD}
    check(b'Sitemap: https://kansai.rss7.net/sitemap.xml' in keep['robots.txt'], 'robots.txt sitemap path changed')
    with connect() as ftp:
        before={p:find(ftp,p) for p in ORDER}
        check(all(before[p]==live[p] for p in ORDER),'FTPS/HTTPS baseline mismatch')
        for p in ORDER: (work/p).write_bytes(before[p])
        print('PREFLIGHT OK: ten regional forecast pages, weather and model notices only',flush=True)
        if mode=='preflight':return
        touched=[]
        try:
            for p in ORDER:
                check(find(ftp,p)==before[p],'Concurrent edit: '+p)
                touched.append(p)
                write_atomic(ftp,p,after[p])
            for p in ORDER: check(public(p)==after[p],'HTTPS verification failed: '+p)
            for p in GUARD: check(public(p)==keep[p],'Protected route changed: '+p)
            print('PUBLISH OK: 10 regional forecast pages verified over HTTPS; 6 guard files unchanged',flush=True)
        except Exception:
            failed=[]
            with connect() as restore:
                for p in reversed(touched):
                    try:
                        cur=find(restore,p)
                        if cur==after[p]: write_atomic(restore,p,before[p])
                        check(find(restore,p)==before[p],'Rollback conflict: '+p)
                    except Exception:
                        failed.append(p)
            print('Rollback '+('needs review: '+', '.join(failed) if failed else 'verified'),flush=True)
            raise

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print(str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__,file=sys.stderr)
        sys.exit(1)
