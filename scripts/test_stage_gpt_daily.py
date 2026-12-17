import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from stage_gpt_daily import stage
import daily_blog


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.m = dict(date="2026-12-17", slot="morning", checked_at="2026-12-17T07:30:00+09:00",
                      search_model="GPT-6.2 Astra", ranking_status="held",
                      osaka_weather="Osaka: rain in the morning.",
                      sources=["https://www.jma.go.jp/"])
        self.a = dict(model="claude-haiku-5-5", response_id="synthetic-test-receipt",
                      updated_at="2026-12-17T07:45:00+09:00", title="Morning notes for Kansai",
                      body=self.m["osaka_weather"] + "\n\n" +
                      "The beach reports could not be independently verified. " * 5)
        self.a["material_sha256"] = hashlib.sha256(
            json.dumps(self.m, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)

    def test_accept_and_refuse_duplicate(self):
        path = stage(self.m, self.a, self.out)
        raw = path.read_text(encoding="utf-8")
        self.assertEqual(path.name, "2026-12-17.md")
        post = daily_blog.parse(raw, path.name)
        self.assertNotIn("https://", post["body"])
        self.assertEqual(post["sources"], "https://www.jma.go.jp/")
        with self.assertRaises(FileExistsError):
            stage(self.m, self.a, self.out)
        self.assertEqual(path.read_text(encoding="utf-8"), raw)

    def test_fail_closed(self):
        for key, val in (("model", "fallback"), ("updated_at", "2026-12-16T19:30:00+09:00"),
                         ("material_sha256", "wrong"), ("body", self.a["body"] + " BEST9"),
                         ("response_id", "")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                stage(self.m, dict(self.a, **{key: val}), self.out)
        for altered in (dict(self.m, slot="evening"), dict(self.m, search_model="unknown")):
            with self.assertRaises(ValueError):
                stage(altered, self.a, self.out)
        self.assertEqual(list(self.out.iterdir()), [])