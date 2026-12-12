"""Guarded one-file release of Kansai homepage Instagram. No other remote path is writable."""
import ftplib
import hashlib
import io
import os
import re
import ssl
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = "/kansai"
HOME = "index.html"
HTTPS = "https://kansai.rss7.net"
LIMIT = 3_000_000
WORK = Path(os.environ["RUNNER_TEMP"]) / "ks-home-instagram"
SSL = ssl.create_default_context()

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def public(path):
    for _ in range(3):
        dest = HTTPS + path + "?ks-slot-release=" + str(time.time_ns())
        try:
            with urlopen(Request(dest, headers={"Cache-Control": "no-cache"}), timeout=15, context=SSL) as response:
                need(response.geturl() == dest and response.status == 200, "Unexpected live URL")
                need(response.headers.get_content_type() == "text/html", "Unexpected content type")
                data = response.read(LIMIT + 1)
                need(0 < len(data) <= LIMIT, "Unexpected live page size")
                return data
        except (OSError, TimeoutError):
            time.sleep(2)
    raise RuntimeError("Could not read live homepage")

def read_file(ftp, name):
    data = io.BytesIO()
    def collect(chunk):
        need(data.tell() + len(chunk) <= LIMIT, "Unexpected FTPS file size")
        data.write(chunk)
    ftp.retrbinary("RETR " + name, collect)
    return data.getvalue()

def connect():
    ftp = ftplib.FTP_TLS(context=SSL, timeout=25, encoding="utf-8")
    ftp.connect("ftp.lolipop.jp", 21)
    ftp.login(os.environ["KS_FTP_USER"], os.environ["KS_FTP_PASSWORD"])
    ftp.prot_p()
    ftp.cwd(ROOT)
    need(ftp.pwd().rstrip("/") == ROOT, "Wrong FTPS directory")
    return ftp

def stage_id():
    number = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    need(re.fullmatch(r"\d{1,20}", number) and re.fullmatch(r"\d{1,6}", attempt), "Invalid run identity")
    return f".ks-home-instagram-{number}-{attempt}.tmp"

def replace(ftp, expected, content, stage):
    need(read_file(ftp, HOME) == expected, "Remote homepage changed; refusing overwrite")
    # Existing staged files are never touched. Promotion is a rename in the same directory.
    need(stage not in dict(ftp.mlsd()), "Unexpected pre-existing staging file")
    try:
        ftp.storbinary("STOR " + stage, io.BytesIO(content))
        need(read_file(ftp, stage) == content, "Staged upload differs")
        need(read_file(ftp, HOME) == expected, "Remote homepage changed during staging")
        ftp.rename(stage, HOME)
    finally:
        # Delete only this run's exact private staging file, never a public file.
        if stage in dict(ftp.mlsd()):
            ftp.delete(stage)

def validate(original, updated):
    marker = b"<!-- ============ LATEST INSTAGRAM ============ -->"
    end = b"<!-- ============ LATEST ARTICLES ============ -->"
    need(len(updated) <= LIMIT, "Candidate exceeds limit")
    need(original.count(marker) <= 1 and updated.count(marker) == 1, "Unexpected Instagram section count")
    need(original.count(end) == updated.count(end) == 1, "Unexpected article marker count")
    start = updated.index(marker)
    stop = updated.index(end, start)
    section = updated[start:stop]
    if marker in original:
        old = "src=\"https://www.instagram.com/p/Dgqm3JmHwat/embed/\" title=\"関西サーファー公式Instagramの投稿\"\n      width=\"540\" height=\"660\" loading=\"lazy\" style=\"display:block;width:100%;height:clamp(580px,calc(112.5vw + 220px),900px);".encode("utf-8")
        new = "src=\"https://www.instagram.com/kansaisurfer.ks/embed/\" title=\"関西サーファー公式Instagramの最新投稿\"\n      width=\"540\" height=\"440\" loading=\"lazy\" style=\"display:block;width:100%;height:clamp(400px,calc(75vw + 150px),600px);".encode("utf-8")
        if b"\r\n" in original:
            old, new = (part.replace(b"\n", b"\r\n") for part in (old, new))
        need(original.count(old) == 1 and section.count(new) == 1, "Unexpected Instagram profile restoration")
        need(original.replace(old, new, 1) == updated, "Unrelated homepage bytes changed")
    else:
        need(updated[:start] + updated[stop:] == original, "Unrelated homepage bytes changed")
    need(section.count(b"<iframe ") == 1 and section.count(b"</section>") == 1, "Unexpected section structure")
    need(b'https://www.instagram.com/kansaisurfer.ks/embed/' in section and b'loading="lazy"' in section, "Missing verified single post embed or lazy loading")
    need(b'id="ks-home-instagram"' in section, "Missing expected Instagram section")

def main(mode):
    expected = os.environ["EXPECTED_SHA"]
    need(re.fullmatch(r"[a-f0-9]{64}", expected), "Invalid expected SHA-256")
    WORK.mkdir(exist_ok=True)
    before = WORK / "index.before.html"
    after = WORK / "index.after.html"
    if mode == "prepare":
        with connect() as ftp:
            original = read_file(ftp, HOME)
        need(digest(original) == expected, "Reviewed homepage digest changed")
        need(public("/") == public("/index.html") == original, "HTTPS and FTPS homepage bytes differ")
        before.write_bytes(original)
        subprocess.run(["node", "scripts/patch-home-instagram.cjs", str(before), str(after)], check=True)
        validate(original, after.read_bytes())
        print("PRECHECK OK: one homepage only, exact approved baseline, Instagram-section-only insertion.")
        return
    need(mode == "publish", "Invalid operation")
    original, updated = before.read_bytes(), after.read_bytes()
    validate(original, updated)
    need(digest(original) == expected, "Backup digest changed")
    stage = stage_id()
    with connect() as ftp:
        need(public("/") == public("/index.html") == original, "Homepage changed since preflight")
        try:
            replace(ftp, original, updated, stage)
            need(read_file(ftp, HOME) == updated, "Remote verification failed")
            for attempt in range(5):
                if public("/") == public("/index.html") == updated:
                    print("PUBLISHED: both live homepage routes match the one-file candidate.")
                    return
                time.sleep(3)
            raise RuntimeError("HTTPS did not match candidate")
        except Exception:
            # Do not restore over a concurrent third-party change or an untouched original.
            with connect() as rescue:
                current = read_file(rescue, HOME)
                if current == updated:
                    replace(rescue, updated, original, stage + ".rollback")
                    need(read_file(rescue, HOME) == original, "Rollback could not be verified by FTPS")
                    print("Restored the original homepage; original backup remains available.", flush=True)
                elif current != original:
                    print("Homepage changed externally; no blind rollback was attempted.", flush=True)
            raise

if __name__ == "__main__":
    main(sys.argv[1])
