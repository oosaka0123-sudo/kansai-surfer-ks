"""Only replace a known public point HTML revision. No directory sync or live-path deletion."""
import hashlib
import io
import json
import os
import ssl
import uuid
import subprocess
import sys
import time
from ftplib import FTP_TLS
from pathlib import Path
from urllib.request import urlopen

# Direct workflow execution and unittest package imports share this module.
if __package__:
    from .ks_release_records import candidate, verified_baseline
    from .ks_deploy_scope import ALLOWED_POINT_HTML, allowed_point
else:
    from ks_release_records import candidate, verified_baseline
    from ks_deploy_scope import ALLOWED_POINT_HTML, allowed_point

PAGES = ALLOWED_POINT_HTML


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def prepare(page, dest, baseline='previous_git', apply=False):
    require(allowed_point(page) and not Path(page).is_symlink(), "Invalid page")
    if baseline == "last_verified":
        data = verified_baseline(page, PAGES)
        with dest.open("xb") as out:
            out.write(data)
        return
    require(baseline == "previous_git", "Invalid baseline source")
    require(not apply, "Publish requires a verified last-published record")
    revisions = subprocess.check_output(
        ["git", "log", "--first-parent", "-2", "--format=%H", "--", page]
    ).splitlines()
    require(len(revisions) == 2, "No previous version")
    with dest.open("xb") as out:
        subprocess.run(["git", "show", revisions[1].decode() + ":" + page],
                       stdout=out, check=True)


def connect():
    require(os.environ.get("FTP_USERNAME") and os.environ.get("FTP_PASSWORD"),
            "Missing FTPS settings")
    ftp = FTP_TLS(context=ssl.create_default_context(), timeout=25)
    ftp.connect("ftp.lolipop.jp")
    ftp.login(os.environ["FTP_USERNAME"], os.environ["FTP_PASSWORD"])
    ftp.prot_p()
    ftp.cwd("/kansai")
    return ftp


def read(page):
    data = io.BytesIO()
    with connect() as ftp:
        ftp.retrbinary("RETR " + page, data.write)
    return data.getvalue()


def write(page, data, expected):
    require(allowed_point(page), "Invalid page")
    # Never truncate the live path. A server refusing rename-over-existing fails closed.
    temp = ".ks-" + uuid.uuid4().hex + ".html"
    with connect() as ftp:
        staged = io.BytesIO()
        live = io.BytesIO()
        try:
            ftp.storbinary("STOR " + temp, io.BytesIO(data))
            ftp.retrbinary("RETR " + temp, staged.write)
            require(staged.getvalue() == data, "Staging failed")
            ftp.retrbinary("RETR " + page, live.write)
            require(live.getvalue() == expected, "Concurrent edit")
            ftp.rename(temp, page)
        except Exception:
            # Only remove our own unpredictable staging name, never a live path.
            # A broken connection may prevent cleanup; preserve the original failure.
            try:
                ftp.delete(temp)
            except Exception:
                print("Staging cleanup could not be verified; check the generated temporary file before retrying",
                      file=sys.stderr)
            raise


def public_matches(page, data):
    url = "https://kansai.rss7.net/" + page
    for attempt in range(3):
        try:
            with urlopen(url + "?ks_verify=" + str(time.time_ns()), timeout=15) as r:
                if r.geturl().split("?")[0] == url and r.read(len(data)+1) == data:
                    return True
        except OSError:
            pass
        time.sleep(2)
    return False


def inspect_live(page, target):
    """Read public HTML only; report hashes, never raw content or writes."""
    require(allowed_point(page), "Invalid page")
    live = read(page)
    require(b"<html" in live.lower() and b"</html>" in live.lower()
            and b"<?php" not in live.lower(), "Invalid public HTML")
    require(public_matches(page, live), "FTPS and HTTPS disagree")
    return {"path": page, "live_sha256": hashlib.sha256(live).hexdigest(),
            "git_sha256": hashlib.sha256(target).hexdigest(),
            "bytes": len(live), "main_matches": live == target}


