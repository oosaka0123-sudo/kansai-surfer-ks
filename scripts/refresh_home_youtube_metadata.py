"""Fetch public channel metadata only; publish exactly one cache file."""
import hashlib,io,json,os,re,ssl,sys,time,uuid
from contextlib import contextmanager
from datetime import datetime,timezone
from ftplib import FTP_TLS
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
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

def safe_error(exc):
    """Never log raw exception strings, response bodies or credentials."""
    if isinstance(exc,HTTPError):
        return "HTTP "+str(exc.code)
    if isinstance(exc,URLError):
        return "TLS error" if isinstance(exc.reason,ssl.SSLError) else "Network error"
    if isinstance(exc,ssl.SSLError):
        return "TLS error"
    if isinstance(exc,TimeoutError):
        return "Timeout"
    if isinstance(exc,E.ParseError):
        return "Invalid XML"
    if isinstance(exc,ValueError):
        return "Validation error"
    return "Operation error"


@contextmanager
def phase(name):
    print("Phase:",name,"start",flush=True)
    try:
        yield
    except Exception as exc:
        print("Phase:",name,"failed:",safe_error(exc),flush=True)
        raise
    print("Phase:",name,"ok",flush=True)


def fetch_feed(opener=urlopen,sleep=time.sleep):
    """Retry only safe transient read failures; never retry writes or permanent denial."""
    for attempt in range(3):
        wait=(3,9)[min(attempt,1)]
        try:
            with opener(Request(FEED,headers={"User-Agent":"KansaiSurferKS/1.0"}),timeout=15) as r:
                require(r.status==200,"Feed unavailable")
                return r.read(250001)
        except (HTTPError,URLError,TimeoutError) as exc:
            if isinstance(exc,HTTPError):
                retry=exc.code in (408,429,500,502,503,504)
                header=exc.headers.get("Retry-After") if exc.headers else None
                if header:
                    # Respect delay guidance; don't wait indefinitely inside the job.
                    if not header.isdigit() or int(header)>30:
                        retry=False
                    else:wait=max(wait,int(header))
            elif isinstance(exc,URLError):
                retry=not isinstance(exc.reason,ssl.SSLError)
            else:retry=True
            if not retry or attempt==2:
                raise
            print("RSS read retry",attempt+1,"after",safe_error(exc),flush=True)
            sleep(wait)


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
    with phase("RSS fetch"):
        raw=fetch_feed()
    with phase("Atom validation"):
        data=parse(raw,datetime.now(timezone.utc))
    with phase("Mode and configuration"):
        mode=os.environ["MODE"];require(mode in ("preflight","publish"),"Invalid mode")
        require(os.environ.get("FTP_USERNAME") and os.environ.get("FTP_PASSWORD"),"Missing credentials")
    with FTP_TLS(context=ssl.create_default_context(),timeout=25) as ftp:
        with phase("FTPS connect and scope"):
            ftp.connect("ftp.lolipop.jp");ftp.login(os.environ["FTP_USERNAME"],os.environ["FTP_PASSWORD"]);ftp.prot_p();ftp.cwd(DIR)
            require(ftp.pwd().rstrip("/")==DIR,"Scope mismatch")
        with phase("Existing cache baseline"):
            before=current(ftp);require(public()==before,"FTPS/HTTP baseline mismatch")
            if before is not None:
                prior=json.loads(before);require(prior.get("schema")=="ks-youtube-latest-v1" and prior.get("channel_id")==CHANNEL,"Unexpected existing cache")
        print("Scope:",DIR+"/"+NAME,"mode:",mode)
        if mode=="preflight":return
        stage=".ks-youtube-"+uuid.uuid4().hex+".tmp"
        try:
            with phase("Stage and concurrent-edit check"):
                ftp.storbinary("STOR "+stage,io.BytesIO(data))
                require(get(ftp,stage)==data and current(ftp)==before,"Stage or concurrent edit")
            with phase("Atomic cache rename"):
                ftp.rename(stage,NAME)
        except Exception:
            try:ftp.delete(stage)
            except Exception:print("Staging cleanup unverified; inspect state",flush=True)
            raise
        with phase("FTPS and HTTPS readback"):
            require(get(ftp,NAME)==data and public()==data,"Readback mismatch")
        print("Verified only metadata cache:",hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    try:run()
    except Exception as exc:
        sys.exit("YouTube metadata refresh failed: "+safe_error(exc)+". Inspect phase above; no write retry.")
