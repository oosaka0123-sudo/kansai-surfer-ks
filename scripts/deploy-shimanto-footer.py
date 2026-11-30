"""Manual, allowlisted production footer-only insertion. No broad mirror."""
import concurrent.futures as cf
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = "/kansai"
SITE = "https://kansai.rss7.net/"
LEGACY = "isonoura kounohama ikumi komatsu irago shizunami hamadutu takahama hakuto".split()
SPOTS = [("ukibuchi", "大方浮鞭"), ("irino", "入野"), ("futami", "双海"), ("hirano", "平野"), ("oki", "大岐の浜")]
PAGES = ["index.html"] + [x+".html" for x in LEGACY] + [x+".html" for x,_ in SPOTS] + [x+"_guide.html" for x in LEGACY] + ["about.html", "contact.html", "privacy.html", "line/index.html", "gear/index.html", "blog/index.php"]
FOOT = re.compile(rb"<footer\b[^>]*>.*?</footer>", re.I | re.S)
MARK = b'data-ks-shimanto-footer="1"'
ANCHOR = re.compile(rb'(<a href="https://kansai\.rss7\.net/hakuto\.html"[^>]*>.*?</a>[ \t]*\r?\n[ \t]*</div>)(?=[ \t]*\r?\n)', re.S)
def fragment(nl):
    lines = ['','', '  <div class="footer-links" data-ks-shimanto-footer="1" aria-label="高知・四万十エリア">',
             '    <span style="color:var(--teal-pale);font-size:0.7rem;align-self:center;">高知・四万十エリア</span>']
    lines += ['    <a href="'+SITE+x+'.html"><i class="fa-solid fa-water" aria-hidden="true"></i> '+name+'</a>' for x,name in SPOTS]
    lines += ['  </div>']
    return nl.join(x.encode() for x in lines)
def footer(data):
    matches = list(FOOT.finditer(data))
    if len(matches) != 1:
        raise ValueError("expected exactly one footer")
    return matches[0]
def patch(data, php=False):
    m = footer(data)
    f = m.group()
    if php and (b"<?" in f or data.rfind(b"<?", 0, m.start()) > data.rfind(b"?>", 0, m.start())):
        raise ValueError("not a literal PHP footer")
    nl = b"\r\n" if b"\r\n" in f else b"\n"
    block = fragment(nl)
    if MARK in f:
        if f.count(MARK) != 1 or f.count(block) != 1:
            raise ValueError("unexpected existing region block")
        return data
    for x,_ in SPOTS:
        if (x+".html").encode() in f:
            raise ValueError("unexpected existing Shimanto footer link")
    matches = list(ANCHOR.finditer(f))
    if len(matches) != 1 or b'isonoura_guide.html' not in f[matches[0].end():]:
        raise ValueError("standard nine-spot footer/guide anchor not found")
    i = m.start()+matches[0].end()
    out = data[:i]+block+data[i:]
    assert out.replace(block,b"",1)==data
    assert footer(out).group().count(MARK)==1
    return out
def test():
    f = b'<footer><div class="footer-links">\n<a href="https://kansai.rss7.net/hakuto.html">Hakuto</a>\n  </div>\n<div><a href="https://kansai.rss7.net/isonoura_guide.html">Guide</a></div></footer>'
    for b in [b"prefix"+f+b"suffix",b"prefix"+f.replace(b"\n",b"\r\n")+b"suffix"]:
        out=patch(b);assert out!=b and patch(out)==out
        for x,_ in SPOTS:assert footer(out).group().count((x+".html").encode())==1
    for b in [f+f,f.replace(b"hakuto.html",b"wrong.html"),f.replace(b"isonoura_guide.html",b"wrong.html")]:
        try:patch(b)
        except ValueError:continue
        raise AssertionError("invalid source accepted")
    print("footer insertion, idempotency, malformed input, byte preservation passed")
def q(v):
    return '"'+str(v).replace("\\","\\\\").replace('"','\\"').replace("$","\\$").replace("\x60","\\\x60")+'"'
