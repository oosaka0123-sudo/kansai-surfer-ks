"""Fetch public channel metadata only; publish exactly one cache file."""
import hashlib,io,json,os,re,ssl,sys,uuid
from datetime import datetime,timezone
from ftplib import FTP_TLS
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import xml.etree.ElementTree as E

CHANNEL="UCr3isu_iYJLLWLuZjKGLE7w"
FEED="https://www.youtube.com/feeds/videos.xml?channel_id="+CHANNEL
DIR="/kansai/data"
NAME="ks-youtube-latest.json"
URL="https://kansai.rss7.net/data/"+NAME
NS={"a":"http://www.w3.org/2005/Atom","yt":"http://www.youtube.com/xml/schemas/2015"}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def parse(raw,now):
    require(len(raw)<250000 and b"<!DOCTYPE" not in raw.upper(),"Unexpected feed")
    root=E.fromstring(raw)
    require(root.tag=="{"+NS["a"]+"}feed","Not Atom")
    entries=[]
    for e in root.findall("a:entry",NS):
        vid=e.findtext("yt:videoId",namespaces=NS)
        channel=e.findtext("yt:channelId",namespaces=NS)
        date=datetime.fromisoformat(e.findtext("a:published",namespaces=NS).replace("Z","+00:00"))
        require(channel==CHANNEL and re.fullmatch(r"[A-Za-z0-9_-]{11}",vid or "") and date.tzinfo and date<=now,"Invalid entry")
        entries.append((date,vid))
    require(entries,"No public entries")
    published,vid=max(entries)
    return (json.dumps({"schema":"ks-youtube-latest-v1","channel_id":CHANNEL,"video_id":vid,"published_at":published.astimezone(timezone.utc).isoformat(),"acquired_at":now.isoformat()},separators=(",",":"))+"\n").encode()

def public():
    try:
        with urlopen(URL+"?v="+uuid.uuid4().hex,timeout=20) as r:return r.read(4096)
    except HTTPError as e:
        if e.code in (404,500):return None
        raise

def get(ftp,name):
    b=io.BytesIO();ftp.retrbinary("RETR "+name,b.write);return b.getvalue()

def current(ftp):
    names={x.rstrip("/").split("/")[-1] for x in ftp.nlst()}
    return get(ftp,NAME) if NAME in names else None

def run():
    # All metadata is parsed before connection; failures leave old cache untouched.
    with urlopen(Request(FEED,headers={"User-Agent":"KansaiSurferKS/1.0"}),timeout=20) as r:
        require(r.status==200,"Feed unavailable");raw=r.read(250001)
    data=parse(raw,datetime.now(timezone.utc))
    mode=os.environ["MODE"];require(mode in ("preflight","publish"),"Invalid mode")
    require(os.environ.get("FTP_USERNAME") and os.environ.get("FTP_PASSWORD"),"Missing credentials")
    with FTP_TLS(context=ssl.create_default_context(),timeout=25) as ftp:
        ftp.connect("ftp.lolipop.jp");ftp.login(os.environ["FTP_USERNAME"],os.environ["FTP_PASSWORD"]);ftp.prot_p();ftp.cwd(DIR)
        require(ftp.pwd().rstrip("/")==DIR,"Scope mismatch")
        before=current(ftp);require(public()==before,"FTPS/HTTP baseline mismatch")
        if before is not None:
            prior=json.loads(before);require(prior.get("schema")=="ks-youtube-latest-v1" and prior.get("channel_id")==CHANNEL,"Unexpected existing cache")
        print("Scope:",DIR+"/"+NAME,"mode:",mode)
        if mode=="preflight":return
        stage=".ks-youtube-"+uuid.uuid4().hex+".tmp"
        try:
            ftp.storbinary("STOR "+stage,io.BytesIO(data))
            require(get(ftp,stage)==data and current(ftp)==before,"Stage or concurrent edit")
            ftp.rename(stage,NAME)
        except Exception:
            try:ftp.delete(stage)
            except Exception:pass
            raise
        require(get(ftp,NAME)==data and public()==data,"Readback mismatch")
        print("Verified only metadata cache:",hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    try:run()
    except Exception:sys.exit("YouTube metadata acquisition/publication failed; no retry.")
