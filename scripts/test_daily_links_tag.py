#!/usr/bin/env python3
"""Tests for scripts/daily_links_tag.py (widget tag on the blog list and spot pages)."""
import os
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
        self.publish = self.main["publish"]

    def test_tags_everything_then_nothing(self):
        self.assertEqual(self.publish(self.backup), 0)
        self.assertEqual(len(self.uploads), 10)
        for name, body in self.files.items():
            self.assertEqual(body.count(b"/daily/ks-daily-links.js"), 1, name)
        self.assertTrue((self.backup / "blog__index.php").exists())
        self.uploads.clear()
        self.assertEqual(self.publish(self.backup), 0)
        self.assertEqual(self.uploads, [])

    def test_live_mismatch_restores_only_that_page(self):
        self.stale.add("hakuto.html")
        self.assertEqual(self.publish(self.backup), 1)
        self.assertEqual(self.files["hakuto.html"], self.original["hakuto.html"])
        self.assertIn(b"ks-daily-links.js", self.files["isonoura.html"])
        self.assertIn(b"ks-daily-links.js", self.files["blog/index.php"])

    def test_bad_page_is_left_alone(self):
        self.files["ikumi.html"] = self.original["ikumi.html"] = b"<html>no body end</html>"
        self.assertEqual(self.publish(self.backup), 1)
        self.assertEqual(self.files["ikumi.html"], b"<html>no body end</html>")
        self.assertEqual(len(self.uploads), 9)


class WidgetTest(unittest.TestCase):
    def test_widget_syntax(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        subprocess.run(["node", "--check", str(HERE / "daily_links.js")], check=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
