import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

BEFORE = b'<section class="main-forecast-section">\n  <h2>\n    ' + "今日の波と明日の予想".encode() + b'\n  </h2>\n  <div id="forecastTwoCards"></div>\n</section>'

class NoticeRelease(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.env = patch.dict(os.environ, {"RUNNER_TEMP": td.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        script = Path(__file__).with_name("publish-home-blog-maintenance-note.py")
        self.main = runpy.run_path(str(script))["main"]
        scope = self.main.__globals__
        self.state = BEFORE
        self.uploads = []
        self.fail_https = False
        ftp = Mock()
        ftp.__enter__ = Mock(return_value=ftp)
        ftp.__exit__ = Mock(return_value=False)
        def replace(conn, old, new, stage):
            self.assertEqual(self.state, old)
            self.uploads.append(stage)
            self.state = new
        scope.update(connect=lambda: ftp, read_file=lambda conn, path: self.state,
                     public=lambda path: BEFORE if self.fail_https else self.state,
                     replace=replace, stage_id=lambda: ".test")
        sleep = patch.object(scope["time"], "sleep")
        sleep.start()
        self.addCleanup(sleep.stop)
        os.environ["EXPECTED_SHA"] = scope["digest"](BEFORE)

    def test_prepare_and_publish_only_after_preflight(self):
        self.main("prepare")
        self.assertEqual(self.uploads, [])
        self.main("publish")
        self.assertEqual(self.uploads, [".test"])
        self.assertEqual(self.state.count(b'id="blogMaintenanceNotice"'), 1)

    def test_wrong_reviewed_digest_blocks_before_upload(self):
        os.environ["EXPECTED_SHA"] = "0" * 64
        with self.assertRaises(RuntimeError):
            self.main("prepare")
        self.assertEqual(self.state, BEFORE)
        self.assertEqual(self.uploads, [])

    def test_failed_https_readback_restores_original(self):
        self.main("prepare")
        self.fail_https = True
        with self.assertRaises(RuntimeError):
            self.main("publish")
        self.assertEqual(self.uploads, [".test", ".test.rollback"])
        self.assertEqual(self.state, BEFORE)

if __name__ == "__main__":
    unittest.main()
