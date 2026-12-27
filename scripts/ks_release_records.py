"""Validated last-published records for the narrowly scoped KS HTML publisher.

Records contain public-path metadata only. A record is not proof by itself:
the publisher still compares FTPS and HTTPS bytes before any write.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

MANIFEST = Path("docs/ks-last-published-records.json")
HEX_COMMIT = re.compile(r"[0-9a-f]{40}")
HEX_DIGEST = re.compile(r"[0-9a-f]{64}")


def record_for(page, allowed, manifest=MANIFEST):
    if page not in allowed:
        raise RuntimeError("Invalid record path")
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if (set(data) != {"schema", "pages"} or data["schema"] != 1
                or not isinstance(data["pages"], dict)
                or not set(data["pages"]).issubset(allowed)):
            raise ValueError
        rec = data["pages"].get(page)
        if rec is None:
            raise RuntimeError("Verified last-published record missing: publish blocked")
        if (not isinstance(rec, dict) or set(rec) != {"commit", "sha256", "run_id"}
                or not isinstance(rec["commit"], str) or not HEX_COMMIT.fullmatch(rec["commit"])
                or not isinstance(rec["sha256"], str) or not HEX_DIGEST.fullmatch(rec["sha256"])
                or type(rec["run_id"]) is not int or rec["run_id"] <= 0):
            raise ValueError
        return rec
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise RuntimeError("Invalid last-published manifest: publish blocked") from exc


def verified_baseline(page, allowed, manifest=MANIFEST):
    rec = record_for(page, allowed, manifest)
    try:
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", rec["commit"], "HEAD"],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        data = subprocess.check_output(
            ["git", "show", rec["commit"] + ":" + page], stderr=subprocess.DEVNULL
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Recorded source is not an available main ancestor") from exc
    if hashlib.sha256(data).hexdigest() != rec["sha256"]:
        raise RuntimeError("Recorded digest does not match Git source: publish blocked")
    return data


def candidate(page, allowed, commit, data, run_id):
    if (page not in allowed or not HEX_COMMIT.fullmatch(commit)
            or type(run_id) is not int or run_id <= 0):
        raise RuntimeError("Invalid record candidate metadata")
    return {"path": page, "commit": commit,
            "sha256": hashlib.sha256(data).hexdigest(), "run_id": run_id}
