"""Release only Kansai's public blog index and its two share assets."""
import ftplib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

HERE = Path(__file__).resolve().parent
HOME = "https://kansai.rss7.net/blog/"
INDEX = "index.php"
ASSETS = {"ks-blog-share-v1.css": "text/css", "ks-blog-share-v1.js": "javascript"}
NAMES = {INDEX} | set(ASSETS)
PHP_COMPARE = r'''function code($path) {
  return array_values(array_filter(token_get_all(file_get_contents($path)),
    static fn($x) => !is_array($x) || $x[0] !== T_INLINE_HTML));
}
exit(array_map(static fn($t)=>is_array($t)?[$t[0],$t[1]]:$t,code($argv[1]))
    ===array_map(static fn($t)=>is_array($t)?[$t[0],$t[1]]:$t,code($argv[2]))?0:1);'''
OLD_TITLE = '<title>関西サーファー ブログ | 波報 NAMI REPORT</title>'.encode()
NEW_TITLE = '<title>関西サーファーのブログ・ニュース | 関西サーファーKS</title>'.encode()
SHARE_LINKS = ['ブログを共有'.encode(), 'リンクをコピー'.encode()]
POSTS = re.compile(br'''href=["'](posts/[^"'<>]+\.php)["']''', re.I)

def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)

def digest(buf):
    return hashlib.sha256(buf).hexdigest()

def public(name, may_be_missing=False):
    check(name in NAMES, "Unexpected public path")
    url = HOME+name+"?ksblogrelease="+str(time.time_ns())
    req = Request(url, headers={"Cache-Control":"no-cache","Accept-Encoding":"identity",
                                "User-Agent":"KansaiSurferBlogVerification/1.0"})
    try:
        with urlopen(req,timeout=20) as r:
            content = r.read(2_000_001)
            check(r.geturl()==url and r.status==200 and 0<len(content)<=2_000_000,"Unexpected HTML or asset")
            expected = "text/html" if name==INDEX else ASSETS[name]
            check(expected in r.headers.get_content_type(),"Unexpected MIME for "+name)
            return content
    except HTTPError as err:
        if may_be_missing and name in ASSETS and err.code in {403,404,410,500}:
            return None
        raise

def connect():
    check(os.environ.get("KS_BLOG_DOMAIN")=="kansai.rss7.net","Unexpected release domain")
    ftp=ftplib.FTP_TLS(context=ssl.create_default_context(),timeout=30)
    ftp.connect("ftp.lolipop.jp",21)
    ftp.login(os.environ["FTP_USER"],os.environ["FTP_PASS"])
    ftp.prot_p()
    ftp.cwd("/kansai/blog")
    check(ftp.pwd().rstrip("/")=="/kansai/blog","Unexpected FTPS directory")
    return ftp

def listing(ftp):
    check(ftp.pwd().rstrip("/")=="/kansai/blog","Unexpected FTPS directory")
    return dict(ftp.mlsd())

def raw_read(ftp,name):
    check(name in NAMES or re.fullmatch(r"\.ks-blog-share-[a-f0-9]{32}\.stage(?:\.php)?",name), "Unexpected FTPS name")
    check(ftp.pwd().rstrip("/")=="/kansai/blog","Unexpected FTPS path")
    buf=io.BytesIO()
    ftp.retrbinary("RETR "+name,buf.write)
    value=buf.getvalue()
    check(0<len(value)<=2_000_000,"Oversized FTP file: "+name)
    return value

def find(ftp,name):
    check(name in NAMES,"Unexpected checked path")
    entry=listing(ftp).get(name)
    if entry is None:
        return None
    check(entry.get("type")=="file","Non-file conflict: "+name)
    return raw_read(ftp,name)

def write(ftp,name,before,after):
    check(name in NAMES and find(ftp,name)==before,"Concurrent FTPS change: "+name)
    stage=".ks-blog-share-"+uuid.uuid4().hex+".stage"+(".php" if name==INDEX else "")
    check(stage not in listing(ftp),"Staging conflict")
    try:
        ftp.storbinary("STOR "+stage,io.BytesIO(after))
        check(raw_read(ftp,stage)==after,"Upload stage mismatch: "+name)
        check(find(ftp,name)==before,"Concurrent change before rename: "+name)
        ftp.rename(stage,name)
        check(raw_read(ftp,name)==after,"Write verification failed: "+name)
    finally:
        if stage in listing(ftp):
            ftp.delete(stage)

def token_check(old, new):
    subprocess.run(["php","-l",str(new)],check=True)
    subprocess.run(["php","-r",PHP_COMPARE,str(old),str(new)],check=True)
def patch(source,tmp,mode="html"):
    orig=tmp/"original.php"
    dst=tmp/"candidate.php"
    orig.write_bytes(source)
    subprocess.run(["php",str(HERE/"patch.php"),str(orig),str(dst),mode],check=True)
    if mode=="source":
        recovered=tmp/"recovered.php"
        subprocess.run(["php",str(HERE/"patch.php"),str(dst),str(recovered),"undo"],check=True)
        check(recovered.read_bytes()==orig.read_bytes(),"Original index changed outside the isolated startup handler")
        token_check(orig,recovered)
        subprocess.run(["php","-l",str(dst)],check=True)
    else:
        token_check(orig,dst)
    updated=dst.read_bytes()
    check(updated!=source and updated.count(b"ks-blog-seo-share-v1")==1,"Unexpected candidate")
    return updated

