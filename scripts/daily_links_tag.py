#!/usr/bin/env python3
"""Add the 関西サーフ日誌 widget tag to the blog list and the nine spot pages.

One line goes in front of the single literal </body> of each page, nothing else:
    <script defer src="/daily/ks-daily-links.js" data-ks-daily="..."></script>
The widget (built into /daily/ by scripts/daily_blog.py) reads /daily/index.json
and shows the diary box; if it cannot, the page stays as it is.

Modes:
  local    patch the nine spot pages in this repository (idempotent). Not applied
           by default: other guarded workflows pin the repository bytes of some
           spot pages, so the tag lives only on production unless a full deploy
           from the repository is planned (then run this first).
  backup   read all ten production files over FTPS and save them (with their
           SHA-256) before anything is written; the workflow keeps them as an
           artifact first. Fails if any file cannot be read.
  publish  patch the same files one at a time, only from those backups: refuse
           if a file changed since the backup, stage, compare, rename, verify
           over FTPS and HTTPS, and put the original back if the live page does
           not verify. A restore is itself verified over FTPS and HTTPS.
"""
from __future__ import annotations

import ftplib
import hashlib
import io
import os
import pathlib
import re
import ssl
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SRC = "/daily/ks-daily-links.js"
SPOT_PAGES = ("isonoura", "kounohama", "ikumi", "komatsu", "irago", "shizunami", "hamadutu", "takahama", "hakuto")
TARGETS = {f"{key}.html": f"spot:{key}" for key in SPOT_PAGES}
TARGETS["blog/index.php"] = "blog"
PUBLIC = {name: "/" + name for name in TARGETS}
HTTPS = "https://kansai.rss7.net"
ROOT = "/kansai"
LIMIT = 3_000_000
SSL = ssl.create_default_context()


