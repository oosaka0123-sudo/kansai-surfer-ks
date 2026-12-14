#!/usr/bin/env python3
"""Tests for scripts/daily_links_tag.py (widget tag on the blog list and spot pages)."""
import io
import os
from contextlib import redirect_stdout
import pathlib
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
TAG = runpy.run_path(str(HERE / "daily_links_tag.py"))
BLOG = ('<?php $posts = []; ?><!DOCTYPE html><html><head><title>t</title></head><body>'
        '<div id="postGrid"><?php foreach ($posts as $p): ?><a><?= $p ?></a><?php endforeach; ?></div>\n</body></html>\n')


class PatchTest(unittest.TestCase):
    def test_adds_one_line_and_is_idempotent(self):
        page = "<html><body><p>x</p>\n</body></html>"
        once = TAG["patch"](page, "isonoura.html")
        self.assertIn('<script defer src="/daily/ks-daily-links.js" data-ks-daily="spot:isonoura"></script>\n</body>', once)
        self.assertEqual(TAG["patch"](once, "isonoura.html"), once)
        self.assertEqual(once.replace(TAG["tag"]("spot:isonoura"), ""), page)

    def test_blog_mode_and_php_guard(self):
        out = TAG["patch"](BLOG, "blog/index.php")
        self.assertIn('data-ks-daily="blog"', out)
        with self.assertRaises(TAG["TagError"]):
            TAG["patch"]("<?php echo \"</body>\";", "blog/index.php")

    def test_refuses_unexpected_markup(self):
        with self.assertRaises(TAG["TagError"]):
            TAG["patch"]("<body></body><body></body>", "ikumi.html")
        with self.assertRaises(TAG["TagError"]):
            TAG["patch"]("<body>no end", "ikumi.html")
        with self.assertRaises(TAG["TagError"]):
            TAG["patch"]('<script src="/daily/ks-daily-links.js" data-ks-daily="blog"></script></body>', "ikumi.html")

    def test_repository_spot_pages_accept_the_tag(self):
        # The repository copies stay untouched (other guarded workflows pin their bytes);
        # production is tagged by `publish`. This checks the patch fits each page.
        for key in TAG["SPOT_PAGES"]:
            text = (REPO / f"{key}.html").read_text(encoding="utf-8")
            out = TAG["patch"](text, f"{key}.html")
            self.assertEqual(out.count(TAG["tag"](f"spot:{key}")), 1, key)

    @unittest.skipUnless(shutil.which("php"), "php not installed")
    def test_php_lint(self):
        self.assertTrue(TAG["php_ok"](TAG["patch"](BLOG, "blog/index.php").encode()))


class PublishTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.backup = pathlib.Path(td.name)
        env = patch.dict(os.environ, {"GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.main = runpy.run_path(str(HERE / "daily_links_tag.py"))
        g = self.main["publish"].__globals__
        self.files = {name: (BLOG if name.endswith(".php") else f"<html><body>{name}\n</body></html>").encode()
                      for name in g["TARGETS"]}
        self.stale = set()
        self.uploads = []
        ftp = MagicMock()
        ftp.__enter__.return_value = ftp
        ftp.__exit__.return_value = False

        def replace(conn, name, expected, content, stage):
            self.assertEqual(self.files[name], expected)
            self.uploads.append(stage)
            self.files[name] = content

        def public(path):
            name = path[1:]
            if name in self.stale:
                return self.original[name]
            body = self.files[name]
            if name.endswith(".php"):  # rendered output: PHP blocks gone
                return body.replace(b"<?php $posts = []; ?>", b"")
            return body
        g.update(connect=lambda: ftp, read_file=lambda conn, name: self.files[name], public=public,
                 replace=replace, php_ok=lambda b: True)
        g["time"] = MagicMock()
        self.original = dict(self.files)
        self.take_backup = self.main["take_backup"]
        self.publish = self.main["publish"]

    def backup_and_publish(self):
        self.take_backup(self.backup)
        return self.publish(self.backup)

    def test_tags_everything_then_nothing(self):
        self.assertEqual(self.backup_and_publish(), 0)
        self.assertEqual(len(self.uploads), 10)
        for name, body in self.files.items():
            self.assertEqual(body.count(b"/daily/ks-daily-links.js"), 1, name)
        self.assertEqual((self.backup / "blog__index.php").read_bytes(), self.original["blog/index.php"])
        self.assertEqual(len((self.backup / "SHA256SUMS").read_text().splitlines()), 10)
        self.uploads.clear()
        self.assertEqual(self.backup_and_publish(), 0)
        self.assertEqual(self.uploads, [])

    def test_live_mismatch_restores_only_that_page(self):
        self.stale.add("hakuto.html")
        self.assertEqual(self.backup_and_publish(), 1)
        self.assertEqual(self.files["hakuto.html"], self.original["hakuto.html"])
        self.assertIn(b"ks-daily-links.js", self.files["isonoura.html"])
        self.assertIn(b"ks-daily-links.js", self.files["blog/index.php"])

    def test_bad_page_is_left_alone(self):
        self.files["ikumi.html"] = self.original["ikumi.html"] = b"<html>no body end</html>"
        self.assertEqual(self.backup_and_publish(), 1)
        self.assertEqual(self.files["ikumi.html"], b"<html>no body end</html>")
        self.assertEqual(len(self.uploads), 9)

    def test_no_backup_changes_nothing(self):
        with self.assertRaises(self.main["TagError"]):
            self.publish(self.backup)
        self.assertEqual(self.uploads, [])

    def test_backup_fails_before_any_write(self):
        g = self.publish.__globals__
        def broken(conn, name):
            if name == "takahama.html":
                raise OSError("read failed")
            return self.files[name]
        g["read_file"] = broken
        with self.assertRaises(OSError):
            self.take_backup(self.backup)
        self.assertEqual(self.uploads, [])
        with self.assertRaises(self.main["TagError"]):
            self.publish(self.backup)
        self.assertEqual(self.uploads, [])

    def test_page_changed_after_backup_is_skipped(self):
        self.take_backup(self.backup)
        self.files["irago.html"] = self.original["irago.html"] = b"<html><body>edited\n</body></html>"
        self.assertEqual(self.publish(self.backup), 1)
        self.assertEqual(self.files["irago.html"], b"<html><body>edited\n</body></html>")
        self.assertEqual(len(self.uploads), 9)

    def test_restore_is_checked_over_https(self):
        g = self.publish.__globals__
        # komatsu: HTTPS keeps serving a stale copy, even after the restore.
        self.take_backup(self.backup)
        first = {"done": False}
        def public(path):
            name = path[1:]
            if name == "komatsu.html":
                if not first["done"]:
                    first["done"] = True
                    return self.original[name]
                return b"stale cdn copy"
            body = self.files[name]
            return body.replace(b"<?php $posts = []; ?>", b"") if name.endswith(".php") else body
        g["public"] = public
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.publish(self.backup), 1)
        self.assertEqual(self.files["komatsu.html"], self.original["komatsu.html"])
        self.assertIn("HTTPS still differs", out.getvalue())


class StagingTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"GITHUB_RUN_ID": "77", "GITHUB_RUN_ATTEMPT": "2"})
        env.start()
        self.addCleanup(env.stop)
        self.mod = runpy.run_path(str(HERE / "daily_links_tag.py"))

    def test_php_staging_keeps_php_suffix(self):
        name = self.mod["stage_name"]
        self.assertEqual(name("blog/index.php"), "blog/.ks-daily-tag-77-2-stage-index.php")
        self.assertEqual(name("blog/index.php", "rollback"), "blog/.ks-daily-tag-77-2-rollback-index.php")
        self.assertEqual(name("isonoura.html"), ".ks-daily-tag-77-2-stage-isonoura.tmp")
        for kind in ("stage", "rollback"):
            self.assertTrue(name("blog/index.php", kind).endswith(".php"))

    def fake_ftp(self, files):
        ftp = MagicMock()
        ftp.storbinary.side_effect = lambda cmd, buf: files.__setitem__(cmd[5:], buf.read())
        ftp.mlsd.side_effect = lambda folder: [(n.rpartition("/")[2], {}) for n in files
                                                if n.rpartition("/")[0] == ("" if folder == "." else folder)]
        ftp.delete.side_effect = lambda n: files.pop(n)
        ftp.rename.side_effect = lambda a, b: files.__setitem__(b, files.pop(a))
        return ftp

    def run_replace(self, exposed):
        g = self.mod["replace"].__globals__
        files = {"blog/index.php": b"old"}
        g["read_file"] = lambda conn, n: files[n]
        g["source_exposed"] = lambda path: exposed
        ftp = self.fake_ftp(files)
        stage = self.mod["stage_name"]("blog/index.php")
        return files, ftp, stage

    def test_exposed_php_stage_is_removed_and_nothing_changes(self):
        files, ftp, stage = self.run_replace(exposed=True)
        with self.assertRaises(self.mod["TagError"]):
            self.mod["replace"](ftp, "blog/index.php", b"old", b"new", stage)
        self.assertEqual(files, {"blog/index.php": b"old"})

    def test_hidden_php_stage_is_promoted(self):
        files, ftp, stage = self.run_replace(exposed=False)
        self.mod["replace"](ftp, "blog/index.php", b"old", b"new", stage)
        self.assertEqual(files, {"blog/index.php": b"new"})

    def test_source_check_reads_https(self):
        g = self.mod["source_exposed"].__globals__
        def fake(body=None, error=None):
            def opener(req, timeout, context):
                if error:
                    raise error
                res = MagicMock()
                res.__enter__.return_value = res
                res.read.return_value = body
                return res
            return opener
        HTTPError = g["HTTPError"]
        g["urlopen"] = fake(body=b"<?php echo 1;")
        self.assertTrue(self.mod["source_exposed"]("blog/x.php"))
        g["urlopen"] = fake(body=b"<html>rendered</html>")
        self.assertFalse(self.mod["source_exposed"]("blog/x.php"))
        g["urlopen"] = fake(error=HTTPError("u", 403, "Forbidden", None, None))
        self.assertFalse(self.mod["source_exposed"]("blog/x.php"))
        g["urlopen"] = fake(error=TimeoutError())
        self.assertTrue(self.mod["source_exposed"]("blog/x.php"))


class WidgetTest(unittest.TestCase):
    def test_widget_syntax(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        subprocess.run(["node", "--check", str(HERE / "daily_links.js")], check=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
