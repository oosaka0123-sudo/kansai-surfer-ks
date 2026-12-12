import importlib.util
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("publisher", Path(__file__).with_name("publish-home-forecast-slots.py"))
publisher = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, {"RUNNER_TEMP": "/tmp"}):
    spec.loader.exec_module(publisher)

class DualMorningTest(unittest.TestCase):
    def setUp(self):
        today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
        self.claude = {"slug": today + "-wave-today-" + today.replace("-", ""), "date": today}
        self.gpt = {"slug": today + "-gpt-wave-brief", "date": today, "status": "published"}

    def check_posts(self, rows, live_error=None):
        def fake_open(request, **kwargs):
            response = Mock()
            response.geturl.return_value = request.full_url
            response.status = 200
            response.read.return_value = json.dumps(rows).encode()
            wrapper = Mock()
            wrapper.__enter__ = Mock(return_value=response)
            wrapper.__exit__ = Mock(return_value=False)
            return wrapper
        with patch.object(publisher, "urlopen", side_effect=fake_open), \
             patch.object(publisher, "public", side_effect=live_error) as get:
            publisher.require_live_morning_articles()
            return [call.args[0] for call in get.call_args_list]

    def test_both_posts_checked(self):
        self.assertEqual(self.check_posts([self.claude, self.gpt]),
                         ["/blog/posts/" + row["slug"] + ".php" for row in [self.claude, self.gpt]])

    def test_missing_draft_wrong_date_duplicate_and_custom_link_rejected(self):
        for rows in ([self.claude], [self.gpt], [self.claude, self.gpt, self.gpt],
                     [self.claude, dict(self.gpt, status="draft")],
                     [self.claude, dict(self.gpt, date="2000-01-01")],
                     [self.claude, dict(self.gpt, link="https://other.example")]):
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                self.check_posts(rows)

    def test_nonworking_article_rejected(self):
        with self.assertRaises(RuntimeError):
            self.check_posts([self.claude, self.gpt], RuntimeError("HTTP error"))

    def test_unrelated_homepage_change_rejected(self):
        before = b'<p>old</p>\n<script>async function loadArticles() {}</script>'
        after = b'<p>old</p>\n' + publisher.DUAL_PLACEHOLDER + b'<script>async function loadArticles() { /* updated */ }</script>'
        publisher.assert_dual_output(before, after)
        with self.assertRaises(RuntimeError):
            publisher.assert_dual_output(before, after.replace(b"<p>old", b"<p>changed"))

    def test_maintenance_stays_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(publisher.dual_enabled())

if __name__ == "__main__":
    unittest.main()
