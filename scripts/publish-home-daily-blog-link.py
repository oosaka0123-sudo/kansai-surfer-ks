"""Swap the homepage maintenance notice for the daily blog link, and nothing else.

prepare: require https://kansai.rss7.net/daily/ to be live with the site shell,
read /kansai/index.html over FTPS, require it to equal both public routes,
build the candidate with scripts/patch-home-daily-blog-link.cjs and save the
original as a backup (the workflow uploads it as an artifact before publish).
publish: re-check, stage, rename, verify over FTPS and HTTPS, and on any
failure restore the original and verify the restore over FTPS and HTTPS.
"""
import os
import subprocess
import sys
import time
import runpy
from pathlib import Path

ops = runpy.run_path(str(Path(__file__).with_name("publish-home-forecast-slots.py")))
HOME = ops["HOME"]
need, public = ops["need"], ops["public"]
connect, read_file, replace, stage_id = (ops[key] for key in ("connect", "read_file", "replace", "stage_id"))
WORK = Path(os.environ["RUNNER_TEMP"]) / "ks-home-daily-link"
PATCH = "scripts/patch-home-daily-blog-link.cjs"
NOTICE_ID = b'id="blogMaintenanceNotice"'
LINK_ID = b'id="dailyBlogLink"'
DAILY_MARKERS = ("関西サーフ日誌".encode(), b'<header class="top-bar">', b"<footer>", b'href="/daily/')


def daily_is_live():
    page = public("/daily/")
    need(all(m in page for m in DAILY_MARKERS), "/daily/ is not live with the site shell; the link is not added")


def https_matches(expected, tries=5):
    for _ in range(tries):
        if public("/") == public("/index.html") == expected:
            return True
        time.sleep(3)
    return False


def candidate(before: Path, out: Path) -> bytes:
    if out.exists():
        out.unlink()
    subprocess.run(["node", PATCH, str(before), str(out)], check=True)
    data = out.read_bytes()
    original = before.read_bytes()
    need(0 < len(data) <= ops["LIMIT"], "Unexpected candidate size")
    need(data.count(LINK_ID) == 1 and NOTICE_ID not in data, "Candidate is not a single link swap")
    need(original.count(NOTICE_ID) == 1, "Original does not hold exactly one notice")
    return data


def main(mode):
    WORK.mkdir(exist_ok=True)
    before, after = WORK / "index.before.html", WORK / "index.after.html"
    if mode == "prepare":
        daily_is_live()
        with connect() as ftp:
            original = read_file(ftp, HOME)
        need(public("/") == public("/index.html") == original, "HTTPS and FTPS homepage bytes differ")
        before.write_bytes(original)
        if LINK_ID in original and NOTICE_ID not in original:
            (WORK / "done").write_text("already")
            print("ALREADY_DONE: the daily blog link is already on the homepage.")
            return
        candidate(before, after)
        need(before.read_bytes() == original, "Backup file differs from production")
        (WORK / "backup.ok").write_text(ops["digest"](original))
        print("BACKUP", ops["digest"](original))
        print("PRECHECK OK: only the maintenance notice will be replaced by the daily blog link.")
        return

    need(mode == "publish", "Unknown release mode")
    if (WORK / "done").exists():
        print("Nothing to publish.")
        return
    original = before.read_bytes()
    need((WORK / "backup.ok").exists(), "Backup was not confirmed before publish")
    daily_is_live()
    updated = candidate(before, WORK / "index.recomputed.html")
    need(updated == after.read_bytes(), "The candidate changed after preflight")
    stage = stage_id()
    with connect() as ftp:
        need(public("/") == public("/index.html") == original, "Production homepage changed since preflight")
        try:
            replace(ftp, original, updated, stage)
            need(read_file(ftp, HOME) == updated, "Remote homepage verification failed")
            if https_matches(updated):
                print("PUBLISHED: both homepage routes show the daily blog link and no maintenance notice.")
                return
            raise RuntimeError("HTTPS did not match the candidate")
        except Exception:
            with connect() as rescue:
                current = read_file(rescue, HOME)
                if current == updated:
                    replace(rescue, updated, original, stage + ".rollback")
                    need(read_file(rescue, HOME) == original, "Rollback verification failed over FTPS")
                    need(https_matches(original), "Rollback verification failed over HTTPS")
                    print("Restored the original homepage (verified over FTPS and HTTPS).", flush=True)
                elif current != original:
                    print("Homepage changed independently; no blind rollback was attempted.", flush=True)
            raise


if __name__ == "__main__":
    main(sys.argv[1])
