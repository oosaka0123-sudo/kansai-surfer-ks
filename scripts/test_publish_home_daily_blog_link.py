import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
BASE = '<section class="main-forecast-section">\n  <h2>\n    今日の波と明日の予想\n  </h2>\n  <div id="forecastTwoCards"></div>\n</section>'
LIVE = subprocess.run(
    ["node", "-e", "process.stdout.write(require('./scripts/patch-home-blog-maintenance-note.cjs').patch(require('fs').readFileSync(0,'utf8')))"],
    input=BASE.encode(), capture_output=True, check=True, cwd=HERE.parent).stdout


DAILY = ('<header class="top-bar"></header><main><h1>関西サーフ日誌</h1>'
         '<a href="/daily/2026-12-12/">x</a></main><footer></footer>').encode()


class LinkRelease(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        env = patch.dict(os.environ, {"RUNNER_TEMP": td.name})
        env.start()
        self.addCleanup(env.stop)
        os.chdir(HERE.parent)
        self.main = runpy.run_path(str(HERE / "publish-home-daily-blog-link.py"))["main"]
        scope = self.main.__globals__
        self.state, self.uploads, self.fail_https = LIVE, [], False
        self.daily = DAILY
        ftp = Mock()
        ftp.__enter__ = Mock(return_value=ftp)
        ftp.__exit__ = Mock(return_value=False)

        def replace(conn, old, new, stage):
            self.assertEqual(self.state, old)
            self.uploads.append(stage)
            self.state = new
        scope.update(connect=lambda: ftp, read_file=lambda conn, path: self.state,
                     public=lambda path: self.daily if path == "/daily/" else (LIVE if self.fail_https else self.state),
                     replace=replace, stage_id=lambda: ".test")
        sleep = patch.object(scope["time"], "sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def test_swap_notice_for_link(self):
        self.main("prepare")
        self.assertEqual(self.uploads, [])
        self.main("publish")
        self.assertEqual(self.uploads, [".test"])
        self.assertIn('id="dailyBlogLink"'.encode(), self.state)
        self.assertNotIn("メンテナンス中".encode(), self.state)

    def test_second_run_does_nothing(self):
        self.main("prepare")
        self.main("publish")
        patched = self.state
        self.setUp()
        self.state = patched
        self.main("prepare")
        self.main("publish")
        self.assertEqual(self.uploads, [])
        self.assertEqual(self.state, patched)

    def test_https_failure_restores_original(self):
        self.main("prepare")
        self.fail_https = True
        with self.assertRaises(RuntimeError):
            self.main("publish")
        self.assertEqual(self.uploads, [".test", ".test.rollback"])
        self.assertEqual(self.state, LIVE)

    def test_daily_not_live_blocks_before_upload(self):
        self.daily = b"<html>old white page</html>"
        with self.assertRaises(RuntimeError):
            self.main("prepare")
        self.assertEqual(self.uploads, [])
        self.assertEqual(self.state, LIVE)

    def test_publish_refuses_without_confirmed_backup(self):
        self.main("prepare")
        (Path(os.environ["RUNNER_TEMP"]) / "ks-home-daily-link" / "backup.ok").unlink()
        with self.assertRaises(RuntimeError):
            self.main("publish")
        self.assertEqual(self.uploads, [])

    def test_rollback_is_checked_over_https(self):
        self.main("prepare")
        # After the first upload HTTPS serves something else, before and after the FTPS rollback.
        def public(path):
            if path == "/daily/":
                return self.daily
            return b"stale" if self.uploads else self.state
        self.main.__globals__["public"] = public
        with self.assertRaises(RuntimeError) as ctx:
            self.main("publish")
        self.assertIn("HTTPS", str(ctx.exception))
        self.assertEqual(self.state, LIVE)

    def test_changed_notice_blocks_before_upload(self):
        self.state = LIVE.replace("記事の更新が遅れる".encode(), "記事が遅れる".encode())
        self.fail_https = False
        with self.assertRaises(Exception):
            self.main("prepare")
        self.assertEqual(self.uploads, [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
