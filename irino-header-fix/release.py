"""Irino hero title and transparent header only."""
import hashlib, os, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'irino-forecast-repair'))
from release import public, connect, find, write_atomic, check
ROOT='irino.html'
PIN='33f8d6f5aa22578dc40904863db595211c13946bdb1735fee759db2577753eb9'
CSS='<style id="irino-header-title-fix">body[data-shimanto-id="irino"] .top-bar{position:fixed;top:0;left:0;right:0;width:100%;box-sizing:border-box;background:transparent;backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:none;border-bottom:0;z-index:100}body[data-shimanto-id="irino"].ks-irino-scrolled .top-bar,body[data-shimanto-id="irino"].ks-irino-menu-open .top-bar{background:#102338}body[data-shimanto-id="irino"] .ks-irino-copy .ks-irino-title{font-size:clamp(2.4rem,9vw,6rem);letter-spacing:.08em}</style>'
def transform(raw):
    s=raw.decode('utf-8')
    check(hashlib.sha256(raw).hexdigest()==PIN,'Live baseline drift')
    old='<p class="ks-irino-title">\u5165\u91ce</p>'
    new='<h1 class="ks-irino-title">\u5165\u91ce\u6ce2\u60c5\u5831</h1>'
    check(s.count(old)==1 and len(re.findall(r'<h1\b',s))==1,'Unexpected heading')
    s,n=re.subn(r'<h1( class="spot-title"[^>]*)>(.*?)</h1>',r'<h2\1>\2</h2>',s,flags=re.S)
    check(n==1,'Unexpected spot title')
    s=s.replace(old,new,1).replace('</head>',CSS+'\n</head>',1)
    check(len(re.findall(r'<h1\b',s))==1 and new in s,'H1 check failed')
    return s.encode('utf-8')
def main():
    mode=os.environ['RELEASE_MODE']; check(mode in ('preflight','publish'),'Invalid mode')
    raw=public(ROOT); after=transform(raw)
    guards={p:public(p) for p in ('shimanto/hourly/irino.html','shimanto/irino-shared-forecast-20261205.js','futami.html','ukibuchi.html')}
    work=pathlib.Path('irino-header-report');work.mkdir();(work/'before.html').write_bytes(raw)
    with connect() as ftp:
        check(find(ftp,ROOT)==raw,'FTPS baseline drift')
        print('PREFLIGHT OK: Irino H1 and header only',flush=True)
        if mode=='preflight':return
        try:
            write_atomic(ftp,ROOT,after)
            check(public(ROOT)==after,'Public HTML mismatch')
            for p,b in guards.items():check(public(p)==b,'Protected path changed: '+p)
        except Exception:
            if find(ftp,ROOT)==after:write_atomic(ftp,ROOT,raw)
            check(public(ROOT)==raw,'Rollback verification failed')
            raise
        print('PUBLISH OK: Irino HTML verified; forecast and other pages unchanged',flush=True)
if __name__=='__main__':
    try: main()
    except Exception as e:
        print(str(e) if isinstance(e,RuntimeError) else type(e).__name__,file=sys.stderr);sys.exit(1)
