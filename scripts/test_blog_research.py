#!/usr/bin/env python3
"""Offline tests for the KS research -> production blog pipeline.

Covers scripts/blog_research.py (research file -> blog-research.json) and
scripts/patch_auto_wave_today_research.py (production generator patch).
The PHP test runs the patched fixture with the real php binary when available.
"""
import datetime as dt
import importlib.util
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


research = load("research", "blog_research.py")
patcher = load("patcher", "patch_auto_wave_today_research.py")

FIXTURE = ROOT / "scripts" / "fixtures" / "blog-research-sample.md"
DATE = dt.date(2026, 12, 10)
NOW = dt.datetime(2026, 12, 10, 7, 35, tzinfo=research.JST)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.text = FIXTURE.read_text(encoding="utf-8")

    def test_fixture_is_verified(self):
        payload, problems = research.build(self.text, DATE, NOW)
        self.assertEqual(problems, [])
        self.assertTrue(payload["verified"])
        self.assertEqual(payload["schema_version"], "ks-blog-research-v1")
        self.assertEqual(payload["date"], "2026-12-10")
        self.assertEqual(payload["unknown_spots"], ["小松海岸", "静波", "白兎"])
        self.assertFalse(payload["needs_review"])
        self.assertEqual(payload["image_mood"], "冬・北うねり・雨雲")
        self.assertEqual(payload["source_count"], 2)

    def test_sources_are_not_exported(self):
        payload, _ = research.build(self.text, DATE, NOW)
        dumped = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn("http", dumped)
        self.assertNotIn("サーフライフ", payload["research_text"])
        self.assertNotIn("出典", payload["research_text"])

    def test_wrong_date_is_rejected(self):
        _, problems = research.build(self.text, dt.date(2026, 12, 11), NOW)
        self.assertTrue(any("date" in p for p in problems), problems)

    def test_missing_section_is_rejected(self):
        _, problems = research.build(self.text.replace("5. WSL", "WSLの話"), DATE, NOW)
        self.assertTrue(any("5. WSL" in p for p in problems), problems)

    def test_missing_spot_is_rejected(self):
        _, problems = research.build(self.text.replace("白兎 |", "鳥取 |"), DATE, NOW)
        self.assertTrue(any("白兎" in p for p in problems), problems)

    def test_url_in_body_is_rejected(self):
        bad = self.text.replace("冬・北うねり・雨雲", "冬 https://example.com")
        _, problems = research.build(bad, DATE, NOW)
        self.assertTrue(any("URL" in p for p in problems), problems)

    def test_review_flag(self):
        payload, _ = research.build(self.text.replace("小さめだが", "【要確認】小さめだが"), DATE, NOW)
        self.assertTrue(payload["needs_review"])

    def test_cli_writes_json_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "blog-research.json"
            code = research.main(["--date", "2026-12-10", "--research", str(FIXTURE), "--output", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out.read_text(encoding="utf-8"))["verified"])
            out2 = pathlib.Path(tmp) / "rejected.json"
            code = research.main(["--date", "2026-12-11", "--research", str(FIXTURE), "--output", str(out2)])
            self.assertEqual(code, 1)
            self.assertFalse(out2.exists())


class PatchTests(unittest.TestCase):
    def test_self_test(self):
        patcher.self_test()

    @unittest.skipUnless(shutil.which("php"), "php not installed")
    def test_patched_php_uses_only_fresh_research(self):
        raw = patcher.FIXTURE.encode()
        patched, _ = patcher.patch_source(raw, patcher.sha256_bytes(raw))
        with tempfile.TemporaryDirectory() as tmp:
            admin = pathlib.Path(tmp) / "admin"
            data = pathlib.Path(tmp) / "data"
            admin.mkdir()
            data.mkdir()
            php_file = admin / "auto_wave_today.php"
            php_file.write_bytes(patched)
            lint = subprocess.run(["php", "-l", str(php_file)], capture_output=True, text=True)
            self.assertEqual(lint.returncode, 0, lint.stdout + lint.stderr)

            runner = admin / "run.php"
            runner.write_text(
                "<?php require __DIR__ . '/auto_wave_today.php'; echo generate_article([], [], '', 'ANGLE');",
                encoding="utf-8",
            )

            def prompt_with(payload):
                target = data / "blog-research.json"
                if payload is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                res = subprocess.run(["php", str(runner)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stderr)
                return res.stdout

            now = dt.datetime.now(research.JST)
            payload, problems = research.build(
                FIXTURE.read_text(encoding="utf-8").replace("2026-12-10", now.date().isoformat()),
                now.date(),
                now,
            )
            self.assertEqual(problems, [])

            fresh = prompt_with(payload)
            self.assertIn("【今朝のKSリサーチ", fresh)
            self.assertIn("鈴木仁", fresh)
            self.assertTrue(fresh.rstrip().endswith("old prompt ANGLE"))

            baseline = "old prompt ANGLE"  # identical to the unpatched prompt
            self.assertEqual(prompt_with(None), baseline)
            self.assertEqual(prompt_with(dict(payload, verified=False)), baseline)
            self.assertEqual(prompt_with(dict(payload, date="2000-01-01")), baseline)
            old = (now - dt.timedelta(hours=13)).isoformat(timespec="seconds")
            self.assertEqual(prompt_with(dict(payload, generated_at=old)), baseline)
            self.assertEqual(prompt_with(dict(payload, schema_version="other")), baseline)
            (data / "blog-research.json").write_text("{broken", encoding="utf-8")
            res = subprocess.run(["php", str(runner)], capture_output=True, text=True)
            self.assertEqual(res.stdout, baseline)


if __name__ == "__main__":
    unittest.main(verbosity=2)
