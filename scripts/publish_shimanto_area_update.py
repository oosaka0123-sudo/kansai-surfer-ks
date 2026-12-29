"""Update only the already-published Shimanto landing page or static page sitemap."""
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import ssl
import sys
import uuid
from ftplib import FTP_TLS
from scripts import publish_shimanto_area as first

PAGE_DIR = "/kansai/shimanto"
PAGE_NAME = "index.html"
PAGE_URLS = (first.URL, first.URL + first.TARGET)
SITEMAP_DIR = "/kansai"
SITEMAP_NAME = "sitemap-pages.xml"
SITEMAP_URLS = ("https://kansai.rss7.net/sitemap-pages.xml",)


def candidate(target):
    if target == "page_update":
        return PAGE_DIR, PAGE_NAME, PAGE_URLS, first.SOURCE.read_bytes()
    if target == "sitemap":
        spec = importlib.util.spec_from_file_location("patch", "search-pages-release/patch.py")
        patch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(patch)
        data = patch.shimanto_sitemap_bytes()
        first.require(patch.locations(data).count(first.URL) == 1, "Missing unique area sitemap entry")
        return SITEMAP_DIR, SITEMAP_NAME, SITEMAP_URLS, data
    raise RuntimeError("Invalid target")


def release(ftp, target, baseline, expected, publish, public=first.public):
    directory, name, urls, data = candidate(target)
    first.require(first.digest(data) == expected, "Candidate hash differs")
    ftp.cwd(directory)
    first.require(ftp.pwd().rstrip("/") == directory, "Wrong directory")
    before = first.retrieve(ftp, name)
    first.require(all(public(url) == (200, before) for url in urls), "FTPS/HTTPS mismatch")
    if before == data:
        return "already published; no changes"
    first.require(first.digest(before) == baseline, "Live baseline differs")
    if target == "sitemap":
        # The only approved sitemap change is appending the area URL, preserving all other bytes.
        line = b"  <url><loc>https://kansai.rss7.net/shimanto/</loc></url>\n"
        first.require(data.count(line) == 1 and data.replace(line, b"", 1) == before,
                      "Sitemap change not limited to one new entry")
        first.require(public(first.URL)[0] == 200, "Area page is not public")
    print("Scope:", directory + "/" + name)
    print("Live SHA256:", first.digest(before))
    print("Candidate SHA256:", first.digest(data))
    if not publish:
        return "preflight passed; no changes"
    stage = ".ks-shimanto-" + uuid.uuid4().hex + ".tmp"
    try:
        ftp.storbinary("STOR " + stage, io.BytesIO(data))
        first.require(first.retrieve(ftp, stage) == data, "Staging mismatch")
        first.require(first.retrieve(ftp, name) == before, "Concurrent edit; stopped")
        ftp.rename(stage, name)
    except Exception:
        try:
            ftp.delete(stage)
        except Exception:
            print("Staging cleanup not verified; inspect before retry", file=sys.stderr)
        raise
    first.require(first.retrieve(ftp, name) == data, "FTPS read-back differs")
    first.require(all(public(url) == (200, data) for url in urls), "HTTPS read-back differs")
    return "publish and FTPS/HTTPS verification passed"


def main():
    target = os.environ.get("TARGET")
    mode = os.environ.get("MODE")
    first.require(mode in ("preflight", "publish"), "Invalid mode")
    baseline = os.environ.get("EXPECTED_LIVE_SHA256", "")
    expected = os.environ.get("EXPECTED_FILE_SHA256", "")
    first.require(len(baseline) == len(expected) == 64, "Missing exact hashes")
    first.require(os.environ.get("FTP_USERNAME") and os.environ.get("FTP_PASSWORD"), "Missing FTPS settings")
    with FTP_TLS(context=ssl.create_default_context(), timeout=25) as ftp:
        ftp.connect("ftp.lolipop.jp")
        ftp.login(os.environ["FTP_USERNAME"], os.environ["FTP_PASSWORD"])
        ftp.prot_p()
        print(release(ftp, target, baseline, expected, mode == "publish"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Release failed; inspect exact target state before retry (no raw output)")
