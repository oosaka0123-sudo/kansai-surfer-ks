"""Read-only Graph SUAT API collector. Never logs response bodies or tokens."""
import datetime as dt
import json
import os
import re
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from pathlib import Path

ACCOUNT = "kansaisurfer.ks"
POST = re.compile(r"https://(?:www\.)?instagram\.com/(p|reel)/([A-Za-z0-9_-]{5,32})/?")
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:?\d{2})")
TARGET = "17841436359576405"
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
def preview(url):
    from urllib.parse import urlsplit
    from PIL import Image, ImageOps
    import base64, io
    try:
        parsed = urlsplit(url)
        require(parsed.scheme == "https" and parsed.hostname.endswith((".cdninstagram.com", ".fbcdn.net"))
                and not parsed.username and parsed.port in (None,443), "Invalid CDN")
        # Separate opener: never forward Graph credentials to a media host.
        with build_opener(NoRedirect).open(url, timeout=15) as response:
            raw = response.read(12000001)
        require(len(raw)<=12000000, "Oversize image")
        with Image.open(io.BytesIO(raw), formats=("JPEG","WEBP","PNG")) as photo:
            require(photo.width*photo.height<=24000000, "Oversize dimensions")
            photo.thumbnail((800,960))
            image = ImageOps.exif_transpose(photo).convert("RGB")
            image.info.clear()
            for quality in (80,65,48):
                out = io.BytesIO()
                image.save(out,"WEBP",quality=quality)
                if out.tell()<=150000:
                    return base64.b64encode(out.getvalue()).decode("ascii")
    except Exception:
        raise Failure("Instagram thumbnail unavailable") from None
    raise Failure("Thumbnail too large")

def collect(get,clock,render=preview):
    assigned=get("me/assigned_instagram_accounts", {}).get("data")
    require(isinstance(assigned,list) and any(isinstance(a,dict) and str(a.get("id"))==TARGET for a in assigned),
            "Instagram account not assigned")
    profile=get(TARGET,{"fields":"id,username"})
    require(str(profile.get("id"))==TARGET and profile.get("username")==ACCOUNT,"Instagram account mismatch")
    fields="id,permalink,timestamp,media_type,media_product_type,media_url,thumbnail_url"
    rows=get(TARGET+"/media",{"fields":fields,"limit":"5"}).get("data")
    result=select(rows,clock())
    row=max(rows,key=lambda r:timestamp(r["timestamp"]))
    kind=row.get("media_type")
    require(kind in ("IMAGE","VIDEO","CAROUSEL_ALBUM"),"Unexpected media")
    require(row.get("media_product_type") in ("FEED","REELS"),"Unexpected product")
    if kind=="CAROUSEL_ALBUM":
        ident=str(row.get("id",""))
        require(re.fullmatch(r"[0-9]{1,32}",ident),"Invalid carousel")
        children=get(ident+"/children",{"fields":"media_type,media_url,thumbnail_url","limit":"1"}).get("data")
        require(isinstance(children,list) and children and isinstance(children[0],dict),"Missing cover")
        row=children[0]
    require(row.get("media_type") in ("IMAGE","VIDEO"),"Invalid cover")
    url=row.get("thumbnail_url" if row["media_type"]=="VIDEO" else "media_url")
    require(isinstance(url,str) and url,"Missing thumbnail")
    result["webp"]=render(url)
    return result

def api_get(token,version):
    require(token and re.fullmatch(r"v\d{1,2}\.\d",version or ""),"Instagram access token/API version missing")
    token=token.strip()
    require(len(token)>40 and not any(c.isspace() for c in token)
            and not token.startswith(("http:", "https:", "KS_INSTAGRAM_", "access_token=")),
            "Check Secret format: expected the raw access token")
    opener=build_opener(NoRedirect)
    def get(path,params):
        require(path in ("me/assigned_instagram_accounts",TARGET,TARGET+"/media") or re.fullmatch(r"[0-9]{1,32}/children",path),"Invalid API path")
        # Never follow upstream next URLs or send credentials to another host.
        url="https://graph.facebook.com/"+version+"/"+path+"?"+urlencode(params)
        req=Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
        try:
            with opener.open(req,timeout=15) as res:
                raw=res.read(2_000_001)
            require(len(raw)<=2_000_000,"Oversize API response")
            out=json.loads(raw)
        except HTTPError as error:
            stage=path.split("/")[-1] if "/" in path else "profile"
            try:
                details=json.loads(error.read(65536))["error"]
                code=int(details.get("code",0))
                sub=int(details.get("error_subcode",0))
            except Exception:
                code=sub=0
            raise Failure(f"Graph API {stage} HTTP {error.code}, code {code}, subcode {sub}") from None
        except Failure:
            raise
        except Exception:
            raise Failure("Instagram API request failed; check authorized token and API version") from None
        require(isinstance(out,dict) and "error" not in out,"Instagram API returned an error")
        return out
    return get
def main():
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
