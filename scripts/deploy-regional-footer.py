import os,sys,subprocess,urllib.request,pathlib,time
from regional_footer import patch,URLS,FOOTER
ROOT='/kansai'
SITE='https://kansai.rss7.net'
assert os.environ.get('GITHUB_REF')=='refs/heads/ops/regional-footer-release-193'
assert os.environ.get('GITHUB_ACTOR')=='oosaka0123-sudo'
user=os.environ['FTP_USER']; password=os.environ['FTP_PASS']
assert user and password and not any(c in user+password for c in '\r\n\0')
work=pathlib.Path(os.environ['RUNNER_TEMP'])/'ks-regional-footer'
paths=['index.html']+[s+'.html' for s in ['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto','ukibuchi','irino','futami','hirano','oki']]+['line/index.html']
def q(s):return '"'+str(s).replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('\x60','\\\x60')+'"'
def ftp(cmd):
    commands=['set cmd:fail-exit true','set ftp:ssl-force true','set ftp:ssl-protect-data true','set ssl:verify-certificate true','set ftp:passive-mode true','set net:timeout 20','set net:max-retries 2','open -u '+q(user)+','+q(password)+' ftp.lolipop.jp',cmd,'bye','']
    r=subprocess.run(['lftp'],input='\n'.join(commands),text=True,capture_output=True,timeout=80)
    if r.returncode:raise RuntimeError('FTPS operation failed')
def get(path):
    req=urllib.request.Request(SITE+'/'+path+'?footer_verify='+str(time.time_ns()),headers={'Cache-Control':'no-cache'})
    with urllib.request.urlopen(req,timeout=20) as r:
        assert r.status==200 and r.geturl().startswith(SITE+'/')
        return r.read()
def download(p,d):
    d.parent.mkdir(parents=True,exist_ok=True)
    ftp('get '+q(ROOT+'/'+p)+' -o '+q(d))
    return d.read_bytes()
def upload(p,d):ftp('put '+q(d)+' -o '+q(ROOT+'/'+p))
def preflight():
    for url in URLS:
        with urllib.request.urlopen(urllib.request.Request(url.decode(),headers={'User-Agent':'Mozilla/5.0 KS footer check'}),timeout=25) as r:
            assert r.status==200 and r.geturl().startswith(url.decode())
    for p in paths:
        old=download(p,work/'original'/p)
        assert old==get(p),'FTP/HTTPS baseline mismatch: '+p
        new=patch(old)
        dest=work/'candidate'/p;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(new)
        print('prepared',p,flush=True)
def publish():
    changed=[]
    try:
        for p in paths:
            old=(work/'original'/p).read_bytes()
            new=(work/'candidate'/p).read_bytes()
            assert new==patch(old)
            assert get(p)==old,'concurrent edit: '+p
            if new!=old:
                changed.append(p);upload(p,work/'candidate'/p)
            assert get(p)==new,'live verification failed: '+p
        for p in paths:
            live=get(p);assert all(FOOTER.search(live).group().count(u)==1 for u in URLS)
        print('Verified all 16 public footer pages',flush=True)
    except Exception:
        errors=[]
        for p in reversed(changed):
            try:
                # Refuse to overwrite an independent concurrent edit.
                live=get(p)
                old=(work/'original'/p).read_bytes()
                new=(work/'candidate'/p).read_bytes()
                if live==old:continue
                assert live==new,'concurrent change; manual restoration required'
                upload(p,work/'original'/p)
                assert get(p)==old
            except Exception:errors.append(p)
        if errors:print('Manual restoration needed: '+','.join(errors),flush=True)
        raise
if sys.argv[1]=='preflight':preflight()
elif sys.argv[1]=='publish':publish()
else:raise ValueError('invalid mode')
