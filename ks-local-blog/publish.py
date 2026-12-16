"""6. 本番配信部: 関西サーファーKSの地域ブログを https://kansai.rss7.net/local-blog/ に出す（ロリポップ、FTPS）。

  python3 -E publish.py plan BUILD_DIR      読むだけ（HTTPSのみ、秘密情報なし）。PRの検査で使う
  python3 -E publish.py publish BUILD_DIR   本番へ書く（FTPS、CONFIRM_KANSAI=kansai.rss7.net が必要）

書くのは /kansai/local-blog/ の中だけ（一覧・記事・posts.json・CSS・JS・SVG・WebP）。既存のページには何も書かない。
削除はしない。本番と同じファイルは書かない（本番と違うファイルだけ書く）。
次のどれかに当たれば、何も書かずに止まる:
  - ページが読むサイト内のファイル（/nami_common.css、ロゴ、地点ページ・ガイドページなどのリンク先）が本番に無い
  - https://kansai.rss7.net/local-blog/ に、この地域ブログ以外の物が既にある
書いたあとは FTPS と HTTPS の両方で読み戻し、1バイトでも違えば失敗にする。
"""
from __future__ import annotations

import argparse
import ftplib
import io
import os
import re
import ssl
import sys
import time
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

HOME = "https://kansai.rss7.net/"
HOST = "ftp.lolipop.jp"
ROOT = "/kansai"
OUR_MARK = b'class="klb-body"'
UA = "KansaiLocalBlogSync/1.0"
PATH_RE = re.compile(r"^local-blog/[a-z0-9\-/.]+$")
REF_RE = re.compile(r'(?:href|src)="(/[^"#?]*|https://kansai\.rss7\.net/[^"#?]*)(?:[?#][^"]*)?"')


class Stop(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Stop(msg)


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- HTTPS


def route(path: str) -> str:
    return path[: -len("index.html")] if path.endswith("index.html") else path


def public(path: str, allow_missing: bool = False):
    url = HOME + route(path)
    req = Request(url + "?klb=" + str(time.time_ns()), headers={"Cache-Control": "no-cache", "User-Agent": UA})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=20) as r:
                check(r.status == 200 and r.geturl().split("?")[0] == url, "Unexpected HTTPS target: " + path)
                raw = r.read(3_000_001)
                check(len(raw) <= 3_000_000, "Oversized HTTPS response: " + path)
                return raw
        except HTTPError as exc:
            if exc.code in (403, 404, 410, 500) and allow_missing:  # Lolipop answers 500 for some missing files
                return None
            if exc.code < 500 or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(3)
    return None


def site_refs(pages: dict[str, bytes]) -> set[str]:
    """Same-site files the built pages read or link to, outside local-blog/ (those come with this upload)."""
    refs = set()
    for name, raw in pages.items():
        if not name.endswith(".html"):
            continue
        for m in REF_RE.finditer(raw.decode("utf-8")):
            ref = m.group(1)
            ref = ref[len(HOME) - 1:] if ref.startswith(HOME) else ref
            path = ref.lstrip("/")
            if path == "" or path.startswith("local-blog/") or path.startswith("/"):
                continue
            refs.add(path)
    return refs


def preflight(files: dict[str, bytes], fetch=public) -> None:
    missing = sorted(p for p in site_refs(files) if fetch(p, allow_missing=True) is None)
    check(not missing, "These site files are not on the live site, so nothing was written: " + ", ".join(missing))
    current = fetch("local-blog/index.html", allow_missing=True)
    check(current is None or OUR_MARK in current,
          "Something other than this local blog is already at /local-blog/; nothing was written.")


def changed(files: dict[str, bytes], fetch=public) -> list[str]:
    out = []
    for path in sorted(files):
        if fetch(path, allow_missing=True) != files[path]:
            out.append(path)
    # The list and the index go last, after the pages they point to.
    tail = ["local-blog/sitemap.xml", "local-blog/posts.json", "local-blog/index.html"]
    return [p for p in out if p not in tail] + [p for p in tail if p in out]


# ---------------------------------------------------------------- FTPS


