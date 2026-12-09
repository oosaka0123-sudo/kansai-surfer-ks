"""Release exactly the approved Kansai homepage maintenance notice."""
import os
import re
import runpy
import subprocess
import sys
import time
from pathlib import Path

ops = runpy.run_path(str(Path(__file__).with_name("publish-home-forecast-slots.py")))
HOME = ops["HOME"]
need, digest, public = ops["need"], ops["digest"], ops["public"]
connect, read_file, replace, stage_id = (ops[key] for key in ("connect", "read_file", "replace", "stage_id"))
WORK = Path(os.environ["RUNNER_TEMP"]) / "ks-home-blog-notice"
PATCH = "scripts/patch-home-blog-maintenance-note.cjs"

def make_candidate(before, candidate):
    subprocess.run(["node", PATCH, str(before), str(candidate)], check=True)
    out = candidate.read_bytes()
    need(0 < len(out) <= ops["LIMIT"], "Unexpected candidate size")
    need(out != before.read_bytes(), "Notice already present; no write needed")
    return out

def main(mode):
    expected = os.environ["EXPECTED_SHA"]
    need(re.fullmatch(r"[a-f0-9]{64}", expected), "Invalid approved SHA")
    WORK.mkdir(exist_ok=True)
    before, after = WORK / "index.before.html", WORK / "index.after.html"
    if mode == "prepare":
        with connect() as ftp:
            original = read_file(ftp, HOME)
        need(digest(original) == expected and public("/") == public("/index.html") == original,
             "The reviewed homepage no longer matches production")
        before.write_bytes(original)
        make_candidate(before, after)
        print("PRECHECK OK: only the maintenance notice will be inserted in index.html.")
        return

    need(mode == "publish", "Unknown release mode")
    original = before.read_bytes()
    need(digest(original) == expected, "The homepage backup does not match the approved digest")
    updated = make_candidate(before, WORK / "index.recomputed.html")
    need(updated == after.read_bytes(), "The candidate changed after preflight")
    stage = stage_id()
    with connect() as ftp:
        need(public("/") == public("/index.html") == original, "Production homepage changed since preflight")
        try:
            replace(ftp, original, updated, stage)
            need(read_file(ftp, HOME) == updated, "Remote homepage verification failed")
            for _ in range(5):
                if public("/") == public("/index.html") == updated:
                    print("PUBLISHED: both homepage routes match the one-notice candidate.")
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
