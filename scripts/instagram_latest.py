"""Read-only Instagram Login API collector. Never logs response bodies or tokens."""
import datetime as dt
import json
import os
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from pathlib import Path

ACCOUNT = "kansaisurfer.ks"
POST = re.compile(r"https://(?:www\.)?instagram\.com/(p|reel)/([A-Za-z0-9_-]{5,32})/?")
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:?\d{2})")
MAX_PAGES = 40
class Failure(Exception):
    pass
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
def require(ok,msg):
    if not ok:
        raise Failure(msg)
def timestamp(s):
    require(isinstance(s,str) and ISO.fullmatch(s),"Invalid media timestamp")
    try:
        return dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(dt.timezone.utc)
    except ValueError:
        raise Failure("Invalid media timestamp") from None
def iso(t):
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def select(rows,now):
    require(isinstance(rows,list) and rows,"No eligible media")
    items={}
    for row in rows:
        require(isinstance(row,dict),"Malformed media")
        p=row.get("permalink")
        m=POST.fullmatch(p) if isinstance(p,str) else None
        require(m is not None,"Invalid media permalink")
        t=timestamp(row.get("timestamp"))
        require(t<=now,"Future media timestamp")
        url="https://www.instagram.com/"+m[1]+"/"+m[2]+"/"
        require(url not in items or items[url]==t,"Inconsistent media timestamp")
        items[url]=t
    latest=max(items.values())
    winners=[p for p,t in items.items() if t==latest]
    require(len(winners)==1,"Ambiguous latest media")
    return {"account":ACCOUNT,"permalink":winners[0],"published_at":iso(latest),"checked_at":iso(now)}
def collect(get,clock):
    profile=get("me",{"fields":"id,username"})
    require(isinstance(profile,dict) and profile.get("username")==ACCOUNT,"Instagram account mismatch")
    ident=str(profile.get("id",""))
    require(re.fullmatch(r"\d{1,32}",ident),"Invalid account id")
    params={"fields":"id,permalink,timestamp","limit":"100"}
    rows=[];seen=set()
    for _ in range(MAX_PAGES):
        page=get(ident+"/media",params)
        require(isinstance(page,dict) and isinstance(page.get("data"),list),"Malformed media page")
        rows.extend(page["data"])
        paging=page.get("paging") or {}
        require(isinstance(paging,dict),"Malformed pagination")
        if not paging.get("next"):
            return select(rows,clock())
        cursor=(paging.get("cursors") or {}).get("after")
        require(isinstance(cursor,str) and 0<len(cursor)<=4096 and cursor not in seen,"Invalid pagination cursor")
        seen.add(cursor);params={**params,"after":cursor}
    raise Failure("Media pagination limit; latest not certified")
def api_get(token,version):
    require(token and re.fullmatch(r"v\d{1,2}\.\d",version or ""),"Instagram access token/API version missing")
    opener=build_opener(NoRedirect)
    def get(path,params):
        require(re.fullmatch(r"me|\d{1,32}/media",path),"Invalid API path")
        # Never follow upstream next URLs or send credentials to another host.
        url="https://graph.instagram.com/"+version+"/"+path+"?"+urlencode(params)
        req=Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
        try:
            with opener.open(req,timeout=15) as res:
                raw=res.read(2_000_001)
            require(len(raw)<=2_000_000,"Oversize API response")
            out=json.loads(raw)
        except Failure:
            raise
        except Exception:
            raise Failure("Instagram API request failed; check authorized token and API version") from None
        require(isinstance(out,dict) and "error" not in out,"Instagram API returned an error")
        return out
    return get
def check_refresh(token,out):
    """Validate a refresh_access_token answer without ever exposing the token."""
    require(isinstance(out,dict) and isinstance(out.get("access_token"),str) and out["access_token"],"Malformed token refresh answer")
    life=out.get("expires_in")
    require(isinstance(life,int) and not isinstance(life,bool) and life>86400,"Token refresh did not extend lifetime")
    require(out["access_token"]==token,"Instagram returned a different token; generate a new token and register it as KS_INSTAGRAM_ACCESS_TOKEN")
    return life//86400
def refresh_token(token):
    """Extend a long-lived Instagram Login token (valid 60 days from refresh)."""
    require(token,"Instagram access token missing")
    req=Request("https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token",headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    try:
        with build_opener(NoRedirect).open(req,timeout=15) as res:
            raw=res.read(100_001)
        require(len(raw)<=100_000,"Oversize API response")
        out=json.loads(raw)
    except Failure:
        raise
    except Exception:
        raise Failure("Instagram token refresh failed; token may be expired or younger than 24 hours") from None
    return check_refresh(token,out)
def main():
    if sys.argv[1:]==["--refresh-token"]:
        days=refresh_token(os.getenv("KS_INSTAGRAM_ACCESS_TOKEN"))
        print("Token lifetime extended; valid for about %d days."%days)
        return
    require(len(sys.argv)==2,"Usage: instagram_latest.py OUTPUT_JSON")
    result=collect(api_get(os.getenv("KS_INSTAGRAM_ACCESS_TOKEN"),os.getenv("KS_INSTAGRAM_API_VERSION")),lambda:dt.datetime.now(dt.timezone.utc))
    p=Path(sys.argv[1]);p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_name(p.name+".tmp")
    with temp.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=True,separators=(",",":"));f.write("\n")
    os.replace(temp,p)
    print("Verified official account; selected one newest post.")
if __name__=="__main__":
    try:
        main()
    except Failure as exc:
        sys.exit(str(exc))
