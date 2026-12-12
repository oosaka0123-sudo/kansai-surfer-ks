"""Swap the homepage maintenance notice for the daily blog link, and nothing else.

prepare: read /kansai/index.html over FTPS, require it to equal both public
routes, build the candidate with scripts/patch-home-daily-blog-link.cjs and
keep the original as a backup. publish: re-check, stage, rename, verify over
FTPS and HTTPS, and restore the original if verification fails.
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
        with connect() as ftp:
            original = read_file(ftp, HOME)
        need(public("/") == public("/index.html") == original, "HTTPS and FTPS homepage bytes differ")
        before.write_bytes(original)
        if LINK_ID in original and NOTICE_ID not in original:
            (WORK / "done").write_text("already")
            print("ALREADY_DONE: the daily blog link is already on the homepage.")
            return
        candidate(before, after)
        print("PRECHECK OK: only the maintenance notice will be replaced by the daily blog link.")
        return

    need(mode == "publish", "Unknown release mode")
    if (WORK / "done").exists():
        print("Nothing to publish.")
        return
    original = before.read_bytes()
    updated = candidate(before, WORK / "index.recomputed.html")
    need(updated == after.read_bytes(), "The candidate changed after preflight")
    stage = stage_id()
    with connect() as ftp:
        need(public("/") == public("/index.html") == original, "Production homepage changed since preflight")
        try:
            replace(ftp, original, updated, stage)
            need(read_file(ftp, HOME) == updated, "Remote homepage verification failed")
            for _ in range(5):
                if public("/") == public("/index.html") == updated:
                    print("PUBLISHED: both homepage routes show the daily blog link and no maintenance notice.")
                    return
                time.sleep(3)
            raise RuntimeError("HTTPS did not match the candidate")
        except Exception:
            with connect() as rescue:
                current = read_file(rescue, HOME)
                if current == updated:
                    replace(rescue, updated, original, stage + ".rollback")
                    need(read_file(rescue, HOME) == original, "Rollback verification failed")
                    print("Restored the original homepage.", flush=True)
                elif current != original:
                    print("Homepage changed independently; no blind rollback was attempted.", flush=True)
            raise


if __name__ == "__main__":
    main(sys.argv[1])
