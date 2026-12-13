#!/usr/bin/env python3
"""Tests for scripts/daily_blog.py (Claude/GPT daily blog side by side)."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import daily_blog as db  # noqa: E402

FIX = pathlib.Path(__file__).resolve().parent / "fixtures" / "daily-blog"
GOOD = (FIX / "claude" / "2026-12-11.md").read_text(encoding="utf-8")


def problems(text, name="2026-12-11.md"):
    return db.validate(db.parse(text, name), name)


class ValidateTest(unittest.TestCase):
    def test_fixture_is_valid(self):
        self.assertEqual(problems(GOOD), [])

    def test_missing_required_field(self):
        with self.assertRaises(db.PostError):
            db.parse(GOOD.replace("place: ", "spot: "), "2026-12-11.md")

    def test_file_name_must_match_date(self):
        self.assertTrue(any("file name" in p for p in problems(GOOD, "2026-12-12.md")))

    def test_updated_at_needs_timezone_and_not_before_date(self):
        self.assertTrue(problems(GOOD.replace("+09:00", "")))
        self.assertTrue(problems(GOOD.replace("2026-12-11T06:50", "2026-12-10T06:50")))

    def test_url_and_html_only_in_sources(self):
        self.assertTrue(problems(GOOD.replace("## 一言", "## 一言\nhttps://example.com")))
        self.assertTrue(problems(GOOD.replace("## 一言", "## 一言\n<script>x</script>")))

    def test_invented_experience_rejected(self):
        self.assertTrue(problems(GOOD.replace("## 一言", "## 一言\n今朝海に行ってきました。")))

    def test_sources_required(self):
        self.assertTrue(problems(GOOD.split("---sources---")[0] + "---sources---\n"))

    def test_body_length(self):
        head = GOOD.split("## 今朝のまとめ")[0]
        self.assertTrue(problems(head + "短い本文\n---sources---\n- x"))


class ClaudeSectionsTest(unittest.TestCase):
    BODY = ("## 今日のおすすめ順位\n1. 伊良湖：モモ〜コシ（目安）\n\n"
            "## 実測の波\n- 潮岬沖：有義波高1.2m（12/14 6時、国土交通省 港湾局の観測）\n\n"
            "## サーフィンニュース\n- WSL パイプ・マスターズが再開予定\n")

    def post(self, body):
        return {"body": body}

    def test_full_sections_pass(self):
        self.assertEqual(db.claude_sections(self.post(self.BODY), "x.md"), [])

    def test_unconfirmed_sections_may_say_later(self):
        body = self.BODY.replace("- 潮岬沖：有義波高1.2m（12/14 6時、国土交通省 港湾局の観測）", "後日更新")
        body = body.replace("- WSL パイプ・マスターズが再開予定", "後日更新")
        self.assertEqual(db.claude_sections(self.post(body), "x.md"), [])

    def test_missing_or_empty_section_fails(self):
        self.assertTrue(db.claude_sections(self.post(self.BODY.replace("## サーフィンニュース", "## 話題")), "x.md"))
        self.assertTrue(db.claude_sections(self.post(self.BODY.replace("- 潮岬沖：有義波高1.2m（12/14 6時、国土交通省 港湾局の観測）", "")), "x.md"))

    def test_estimates_not_allowed_in_observed(self):
        body = self.BODY.replace("有義波高1.2m", "コシ（目安）")
        self.assertTrue(db.claude_sections(self.post(body), "x.md"))

    def test_default_validate_unchanged(self):
        # GPT posts and older posts are not held to the Claude sections.
        self.assertEqual(problems(GOOD), [])


class BuildTest(unittest.TestCase):
    def build(self, gpt=True):
        out = pathlib.Path(tempfile.mkdtemp())
        gpt_dir = FIX / "gpt" if gpt else out / "none"
        written = db.build(FIX / "claude", gpt_dir, out)
        return out, written

    def test_side_by_side_pages_and_links(self):
        out, written = self.build()
        self.assertEqual(written, ["2026-12-11/gpt/index.html", "2026-12-11/index.html", "index.html"])
        claude = (out / "2026-12-11/index.html").read_text(encoding="utf-8")
        gpt = (out / "2026-12-11/gpt/index.html").read_text(encoding="utf-8")
        index = (out / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/daily/2026-12-11/gpt/">同じ日のGPT版を読む', claude)
        self.assertIn('href="/daily/2026-12-11/">同じ日のClaude版を読む', gpt)
        self.assertIn("Claude版", index)
        self.assertIn("GPT版", index)
        self.assertIn('rel="canonical" href="https://kansai.rss7.net/daily/2026-12-11/gpt/"', gpt)

    def test_sources_and_estimate_note(self):
        out, _ = self.build()
        page = (out / "2026-12-11/index.html").read_text(encoding="utf-8")
        self.assertNotIn("jma.go.jp", page)
        self.assertIn("実測ではありません", page)
        self.assertIn("後日更新", page)

    def test_claude_only_has_no_dead_link(self):
        out, written = self.build(gpt=False)
        self.assertEqual(written, ["2026-12-11/index.html", "index.html"])
        self.assertNotIn("/gpt/", (out / "2026-12-11/index.html").read_text(encoding="utf-8"))

    def test_gpt_only_has_no_dead_claude_link(self):
        with tempfile.TemporaryDirectory() as directory:
            out = pathlib.Path(directory)
            written = db.build(out / "no-claude", FIX / "gpt", out)
            self.assertEqual(written, ["2026-12-11/gpt/index.html", "index.html"])
            page = (out / "2026-12-11/gpt/index.html").read_text(encoding="utf-8")
            self.assertNotIn("同じ日のClaude版を読む", page)
            self.assertIn("GPT版", page)

    def test_both_missing_refuses_to_generate_public_index(self):
        with tempfile.TemporaryDirectory() as directory:
            out = pathlib.Path(directory)
            with self.assertRaisesRegex(db.PostError, "no posts to publish"):
                db.build(out / "no-claude", out / "no-gpt", out)
            self.assertFalse((out / "index.html").exists())

    def test_bad_gpt_post_blocks_build(self):
        bad = pathlib.Path(tempfile.mkdtemp())
        (bad / "2026-12-11.md").write_text(GOOD.replace("place: ", "spot: "), encoding="utf-8")
        with self.assertRaises(db.PostError):
            db.build(FIX / "claude", bad, pathlib.Path(tempfile.mkdtemp()))

    def test_site_shell_and_navy_palette(self):
        out, _ = self.build()
        for rel in ("index.html", "2026-12-11/index.html", "2026-12-11/gpt/index.html"):
            page = (out / rel).read_text(encoding="utf-8")
            self.assertIn('<header class="top-bar">', page)
            self.assertIn("<footer>", page)
            self.assertIn('href="/nami_common.css', page)
            self.assertIn('id="mobileMenu"', page)
            self.assertNotIn("#f6f4ef", page)
            self.assertNotIn("background:#fff", page)
            self.assertNotIn("<?", page)
        index = (out / "index.html").read_text(encoding="utf-8")
        self.assertIn("LATEST", index)
        self.assertIn('href="/daily/2026-12-11/"', index)

    def test_escapes_text(self):
        html_out = db.render_body("## A&B\n- x & y\n段落 & 文")
        self.assertIn("A&amp;B", html_out)
        self.assertIn("<li>x &amp; y</li>", html_out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