class TagError(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise TagError(message)


def tag(mode: str) -> str:
    return f'<script defer src="{SRC}" data-ks-daily="{mode}"></script>\n'


def patch(text: str, name: str) -> str:
    """Return the page with the widget tag; the page unchanged if it already has it."""
    need(name in TARGETS, f"{name}: not a target")
    line = tag(TARGETS[name])
    if SRC in text:
        need(text.count(SRC) == 1 and text.count(line) == 1, f"{name}: unexpected existing widget tag")
        return text
    need(text.count("</body>") == 1, f"{name}: expected exactly one literal </body>")
    pos = text.index("</body>")
    head = text[:pos]
    if name.endswith(".php"):
        # </body> must be plain HTML, not inside a PHP block or string.
        opened = max(head.rfind("<?php"), head.rfind("<?="))
        need(opened < head.rfind("?>") or opened < 0, f"{name}: </body> is inside a PHP block")
    out = head + line + text[pos:]
    need(out.replace(line, "", 1) == text, f"{name}: patch is not reversible")
    return out


def local(repo: pathlib.Path) -> list[str]:
    changed = []
    for name in TARGETS:
        path = repo / name
        if not path.exists():
            continue
        before = path.read_text(encoding="utf-8")
        after = patch(before, name)
        if after != before:
            path.write_text(after, encoding="utf-8")
            changed.append(name)
    return changed


# ---- production ---------------------------------------------------------

def connect():
    ftp = ftplib.FTP_TLS(context=SSL, timeout=25, encoding="utf-8")
    ftp.connect("ftp.lolipop.jp", 21)
    ftp.login(os.environ["KS_FTP_USER"], os.environ["KS_FTP_PASSWORD"])
    ftp.prot_p()
    ftp.cwd(ROOT)
    need(ftp.pwd().rstrip("/") == ROOT, "Wrong FTPS directory")
    return ftp


def read_file(ftp, name: str) -> bytes:
    data = io.BytesIO()

    def collect(chunk):
        need(data.tell() + len(chunk) <= LIMIT, "Unexpected FTPS file size")
        data.write(chunk)
    ftp.retrbinary("RETR " + name, collect)
    return data.getvalue()


def public(path: str) -> bytes:
    for _ in range(3):
        dest = HTTPS + path + "?ks-daily-tag=" + str(time.time_ns())
        try:
            with urlopen(Request(dest, headers={"Cache-Control": "no-cache"}), timeout=15, context=SSL) as res:
                need(res.status == 200 and res.headers.get_content_type() == "text/html", f"{path}: unexpected response")
                data = res.read(LIMIT + 1)
                need(0 < len(data) <= LIMIT, f"{path}: unexpected size")
                return data
        except (OSError, TimeoutError):
            time.sleep(2)
    raise TagError(f"{path}: could not read the live page")


def stage_name(name: str, kind: str = "stage") -> str:
    """Temporary name next to the target, in the same public folder.

    A PHP target keeps the .php suffix, so the web server runs a staged copy like
    the page itself and never sends its source as text (a .tmp name would).
    replace() also checks over HTTPS that the staged PHP name does not show source.
    """
    run, attempt = os.environ.get("GITHUB_RUN_ID", ""), os.environ.get("GITHUB_RUN_ATTEMPT", "")
    need(re.fullmatch(r"\d{1,20}", run) and re.fullmatch(r"\d{1,6}", attempt), "Invalid run identity")
    need(kind in ("stage", "rollback"), "Invalid staging kind")
    folder, _, base = name.rpartition("/")
    stem, dot, ext = base.rpartition(".")
    suffix = ".php" if ext == "php" else ".tmp"
    return (folder + "/" if folder else "") + f".ks-daily-tag-{run}-{attempt}-{kind}-{stem}{suffix}"


PHP_SOURCE = (b"<?php", b"<?=")


def source_exposed(path: str) -> bool:
    """True unless HTTPS shows that the staged PHP file does not reveal PHP source."""
    try:
        with urlopen(Request(HTTPS + "/" + path + "?ks-daily-stage=" + str(time.time_ns()),
                             headers={"Cache-Control": "no-cache"}), timeout=15, context=SSL) as res:
            body = res.read(LIMIT + 1)
    except HTTPError:
        return False  # 403/404/500: not served as text
    except (OSError, TimeoutError):
        return True  # unknown: treat as exposed and remove the staged file at once
    return any(tag in body for tag in PHP_SOURCE)


def listing(ftp, name: str) -> set:
    folder = name.rpartition("/")[0]
    prefix = folder + "/" if folder else ""
    return {prefix + n for n, _ in ftp.mlsd(folder or ".")}


def replace(ftp, name: str, expected: bytes, content: bytes, stage: str):
    need(read_file(ftp, name) == expected, f"{name}: changed on the server; refusing overwrite")
    need(stage not in listing(ftp, name), f"{name}: unexpected pre-existing staging file")
    try:
        ftp.storbinary("STOR " + stage, io.BytesIO(content))
        if name.endswith(".php"):
            need(not source_exposed(stage), f"{name}: staged PHP could be read over HTTPS; removed")
        need(read_file(ftp, stage) == content, f"{name}: staged upload differs")
        need(read_file(ftp, name) == expected, f"{name}: changed during staging")
        ftp.rename(stage, name)
    finally:
        if stage in listing(ftp, name):
            ftp.delete(stage)


def php_ok(content: bytes) -> bool:
    try:
        run = subprocess.run(["php", "-l"], input=content, capture_output=True, timeout=30)
    except FileNotFoundError:
        raise TagError("php is not installed; cannot lint blog/index.php")
    return run.returncode == 0


def backup_path(backup: pathlib.Path, name: str) -> pathlib.Path:
    return backup / name.replace("/", "__")


def take_backup(backup: pathlib.Path) -> None:
    backup.mkdir(parents=True, exist_ok=True)
    sums = []
    with connect() as ftp:
        for name in TARGETS:
            data = read_file(ftp, name)
            need(data, f"{name}: empty on the server")
            backup_path(backup, name).write_bytes(data)
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (backup / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print("BACKED_UP", len(sums), "files")


def live_is_original(name: str, original: bytes) -> bool:
    live = public(PUBLIC[name])
    if name.endswith(".php"):
        return SRC.encode() not in live
    return live == original


def restore(name: str, original: bytes, updated: bytes) -> None:
    with connect() as rescue:
        current = read_file(rescue, name)
        if current == updated:
            replace(rescue, name, updated, original, stage_name(name, "rollback"))
        elif current != original:
            print(f"{name}: changed independently; no blind rollback", flush=True)
            return
        need(read_file(rescue, name) == original, f"{name}: rollback verification failed (FTPS)")
    for _ in range(5):
        if live_is_original(name, original):
            print(f"RESTORED {name} (FTPS and HTTPS)", flush=True)
            return
        time.sleep(3)
    raise TagError(f"{name}: restored over FTPS but HTTPS still differs")


def publish_one(name: str, backup: pathlib.Path) -> str:
    saved = backup_path(backup, name)
    need(saved.is_file(), f"{name}: no backup; run backup first")
    original = saved.read_bytes()
    with connect() as ftp:
        need(read_file(ftp, name) == original, f"{name}: changed since the backup")
    text = original.decode("utf-8")
    updated = patch(text, name).encode("utf-8")
    if updated == original:
        return "already"
    is_php = name.endswith(".php")
    live_before = public(PUBLIC[name])
    if is_php:
        need(php_ok(original) and php_ok(updated), f"{name}: PHP lint failed")
        need(SRC.encode() not in live_before, f"{name}: live page already loads the widget")
        need(live_before.count(b"</body>") == 1, f"{name}: live page does not end with one </body>")
    else:
        need(live_before == original, f"{name}: HTTPS and FTPS bytes differ")
    stage = stage_name(name)
    with connect() as ftp:
        try:
            replace(ftp, name, original, updated, stage)
            need(read_file(ftp, name) == updated, f"{name}: remote verification failed")
            for _ in range(5):
                live = public(PUBLIC[name])
                good = (live.count(tag(TARGETS[name]).encode()) == 1 and live.count(b"</body>") == 1) if is_php \
                    else live == updated
                if good:
                    return "published"
                time.sleep(3)
            raise TagError(f"{name}: live page did not match")
        except Exception:
            restore(name, original, updated)
            raise


def publish(backup: pathlib.Path) -> int:
    need(all(backup_path(backup, n).is_file() for n in TARGETS), "Backups are missing; nothing was changed")
    failed = []
    for name in TARGETS:
        try:
            print(name, publish_one(name, backup).upper(), flush=True)
        except Exception as exc:  # one page failing must not stop the others
            print(f"::error::{name}: {exc}", flush=True)
            failed.append(name)
    if failed:
        print("NOT TAGGED:", ", ".join(failed))
        return 1
    print("DAILY_LINKS_TAGGED: blog list and nine spot pages load /daily/ks-daily-links.js")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["local"]:
        repo = pathlib.Path(__file__).resolve().parent.parent
        print("CHANGED", " ".join(local(repo)) or "(none)")
        return 0
    if argv[:1] == ["backup"]:
        take_backup(pathlib.Path(os.environ["RUNNER_TEMP"]) / "ks-daily-tag-backup")
        return 0
    if argv[:1] == ["publish"]:
        return publish(pathlib.Path(os.environ["RUNNER_TEMP"]) / "ks-daily-tag-backup")
    print("usage: daily_links_tag.py local|backup|publish", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
