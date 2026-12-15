import ftplib,ssl,os,pathlib,io,subprocess,urllib.request,time,json,sys
from importlib.machinery import SourceFileLoader
ROOT=pathlib.Path(__file__).resolve().parents[1]
nav=SourceFileLoader('hokuriku_nav',str(ROOT/'scripts/hokuriku-home-nav.py')).load_module()
BASE='e6f0fc0d7b605ff46ad485a1c3591ccf1453150a'
NEW=['hokuriku/tide/T1-2026.json','hokuriku/tide/T1-2027.json','hokuriku/hourly/mikuni-shinko.html','hokuriku/hourly/tokumitsu.html','hokuriku/hourly/ohama.html','hokuriku-mikuni-shinko.html','hokuriku-tokumitsu.html','hokuriku-ohama.html']
OLD=['hokuriku/spot-candidates.json','hokuriku-mikuni-itsuki.html']
assert os.environ['FTP_USER'] and os.environ['FTP_PASS']
def fetch_web(p):
    req=urllib.request.Request('https://kansai.rss7.net/'+p+'?ks='+str(time.time_ns()),headers={'User-Agent':'KS release verifier'})
    with urllib.request.urlopen(req,timeout=20) as r:return r.read()
def verify(p,data):
    for i in range(4):
        try:
            assert fetch_web(p)==data,'HTTPS byte mismatch '+p
            print('VERIFIED',p,flush=True);return
        except Exception:
            if i==3:raise
            time.sleep(2)
def get(ftp,p):
    b=io.BytesIO();ftp.retrbinary('RETR '+p,b.write);return b.getvalue()
def put(ftp,p,data):
    ftp.storbinary('STOR '+p,io.BytesIO(data))
    print('UPLOADED',p,flush=True)
def backup(p,data):
    q=pathlib.Path(os.environ['RUNNER_TEMP'])/'hokuriku-before'/p
    q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
def names(ftp,p):
    return {x.rstrip('/').split('/')[-1] for x in ftp.nlst(p)}
with ftplib.FTP_TLS(context=ssl.create_default_context(),timeout=25) as ftp:
    ftp.connect('ftp.lolipop.jp',21);ftp.login(os.environ['FTP_USER'],os.environ['FTP_PASS']);ftp.prot_p();ftp.cwd('/kansai')
    assert {'index.html','isonoura.html','hokuriku-mikuni-itsuki.html','hokuriku'}<=names(ftp,'.'),'unexpected root'
    if sys.argv[1]=='pages':
        payload={p:(ROOT/p).read_bytes() for p in NEW+OLD}
        cfg=json.loads(payload[OLD[0]])
        assert cfg['status']=='preview' and cfg['includeInKansaiRanking'] is False
        assert [x['id'] for x in cfg['spots']]==['mikuni-itsuki','mikuni-shinko','tokumitsu','ohama']
        assert all(not x[k]['approved'] for x in cfg['spots'] for k in ('marineProbe','weatherProbe'))
        for p in payload:
            if p.endswith('.html'):assert b'noindex,follow' in payload[p]
        for p in NEW:
            parent,name=p.rsplit('/',1) if '/' in p else ('.',p)
            assert name not in names(ftp,parent),'destination collision '+p
        for p in OLD:
            before=get(ftp,p)
            expected=subprocess.check_output(['git','show',BASE+':'+p],cwd=ROOT)
            assert before==expected,'changed live baseline '+p
            backup(p,before)
        print('PREFLIGHT_OK',flush=True)
        # Publish new dependencies before updating config and existing first point.
        for p in NEW+OLD:
            if p in OLD:assert get(ftp,p)==subprocess.check_output(['git','show',BASE+':'+p],cwd=ROOT)
            put(ftp,p,payload[p])
        for p,data in payload.items():verify(p,data)
        print('FOUR_SPOTS_PUBLISHED',flush=True)
    elif sys.argv[1]=='home':
        p='index.html';before=get(ftp,p);after=nav.patch(before)
        assert nav.patch(after)==after
        if after!=before:
            backup(p,before)
            assert get(ftp,p)==before,'home changed since backup'
            put(ftp,p,after)
        verify(p,after)
        print('HOME_NAV_ONLY_PUBLISHED',flush=True)
    else:raise ValueError('invalid mode')