def inspect_pages(page, apply, commit=None, run_id=None):
    require(not apply, "Live inspection never writes")
    require(page == "all" or allowed_point(page), "Invalid page")
    results = []
    failed = False
    for name in sorted(PAGES) if page == "all" else [page]:
        try:
            target = Path(name).read_bytes()
            row = inspect_live(name, target)
            if row["main_matches"] and commit and run_id:
                row["verified_record_candidate"] = candidate(name, PAGES, commit, target, run_id)
            results.append(row)
        except Exception:
            # Never expose credentials, responses or HTML in diagnostics.
            results.append({"path": name, "status": "inspection_failed"})
            failed = True
    return results, failed


def release(page, previous, target, apply):
    require(allowed_point(page), "Invalid page")
    for data in (previous, target):
        require(b"<html" in data.lower() and b"</html>" in data.lower()
                and b"<?php" not in data.lower(), "Invalid HTML")
    backup = read(page)
    if backup == target:
        require(public_matches(page, backup), "FTPS and HTTPS disagree: no changes")
        return "Already current and publicly verified"
    require(backup == previous, "Production drift: publish blocked. No changes")
    require(public_matches(page, backup), "FTPS and HTTPS disagree: no changes")
    if not apply:
        return "Preflight passed. No changes"
    require(read(page) == backup, "Concurrent edit: stop")
    write(page, target, backup)
    try:
        require(read(page) == target and public_matches(page, target), "Verification failed")
    except Exception:
        current = read(page)
        if current == target:
            write(page, backup, target)
            require(read(page) == backup, "Recovery failed")
            require(public_matches(page, backup), "Recovery bytes restored but public verification failed; manual review required")
            raise RuntimeError("Publication failed. Previous bytes restored") from None
        require(current == backup, "Unknown or partial live version: manual recovery required")
        raise RuntimeError("Publication failed. Original bytes present") from None
    return "Published and verified"


if __name__ == "__main__":
    page = os.environ["PAGE"]
    baseline = os.environ.get("BASELINE_SOURCE", "previous_git")
    apply = os.environ.get("APPLY") == "true"
    if baseline == "inspect_live":
        require(not apply, "Live inspection never writes")
        require(page == "all" or allowed_point(page), "Invalid page")
        if sys.argv[1:] == ["prepare"]:
            print("Read-only live inspection prepared; no previous Git version required")
        else:
            commit = os.environ.get("GITHUB_SHA")
            run = os.environ.get("GITHUB_RUN_ID")
            results, failed = inspect_pages(page, apply, commit, int(run) if run else None)
            lines = ["LIVE_INSPECTION " + json.dumps(row, sort_keys=True) for row in results]
            for line in lines:
                print(line)
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                    summary.write("\n".join(lines) + "\n")
            if failed:
                sys.exit("One or more read-only inspections failed; no writes")
            if any(not row["main_matches"] for row in results):
                sys.exit("Production drift found in read-only inspection; no writes")
        sys.exit(0)
    require(allowed_point(page), "Invalid page")
    prior = Path(os.environ["RUNNER_TEMP"]) / "ks-prior.html"
    if sys.argv[1:] == ["prepare"]:
        prepare(page, prior, baseline, apply)
    else:
        try:
            require(not apply or baseline == "last_verified",
                    "Publish requires a verified last-published record")
            target = Path(page).read_bytes()
            result = release(page, prior.read_bytes(), target, apply)
            print(result)
            # Only an exact verified current Git target earns a record candidate.
            # Record metadata must be reviewed and committed via a separate PR.
            if result in ("Already current and publicly verified", "Published and verified"):
                commit = os.environ.get("GITHUB_SHA")
                run_id = os.environ.get("GITHUB_RUN_ID")
                if commit and run_id:
                    record = candidate(page, PAGES, commit, target, int(run_id))
                    line = "VERIFIED_RECORD_CANDIDATE " + json.dumps(record, sort_keys=True)
                    print(line)
                    if os.environ.get("GITHUB_STEP_SUMMARY"):
                        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                            summary.write("\n" + line + "\n")
        except RuntimeError as error:
            sys.exit(str(error))
        except Exception:
            sys.exit("FTPS or verification error. Check live state before retrying")
