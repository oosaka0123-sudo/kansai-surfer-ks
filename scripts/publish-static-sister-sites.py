"""Manually patch audited static files in /kansai only. No broad traversal or artifacts."""
import io,json,os,re,runpy,sys,time
from pathlib import Path
from patch_static_sister_sites import ALL,GROUPS,patch
ops=runpy.run_path(str(Path(__file__).with_name("publish-home-forecast-slots.py")))
need,public,read_file,connect,digest=(ops[k] for k in ("need","public","read_file","connect","digest"))
MANIFEST=Path(__file__).resolve().parents[1]/"docs/static-sister-sites-reviewed.json"

def targets(group):
    need(group in (*GROUPS,"all"),"Unknown group")
    rows=json.loads(MANIFEST.read_text())
    need(len(rows)==len(ALL) and {r["path"]:r["group"] for r in rows}==ALL,"Manifest not exact allowlist")
    for r in rows:
        need(re.fullmatch(r"[a-f0-9]{64}",r["sha256"]),"Missing reviewed hash")
    return [r for r in rows if group=="all" or r["group"]==group]

def web_matches(path,blob):
    routes=["/"+path]
    if path.endswith("/index.html"):
        routes.append("/"+path[:-10])
    return all(public(u)==blob for u in routes)

def verify_web(path,blob):
    for _ in range(4):
        if web_matches(path,blob):
            return True
        time.sleep(2)
    return False

def replace(ftp,path,expected,blob,stage):
    need(path in ALL,"Path not allowlisted")
    parent,_,name=path.rpartition("/")
    staged=(parent+"/" if parent else "")+stage
    need(stage not in dict(ftp.mlsd(parent or ".")),"Staging collision")
    need(read_file(ftp,path)==expected,"Remote changed")
    try:
        ftp.storbinary("STOR "+staged,io.BytesIO(blob))
        need(read_file(ftp,staged)==blob,"Staging mismatch")
        need(read_file(ftp,path)==expected,"Remote changed during staging")
        ftp.rename(staged,path)
    finally:
        if stage in dict(ftp.mlsd(parent or ".")):
            ftp.delete(staged)

def main():
    group=os.environ["FOOTER_GROUP"]
    mode=sys.argv[1]
    need(mode in ("preflight","publish"),"Invalid mode")
    rows=targets(group)
    run=os.environ["GITHUB_RUN_ID"]; attempt=os.environ["GITHUB_RUN_ATTEMPT"]
    need(re.fullmatch(r"\d{1,20}",run) and attempt=="1","Invalid run identity")
    prepared=[]
    with connect() as ftp:
        for row in rows:
            path=row["path"]
            before=read_file(ftp,path)
            need(digest(before)==row["sha256"],"Reviewed baseline changed: "+path)
            need(web_matches(path,before),"FTPS/HTTPS mismatch: "+path)
            after=patch(before)
            need(len(after)<=ops["LIMIT"] and after!=before,"Unexpected candidate: "+path)
            prepared.append((path,before,after))
            print("PRECHECK",path,digest(after),flush=True)
    if mode=="preflight":
        print("PREFLIGHT OK",len(prepared));return
    attempted=[]
    try:
        with connect() as ftp:
            for i,(path,before,after) in enumerate(prepared):
                need(web_matches(path,before),"Live page changed before write: "+path)
                stage=f".ks-sister-{run}-{i}.tmp"
                attempted.append((path,before,after,stage))
                replace(ftp,path,before,after,stage)
                need(read_file(ftp,path)==after,"FTPS verification failed: "+path)
                need(verify_web(path,after),"HTTPS verification failed: "+path)
                print("VERIFIED",path,flush=True)
    except BaseException:
        for path,before,after,stage in reversed(attempted):
            try:
                with connect() as ftp:
                    current=read_file(ftp,path)
                    if current==after:
                        replace(ftp,path,after,before,stage+".rollback")
                        need(read_file(ftp,path)==before and verify_web(path,before),"Rollback verification failed")
                        print("RESTORED",path,flush=True)
                    elif current!=before:
                        print("CONCURRENT CHANGE; NOT RESTORED",path,flush=True)
            except Exception:
                print("ROLLBACK UNVERIFIED",path,flush=True)
        raise
    print("PUBLISHED",len(prepared),"static pages only")

if __name__=="__main__":main()