def ftp(cmds):
    u,p = os.environ["FTP_USER"],os.environ["FTP_PASS"]
    assert u and p and not any(c in u+p for c in "\r\n\x00")
    body="\n".join(["set cmd:fail-exit true","set ftp:ssl-force true","set ftp:ssl-protect-data true","set ssl:verify-certificate true","set ftp:passive-mode true","set net:timeout 25","set net:max-retries 2","open -u "+q(u)+","+q(p)+" ftp.lolipop.jp"]+cmds+["bye",""])
    r=subprocess.run(["lftp"],input=body,text=True,capture_output=True)
    if r.returncode:raise RuntimeError("FTPS operation failed (credentials suppressed)")
def http(p):
    r=subprocess.run(["curl","-fsSL","--retry","2","--max-time","35","-H","Cache-Control: no-cache",SITE+p+"?footerqa="+str(time.time_ns())],capture_output=True)
    if r.returncode:raise RuntimeError("HTTPS read failed "+p)
    return r.stdout
def verify_render(p,expected):
    live=http(p)
    if p.endswith(".html"):
        assert live==expected, "live file mismatch "+p
    else:
        assert footer(live).group()==footer(expected).group(), "PHP rendered footer mismatch "+p
def download(directory, pages):
    for p in pages:(directory/p).parent.mkdir(parents=True,exist_ok=True)
    ftp(["get "+q(ROOT+"/"+p)+" -o "+q(directory/p) for p in pages])
def validate_public(directory,pages):
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda p:verify_render(p,(directory/p).read_bytes()),pages))
def main(mode):
    assert os.environ["GITHUB_REF"]=="refs/heads/ops/shimanto-footer-20261130"
    assert os.environ["GITHUB_ACTOR"]=="oosaka0123-sudo"
    work=Path(os.environ["RUNNER_TEMP"])/"shimanto-footer"
    orig,stage,check=work/"backup",work/"stage",work/"check"
    if mode=="prepare":
        download(orig,PAGES)
        validate_public(orig,PAGES)
        for p in PAGES:
            before=(orig/p).read_bytes()
            after=patch(before,p.endswith(".php"))
            (stage/p).parent.mkdir(parents=True,exist_ok=True)
            (stage/p).write_bytes(after)
            if p.endswith(".php"):
                assert subprocess.run(["php","-l",str(stage/p)],capture_output=True).returncode==0,"PHP lint failed"
            print("PATCH_VERIFIED",p,flush=True)
        print("PREPARED",len(PAGES),flush=True)
    elif mode=="publish":
        # Confirm the live baseline and all staged bytes again before any write.
        download(check,PAGES)
        for p in PAGES:
            assert (check/p).read_bytes()==(orig/p).read_bytes(),"concurrent change "+p
            assert (stage/p).read_bytes()==patch((orig/p).read_bytes(),p.endswith(".php"))
        validate_public(orig,PAGES)
        changed=[p for p in PAGES if (stage/p).read_bytes()!=(orig/p).read_bytes()]
        attempted=[]
        try:
            for p in changed:
                attempted.append(p)
                ftp(["put "+q(stage/p)+" -o "+q(ROOT+"/"+p)])
                print("UPLOADED",p,flush=True)
            validate_public(stage,PAGES)
            download(check,PAGES)
            for p in PAGES:
                assert (check/p).read_bytes()==(stage/p).read_bytes(),"FTP verify "+p
            print("FOOTER_RELEASE_VERIFIED",len(PAGES),"changed",len(changed),flush=True)
        except Exception:
            if attempted:
                ftp(["put "+q(orig/p)+" -o "+q(ROOT+"/"+p) for p in reversed(attempted)])
                validate_public(orig,attempted)
                print("ROLLBACK_VERIFIED",len(attempted),flush=True)
            raise
    else:raise ValueError(mode)
if __name__=="__main__":
    if sys.argv[1]=="test":test()
    else:main(sys.argv[1])
