#!/usr/bin/env python3
"""Tests for scripts/daily_blog_image.py (one Gemini image per day, SVG fallback)."""
import base64
import io
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import daily_blog as db  # noqa: E402
import daily_blog_image as hi  # noqa: E402

FIX = pathlib.Path(__file__).resolve().parent / "fixtures" / "daily-blog"
POST = FIX / "claude" / "2026-12-11.md"

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


def png(width=1344, height=768):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (20, 60, 90)).save(buf, "PNG")
    return buf.getvalue()


LISTING = """/kansai/daily/
/kansai/daily/index.html
/kansai/daily/2026-12-10/
/kansai/daily/2026-12-10/hero-attempt.txt
/kansai/daily/2026-12-11/hero.jpg
/kansai/daily/2026-12-11/hero-attempt.txt
/kansai/daily/2026-12-11/gpt/index.html
/kansai/daily/x/2026-12-09/hero.jpg.bak
"""


class PlanTest(unittest.TestCase):
    def test_listing(self):
        images, attempted = hi.parse_listing(LISTING)
        self.assertEqual(images, {"2026-12-11"})
        self.assertEqual(attempted, {"2026-12-10", "2026-12-11"})

    def test_generate_only_once_and_only_with_a_post(self):
        self.assertTrue(hi.should_generate("2026-12-11", FIX / "claude", ""))
        self.assertFalse(hi.should_generate("2026-12-11", FIX / "claude", LISTING))
        self.assertFalse(hi.should_generate("2026-12-12", FIX / "claude", ""))
        failed_only = "/kansai/daily/2026-12-11/hero-attempt.txt\n"
        self.assertFalse(hi.should_generate("2026-12-11", FIX / "claude", failed_only))

    def test_plan_command(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        (tmp / "l.txt").write_text(LISTING, encoding="utf-8")
        hi.main(["plan", "--listing", str(tmp / "l.txt"), "--posts-dir", str(FIX / "claude"),
                 "--today", "2026-12-11", "--dates-out", str(tmp / "d.txt")])
        self.assertEqual((tmp / "d.txt").read_text(encoding="utf-8"), "2026-12-11\n")


class PromptTest(unittest.TestCase):
    def test_prompt_has_no_text_rule_and_season(self):
        post = db.parse(POST.read_text(encoding="utf-8"), POST.name)
        prompt = hi.build_prompt(post)
        self.assertIn("winter", prompt)
        self.assertIn("No text", prompt)
        self.assertNotIn("{", prompt)


@unittest.skipIf(Image is None, "Pillow not installed")
class GenerateTest(unittest.TestCase):
    def setUp(self):
        self.out = pathlib.Path(tempfile.mkdtemp()) / "2026-12-11" / "hero.jpg"

    def test_success_writes_small_jpeg(self):
        calls = []

        def fake(key, prompt):
            calls.append(prompt)
            return png()

        self.assertTrue(hi.generate(POST, self.out, "k", fetch=fake))
        self.assertEqual(len(calls), 1)
        data = self.out.read_bytes()
        self.assertTrue(data.startswith(b"\xff\xd8"))
        self.assertLessEqual(len(data), hi.MAX_BYTES)
        self.assertEqual(Image.open(io.BytesIO(data)).width, hi.WIDTH)

    def test_failures_leave_no_file(self):
        def http_error(key, prompt):
            raise urllib.error.HTTPError(hi.ENDPOINT, 429, "quota", {}, None)

        for fetch in (http_error, lambda k, p: b"not an image", lambda k, p: png(100, 100)):
            self.assertFalse(hi.generate(POST, self.out, "k", fetch=fetch))
            self.assertFalse(self.out.exists())

    def test_extract_image(self):
        raw = png()
        res = {"candidates": [{"content": {"parts": [{"text": "hi"},
               {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(raw).decode()}}]}}]}
        self.assertEqual(hi.extract_image(json.loads(json.dumps(res))), raw)
        with self.assertRaises(ValueError):
            hi.extract_image({"candidates": [{"content": {"parts": [{"text": "no"}]}}]})

    def test_missing_key_is_a_fallback_not_a_call(self):
        import os
        old = os.environ.pop("GEMINI_API_KEY", None)
        try:
            self.assertEqual(hi.main(["generate", "--post", str(POST), "--out", str(self.out)]), 2)
        finally:
            if old is not None:
                os.environ["GEMINI_API_KEY"] = old
        self.assertFalse(self.out.exists())


class BuildTest(unittest.TestCase):
    def test_svg_fallback_without_image(self):
        out = pathlib.Path(tempfile.mkdtemp())
        db.build(FIX / "claude", FIX / "gpt", out)
        page = (out / "2026-12-11/index.html").read_text(encoding="utf-8")
        self.assertIn("<svg class=\"hero-svg\"", page)
        figure = page.split("<figure class=\"hero\">", 1)[1].split("</figure>", 1)[0]
        self.assertNotIn("<script", figure)
        self.assertIn("class=\"top-bar\"", page)  # site shell from #285 stays
        self.assertNotIn("og:image", page)

    def test_new_image_is_copied_and_shown_on_both_versions(self):
        out = pathlib.Path(tempfile.mkdtemp())
        imgs = pathlib.Path(tempfile.mkdtemp())
        (imgs / "2026-12-11").mkdir()
        (imgs / "2026-12-11/hero.jpg").write_bytes(b"\xff\xd8x")
        (imgs / "2026-12-11/hero-attempt.txt").write_text("attempted\n")
        (imgs / "2026-01-01").mkdir()
        (imgs / "2026-01-01/hero.jpg").write_bytes(b"\xff\xd8x")  # no post that day: ignored
        written = db.build(FIX / "claude", FIX / "gpt", out, imgs)
        self.assertIn("2026-12-11/hero.jpg", written)
        self.assertIn("2026-12-11/hero-attempt.txt", written)
        self.assertFalse((out / "2026-01-01").exists())
        for rel in ("2026-12-11/index.html", "2026-12-11/gpt/index.html"):
            page = (out / rel).read_text(encoding="utf-8")
            self.assertIn("src=\"/daily/2026-12-11/hero.jpg\"", page)
            self.assertIn("og:image\" content=\"https://kansai.rss7.net/daily/2026-12-11/hero.jpg", page)
            self.assertIn(hi.CAPTION, page)
            self.assertNotIn("hero-svg", page)

    def test_image_already_on_server(self):
        out = pathlib.Path(tempfile.mkdtemp())
        written = db.build(FIX / "claude", FIX / "gpt", out, None, {"2026-12-11"})
        self.assertNotIn("2026-12-11/hero.jpg", written)
        page = (out / "2026-12-11/index.html").read_text(encoding="utf-8")
        self.assertIn("src=\"/daily/2026-12-11/hero.jpg\"", page)



if __name__ == "__main__":
    unittest.main()
