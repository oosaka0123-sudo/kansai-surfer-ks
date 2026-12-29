"""First publication of the isolated Shimanto area landing page; never overwrite."""
import hashlib
import io
import os
from pathlib import Path
import ssl
import sys
import uuid
from ftplib import FTP_TLS
from urllib.error import HTTPError
from urllib.request import urlopen

TARGET = "index.html"
DIRECTORY = "/kansai/shimanto"
URL = "https://kansai.rss7.net/shimanto/"
SOURCE = Path("shimanto/index.html")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def retrieve(ftp, name):
    buf = io.BytesIO()
    ftp.retrbinary("RETR " + name, buf.write)
    return buf.getvalue()


def exists(ftp):
    # Exact membership; listing failure must propagate, never assume absence.
    return any(x.rstrip("/").split("/")[-1].casefold() == TARGET for x in ftp.nlst())


def public(url):
    try:
        with urlopen(url + "?ks_verify=" + uuid.uuid4().hex, timeout=20) as response:
            return response.status, response.read(1024 * 1024)
    except HTTPError as error:
        return error.code, b""


def release(ftp, data, publish, read_public=public):
    ftp.cwd(DIRECTORY)
    require(ftp.pwd().rstrip("/") == DIRECTORY, "Unexpected remote directory")
    routes = (URL, URL + TARGET)
    if exists(ftp):
        require(retrieve(ftp, TARGET) == data, "Existing index differs: never overwrite")
        require(all(read_public(url) == (200, data) for url in routes),
                "Existing index and HTTPS disagree")
        return "already published; no changes"
    require(tuple(read_public(url)[0] for url in routes) == (403, 500),
            "HTTPS initial baseline changed; no changes")
    if not publish:
        return "preflight passed; no changes"
    stage = ".ks-shimanto-" + uuid.uuid4().hex + ".tmp"
    try:
        ftp.storbinary("STOR " + stage, io.BytesIO(data))
        require(retrieve(ftp, stage) == data, "Staged data mismatch")
        require(not exists(ftp), "Concurrent target creation; never overwrite")
        ftp.rename(stage, TARGET)
    except Exception:
        try:
            ftp.delete(stage)
        except Exception:
            print("Staging cleanup not verified; inspect before retrying", file=sys.stderr)
        raise
    require(retrieve(ftp, TARGET) == data, "FTPS verification failed")
    require(all(read_public(url) == (200, data) for url in routes),
            "HTTPS verification failed; inspect live before retry")
    return "publish and FTPS/HTTPS verification passed"


def main():
    data = SOURCE.read_bytes()
    require(digest(data) == os.environ.get("EXPECTED_FILE_SHA256"), "Source SHA256 differs")
    require(0 < len(data) < 100_000 and b"<html" in data, "Unexpected source")
    mode = os.environ.get("MODE")
    require(mode in ("preflight", "publish"), "Invalid mode")
    require(os.environ.get("FTP_USERNAME") and os.environ.get("FTP_PASSWORD"),
            "Missing FTPS settings")
    with FTP_TLS(context=ssl.create_default_context(), timeout=25) as ftp:
        ftp.connect("ftp.lolipop.jp")
        ftp.login(os.environ["FTP_USERNAME"], os.environ["FTP_PASSWORD"])
        ftp.prot_p()
        print(release(ftp, data, mode == "publish"))
    print("Scope: /kansai/shimanto/index.html")
    print("Source SHA256:", digest(data))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Release failed; no automatic retry; inspect target state (no raw output)")

