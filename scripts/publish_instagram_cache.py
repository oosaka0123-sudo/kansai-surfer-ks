"""Manual, scoped publisher for an authorized Instagram collection only."""
import datetime as dt
import ftplib
import io
import json
import os
import re
import ssl
import sys
import time
from urllib.request import Request, build_opener
from instagram_latest import ACCOUNT, POST, Failure, require, timestamp, collect, api_get, NoRedirect

ROOT="/kansai/data"
NAME="ks-instagram-latest.json"
URL="https://kansai.rss7.net/data/"+NAME
LIMIT=205000

def encode(result):
    require(set(result)=={"webp","account","permalink","published_at","checked_at"} and result["account"]==ACCOUNT,"Unexpected cache shape")
    require(isinstance(result["permalink"],str) and POST.fullmatch(result["permalink"]),"Unexpected cache permalink")
    require(re.fullmatch(r"UklGR[A-Za-z0-9+/=]{20,199995}", result["webp"]), "Invalid preview")
    checked=timestamp(result["checked_at"])
    published=timestamp(result["published_at"])
    now=dt.datetime.now(dt.timezone.utc)
    require(published<=checked<=now and now-checked<dt.timedelta(minutes=5),"Cache not freshly verified")
    return (json.dumps(result,ensure_ascii=True,separators=(",",":"))+"\n").encode("ascii")

def read_file(ftp,name):
    out=io.BytesIO()
    def add(part):
        require(out.tell()+len(part)<=LIMIT,"Cache size exceeds bound")
        out.write(part)
    ftp.retrbinary("RETR "+name,add)
    return out.getvalue()

def snapshot(ftp):
    entries=dict(ftp.mlsd())
    if NAME not in entries:return None
    require(entries[NAME].get("type")=="file","Unexpected cache object")
    data=read_file(ftp,NAME)
    try:
        obj=json.loads(data)
    except Exception:
        raise Failure("Existing cache is not valid JSON; refusing overwrite") from None
    require(isinstance(obj,dict) and obj.get("account")==ACCOUNT and set(obj)-{"webp"}=={"account","permalink","published_at","checked_at"},"Unexpected existing cache; refusing overwrite")
    return data

def replace(ftp,expected,data,stage):
    require(re.fullmatch(r"\.ks-ig-[0-9]+-[0-9]+(?:-rollback)?\.tmp",stage),"Invalid stage name")
    require(snapshot(ftp)==expected,"Concurrent cache change")
    require(stage not in dict(ftp.mlsd()),"Staging file already exists")
    try:
        ftp.storbinary("STOR "+stage,io.BytesIO(data))
        require(read_file(ftp,stage)==data,"Staging readback mismatch")
        require(snapshot(ftp)==expected,"Concurrent cache change during staging")
        ftp.rename(stage,NAME)
    finally:
        if stage in dict(ftp.mlsd()):ftp.delete(stage)

def connect():
    ftp=ftplib.FTP_TLS(context=ssl.create_default_context(),timeout=25,encoding="utf-8")
    ftp.connect("ftp.lolipop.jp",21)
    ftp.login(os.environ["KS_FTP_USER"],os.environ["KS_FTP_PASSWORD"])
    ftp.prot_p();ftp.cwd(ROOT)
    require(ftp.pwd().rstrip("/")==ROOT,"Wrong FTPS directory")
    return ftp

def verify_public(data):
    opener=build_opener(NoRedirect)
    for _ in range(3):
        try:
            req=Request(URL+"?verify="+str(time.time_ns()),headers={"Cache-Control":"no-cache","Accept":"application/json"})
            with opener.open(req,timeout=15) as response:
                if response.status==200 and response.headers.get_content_type()=="application/json" and response.read(LIMIT+1)==data:
                    return
        except Exception:
            pass
        time.sleep(2)
    raise Failure("HTTPS cache not verified; inspect server routing")

def main():
    require(len(sys.argv)==2 and sys.argv[1] in ("check","publish"),"Use check or publish")
    result=collect(api_get(os.getenv("KS_INSTAGRAM_ACCESS_TOKEN"),os.getenv("KS_INSTAGRAM_API_VERSION")),lambda:dt.datetime.now(dt.timezone.utc))
    data=encode(result)
    if sys.argv[1]=="check":
        print("PASS: authenticated account and latest post collected; no production write")
        return
    stage=".ks-ig-"+os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]+".tmp"
    with connect() as ftp:
        previous=snapshot(ftp)
        if previous:
            old=json.loads(previous)
            require(timestamp(old["published_at"])<=timestamp(result["published_at"]), "Refusing older post")
            if old.get("webp")==result["webp"] and old["permalink"]==result["permalink"]:
                print("Verified unchanged Instagram post")
                return
        try:
            replace(ftp,previous,data,stage)
            require(snapshot(ftp)==data,"Production cache readback mismatch")
            verify_public(data)
        except Exception:
            # Never blindly restore a concurrent change. For a first-ever valid cache,
            # preserve the freshly verified public data if HTTP routing fails; report failure.
            if previous is not None:
                with connect() as rescue:
                    if snapshot(rescue)==data:
                        replace(rescue,data,previous,stage[:-4]+"-rollback.tmp")
                        require(snapshot(rescue)==previous,"Rollback readback mismatch")
            raise
    print("PASS: only Instagram JSON updated; FTPS and HTTPS verified")
if __name__=="__main__":
    try:main()
    except Failure as exc:sys.exit(str(exc))
    except Exception:sys.exit("Instagram cache operation failed; inspect credential, transport and server configuration without logging secrets")
