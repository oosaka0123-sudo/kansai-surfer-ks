"""Reviewed homepage-only patch, original bytes stay inside the runner."""
import os
import re
import runpy
import sys
import time
from pathlib import Path
from patch_home_local_blog_grid import patch as grid_patch
from patch_home_sns_favicon import patch as sns_patch
from patch_home_youtube_date import patch as youtube_patch
from patch_home_point_map import patch as point_map_patch
from patch_home_sister_sites import patch as sister_sites_patch

def patch(original):
    task = os.environ.get("HOME_PATCH_TASK", "regional-blog-grid")
    if task == "regional-blog-grid":
        return grid_patch(original)
    if task == "homepage-sns-favicon":
        return sns_patch(original)
    if task == "homepage-youtube-date":
        return youtube_patch(original)
    if task == "homepage-point-map":
        return point_map_patch(original)
    if task == "homepage-sister-sites":
        return sister_sites_patch(original)
    raise ValueError("Unsupported homepage patch task")

ops = runpy.run_path(str(Path(__file__).with_name("publish-home-forecast-slots.py")))
need, public, read_file, connect, replace, stage_id, digest = (
    ops[key] for key in ("need","public","read_file","connect","replace","stage_id","digest"))
HOME = ops["HOME"]
WORK = Path(os.environ["RUNNER_TEMP"]) / "ks-home-local-grid"

def https_matches(expected):
    for _ in range(5):
        if public("/") == public("/index.html") == expected:
            return True
        time.sleep(3)
    return False

def main(mode):
    expected = os.environ["EXPECTED_SHA"]
    need(re.fullmatch(r"[a-f0-9]{64}", expected), "Invalid reviewed SHA")
    WORK.mkdir(exist_ok=True)
    before, after = WORK / "index.before.html", WORK / "index.after.html"
    need(mode in ("prepare","publish"), "Unknown mode")
    for key in ("KS_FTP_USER","KS_FTP_PASSWORD"):
        need(bool(os.environ.get(key,"").strip()), "Missing required FTPS credential")
    if mode == "prepare":
        with connect() as ftp:
            original = read_file(ftp, HOME)
        need(digest(original) == expected, "Reviewed homepage changed")
        need(public("/") == public("/index.html") == original, "HTTPS and FTPS differ")
        updated = patch(original)
        need(0 < len(updated) <= ops["LIMIT"], "Candidate size")
        before.write_bytes(original)
        after.write_bytes(updated)
        print("PRECHECK OK: homepage only; exact scoped presentation patch; no uploaded backup.")
        return
    original, updated = before.read_bytes(), after.read_bytes()
    need(digest(original) == expected and patch(original) == updated, "Candidate or reviewed baseline changed")
    stage = stage_id()
    with connect() as ftp:
        need(public("/") == public("/index.html") == original, "Homepage changed after preflight")
        try:
            replace(ftp, original, updated, stage)
            need(read_file(ftp, HOME) == updated, "FTPS readback mismatch")
            need(https_matches(updated), "HTTPS readback mismatch")
            print("PUBLISHED: homepage only, FTPS and both public routes verified.")
        except Exception:
            with connect() as rescue:
                current = read_file(rescue, HOME)
                if current == updated:
                    replace(rescue, updated, original, stage + ".rollback")
                    need(read_file(rescue, HOME) == original and https_matches(original), "Rollback readback mismatch")
                    print("Original homepage restored and verified.")
                elif current != original:
                    print("Concurrent external change; no blind rollback.")
            raise

if __name__ == "__main__":
    main(sys.argv[1])