def verify(before, after):
    check(after.count(NEW_TITLE)==1 and after.count((HOME+INDEX).encode())>=3 and
          after.count(b'rel="canonical"')==1 and all(x in after for x in SHARE_LINKS) and
          b'/blog/ks-blog-share-v1.js' in after and b'/blog/ks-blog-share-v1.css' in after,
          "Live SEO / share contract mismatch")
    check(POSTS.findall(before)==POSTS.findall(after),"Article links changed while deploying")
    for literal in (b'catMenu',b'blog-card',b'mobileMenu',b'nami_common.css',b'ks-scroll-motion'):
        if literal in before:
            check(before.count(literal)==after.count(literal),"Existing UI marker changed")
    check(not re.search(br'<meta\b[^>]+(?:noindex|nofollow)',after,re.I),"Unexpected indexing restrictions")

def run(mode):
    if mode=="test":
        subprocess.run(["php","-l",str(HERE/"patch.php")],check=True)
        subprocess.run(["node","--check",str(HERE/"ks-blog-share-v1.js")],check=True)
        sample = ('<!doctype html><html><head><meta charset="utf-8"><title>関西サーファー ブログ | 波報 NAMI REPORT</title></head><body>'
                  '<?php $keep = "x"; ?>'
                  '<section class="blog-hero"><p class="blog-lead">週末波予想、ローカルニュース、ポイントガイド、サーフトリップ、道具レビュー。関西サーファーのための読み物をここに蓄積していきます。</p></section>'
                  '<div id="postGrid" class="blog-grid"><a href="posts/one.php">One</a></div></body></html>').encode()
        with tempfile.TemporaryDirectory() as d:
            candidate=patch(sample,Path(d))
            verify(sample,candidate)
            tmp=Path(d)
            rendered=sample.replace(b'<?php $keep = "x"; ?>',b"")
            wrapped=b'<?php if(false) require_once __DIR__ . "/common.php"; echo base64_decode("' + __import__("base64").b64encode(rendered) + b'");'
            patch(wrapped,tmp,"source")
            emitted=subprocess.check_output(["php",str(tmp/"candidate.php")])
            verify(rendered,emitted)
        print("PASS: blog index only, exact original PHP tokens, share JS, existing post links preserved.",flush=True)
        return
    check(mode in {"preflight","publish"},"Unknown mode")
    with tempfile.TemporaryDirectory() as d, connect() as ftp:
        original=find(ftp,INDEX)
        check(original is not None,"Blog PHP source missing")
        sha=digest(original)
        page=public(INDEX)
        check(OLD_TITLE in page and b'ks-blog-seo-share-v1' not in page and len(POSTS.findall(page))>0,"Blog listing changed")
        candidate=patch(original,Path(d),"source")
        # Cross-check real public HTML with the same transformer; no server PHP is executed here.
        rendered=Path(d)/"rendered"; rendered.mkdir()
        verify(page,patch(page,rendered))
        # The original PHP remains private in the workspace; never upload it as an Actions artifact.
        (Path(d)/"original.php").write_bytes(original)
        payload={name:(HERE/name).read_bytes() for name in ASSETS}
        for name in ASSETS:
            check(find(ftp,name) is None and public(name,may_be_missing=True) is None,"Asset collision: "+name)
        print("PREFLIGHT OK source_sha="+sha+" links="+str(len(POSTS.findall(page))),flush=True)
        if mode=="preflight":
            return
        check(os.environ.get("APPROVED_SOURCE_SHA")==sha,"Blog PHP changed since preflight")
        touched=[]
        try:
            for name in sorted(ASSETS):
                touched.append((name,None,payload[name]))
                write(ftp,name,None,payload[name])
                check(public(name)==payload[name],"Public asset mismatch: "+name)
            touched.append((INDEX,original,candidate))
            write(ftp,INDEX,original,candidate)
            verify(page,public(INDEX))
            print("PUBLISH OK: blog index plus 2 assets, unchanged "+str(len(POSTS.findall(page)))+" article links.",flush=True)
        except Exception:
            failed=[]
            rollback=ftp
            try:
                rollback.voidcmd("NOOP")
            except ftplib.all_errors:
                rollback=connect()
            try:
                for name,old,new in reversed(touched):
                    try:
                        current=find(rollback,name)
                        if current==new:
                            if old is None:
                                rollback.delete(name)
                            else:
                                write(rollback,name,new,old)
                        check(find(rollback,name)==old,"Rollback mismatch: "+name)
                    except Exception:
                        failed.append(name)
            finally:
                if rollback is not ftp:
                    rollback.close()
            print("ROLLBACK "+("needs review: "+", ".join(failed) if failed else "verified"),flush=True)
            raise

if __name__=="__main__":
    run(sys.argv[1])