def connect():
    check(os.environ.get("CONFIRM_KANSAI") == "kansai.rss7.net", "Unexpected domain")
    f = ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=40)
    f.connect(HOST, 21)
    f.login(os.environ["KANSAI_FTP_USER"], os.environ["KANSAI_FTP_PASSWORD"])
    f.prot_p()
    return f


def safe_path(path: str) -> PurePosixPath:
    check(PATH_RE.match(path) is not None and ".." not in path.split("/"), "Write not allowed: " + path)
    return PurePosixPath(path)


class Remote:
    def __init__(self, ftp):
        self.ftp = ftp

    def cd(self, directory: str) -> bool:
        target = str(PurePosixPath(ROOT) / directory) if directory not in ("", ".") else ROOT
        try:
            self.ftp.cwd(target)
        except ftplib.error_perm:
            return False
        check(self.ftp.pwd().rstrip("/") == target.rstrip("/"), "Unexpected FTPS directory")
        return True

    def names(self) -> dict:
        return dict(self.ftp.mlsd(facts=["type", "size"]))

    def ensure_dir(self, directory: str):
        parts = PurePosixPath(directory).parts
        check(parts and parts[0] == "local-blog", "Folder not allowed: " + directory)
        for i in range(1, len(parts) + 1):
            sub = "/".join(parts[:i])
            if self.cd(sub):
                continue
            check(self.cd("/".join(parts[: i - 1])), "Missing parent folder: " + sub)
            self.ftp.mkd(parts[i - 1])
            check(self.cd(sub), "Could not create folder: " + sub)

    def read(self, path: str):
        p = safe_path(path)
        if not self.cd(str(p.parent)):
            return None
        found = self.names()
        if p.name not in found:
            return None
        check(found[p.name].get("type") == "file", "Not a file: " + path)
        buf = io.BytesIO()
        self.ftp.retrbinary("RETR " + p.name, buf.write)
        return buf.getvalue()

    def store(self, path: str, data: bytes):
        p = safe_path(path)
        self.ensure_dir(str(p.parent))
        check(self.cd(str(p.parent)), "Missing folder: " + str(p.parent))
        stage = f"{p.name}.{uuid4().hex[:12]}.klb-stage"
        self.ftp.storbinary("STOR " + stage, io.BytesIO(data))
        try:
            self.ftp.rename(stage, p.name)
        except ftplib.error_perm:
            self.ftp.storbinary("STOR " + p.name, io.BytesIO(data))
            self.ftp.delete(stage)  # this run's own staging file only
        check(self.read(path) == data, "Written bytes differ over FTPS: " + path)


# ---------------------------------------------------------------- main flow


def load_build(build_dir: Path) -> dict[str, bytes]:
    files = {}
    root = build_dir.resolve()
    for f in sorted(root.rglob("*")):
        if f.is_dir():
            continue
        check(not f.is_symlink(), "Symlink in the build")
        rel = f.relative_to(root).as_posix()
        safe_path(rel)
        files[rel] = f.read_bytes()
    check("local-blog/index.html" in files and "local-blog/posts.json" in files, "The build has no list page")
    return files


def run(mode: str, build_dir: Path, remote_factory=None, fetch=public, sleep=time.sleep) -> int:
    files = load_build(build_dir)
    preflight(files, fetch)
    todo = changed(files, fetch)
    log(f"{len(files)} files built; {len(todo)} differ from the live site")
    for p in todo:
        log("  write " + p)
    if mode == "plan" or not todo:
        if mode == "publish":
            log("PUBLISH OK: live site already matches")
        return 0
    remote = (remote_factory or (lambda: Remote(connect())))()
    for p in todo:
        remote.store(p, files[p])
    for attempt in range(6):
        left = [p for p in todo if fetch(p, allow_missing=True) != files[p]]
        if not left:
            log(f"PUBLISH OK: {len(todo)} files written and checked over FTPS and HTTPS")
            return 0
        sleep(10)
    raise Stop("Written over FTPS but HTTPS still shows other bytes: " + ", ".join(left))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["plan", "publish"])
    ap.add_argument("build_dir")
    args = ap.parse_args(argv)
    try:
        return run(args.mode, Path(args.build_dir))
    except Stop as exc:
        print("::error::" + str(exc), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
