from unittest import TestCase, mock
from pathlib import Path
import tempfile
import hashlib
import json
import subprocess
from scripts import ks_release_records as rec
from scripts import ks_point_release as ks

PAGE = "ikumi.html"
COMMIT = "a" * 40
BODY = b"<html>known</html>"
VALID = {"commit": COMMIT, "sha256": hashlib.sha256(BODY).hexdigest(), "run_id": 42}

class RecordTests(TestCase):
    def setup_manifest(self, d, page_record=VALID):
        p = Path(d) / "records.json"
        p.write_text(json.dumps({"schema": 1, "pages": {PAGE: page_record}}))
        return p

    def test_good_record_and_git_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.setup_manifest(d)
            with mock.patch.object(rec.subprocess, "run") as ancestor, \
                    mock.patch.object(rec.subprocess, "check_output", return_value=BODY) as show:
                self.assertEqual(rec.verified_baseline(PAGE, ks.PAGES, p), BODY)
                self.assertEqual(ancestor.call_args.args[0], ["git", "merge-base", "--is-ancestor", COMMIT, "HEAD"])
                self.assertEqual(show.call_args.args[0], ["git", "show", COMMIT+":"+PAGE])

    def test_missing_and_wrong_record_block(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "records.json"
            p.write_text('{"schema":1,"pages":{}}')
            with self.assertRaisesRegex(RuntimeError, "record missing"):
                rec.record_for(PAGE, ks.PAGES, p)
            for bad in [{**VALID, "commit": "main"}, {**VALID, "sha256": "abc"}, {**VALID, "run_id": 0}]:
                self.setup_manifest(d, bad)
                with self.assertRaisesRegex(RuntimeError, "Invalid"):
                    rec.record_for(PAGE, ks.PAGES, p)
            self.setup_manifest(d)
            with self.assertRaisesRegex(RuntimeError, "Invalid record path"):
                rec.record_for("../admin/config.php", ks.PAGES, p)

    def test_digest_and_ancestry_mismatch_block(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.setup_manifest(d)
            with mock.patch.object(rec.subprocess, "run"), \
                    mock.patch.object(rec.subprocess, "check_output", return_value=b"other"):
                with self.assertRaisesRegex(RuntimeError, "digest"):
                    rec.verified_baseline(PAGE, ks.PAGES, p)
            with mock.patch.object(rec.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "git")):
                with self.assertRaisesRegex(RuntimeError, "ancestor"):
                    rec.verified_baseline(PAGE, ks.PAGES, p)

    def test_previous_git_never_publishes(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "prior.html"
            with mock.patch.object(ks.subprocess, "check_output") as git:
                with self.assertRaisesRegex(RuntimeError, "requires"):
                    ks.prepare(PAGE, target, "previous_git", True)
                git.assert_not_called()
            self.assertFalse(target.exists())

    def test_prepare_record_and_candidate_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "prior.html"
            with mock.patch.object(ks, "verified_baseline", return_value=BODY):
                ks.prepare(PAGE, target, "last_verified", True)
            self.assertEqual(target.read_bytes(), BODY)
            out = rec.candidate(PAGE, ks.PAGES, COMMIT, BODY, 42)
            self.assertEqual(out, {"path": PAGE, **VALID})
            self.assertNotIn("body", out)
