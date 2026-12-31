#!/usr/bin/env python3
"""Unit tests for scripts/publish_evening_forecast.py."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import tempfile
import unittest

import scripts.publish_evening_forecast as pef


def make_valid_article() -> dict:
    return {
        "slug": "2026-12-22-wave-forecast-20261223",
        "date": "2026.12.22",
        "target_date": "2026-12-23",
        "category": "波予報",
        "region": "",
        "status": "published",
        "thumb": "img/ai-20261206-170104.png",
        "published_at": "2026-12-22T15:00:00+09:00",
        "title": "明日12/23（水）朝の関西波予想｜生見が候補も確定BEST9は保留",
        "excerpt": "12月23日朝7〜10時向けの波予想。確定BEST9は保留し、出発前の最新確認を推奨します。",
        "htmlBody": (
            "<p>こんばんは、関西サーファーKSです。明日12月23日（水）朝7〜10時に向けた波予想をお伝えします。</p>"
            "<h2>暫定見通し</h2>"
            "<p>独立2系統の照合が未完了のため確定BEST9は保留です。未確認の予想波高は記載せず、出発前の現地確認をおすすめします。</p>"
        ),
    }


class PublishEveningForecastTests(unittest.TestCase):
    def test_staged_2026_12_22_article_is_valid_and_has_no_citations(self) -> None:
        staged = pathlib.Path("blog-evening/2026-12-22-wave-forecast-20261223.json")
        self.assertTrue(staged.is_file(), "staged 2026-12-22 article must exist")
        entry = pef.validate_article(staged)
        self.assertEqual(entry["slug"], "2026-12-22-wave-forecast-20261223")
        self.assertEqual(entry["date"], "2026.12.22")
        self.assertEqual(entry["category"], "波予報")
        self.assertEqual(entry["status"], "published")
        self.assertEqual(entry["thumb"], "img/ai-20261206-170104.png")
        for field in ("title", "excerpt", "body", "htmlBody"):
            self.assertNotIn("出典", entry[field])
            self.assertNotIn("http://", entry[field])
            self.assertNotIn("https://", entry[field])

    def test_default_slug_uses_jst(self) -> None:
        # 2026-12-22 06:00 UTC == 2026-12-22 15:00 JST
        utc_1500_jst = dt.datetime(2026, 12, 22, 6, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(
            pef.default_slug_for_jst(utc_1500_jst),
            "2026-12-22-wave-forecast-20261223",
        )

    def test_validation_rejects_citations_urls_scripts_and_bad_dates(self) -> None:
        cases = [
            ("citation", lambda d: d.update(htmlBody=d["htmlBody"] + "<p>出典：気象庁</p>")),
            ("url_in_body", lambda d: d.update(htmlBody=d["htmlBody"] + "<p>https://example.com</p>")),
            ("script_tag", lambda d: d.update(htmlBody=d["htmlBody"] + "<script>alert(1)</script>")),
            ("tag_attr", lambda d: d.update(htmlBody='<p onclick="x()">' + "あ" * 100 + "</p>")),
            ("php_tag", lambda d: d.update(htmlBody="<p><?php echo 1; ?>" + "あ" * 100 + "</p>")),
            ("bad_date", lambda d: d.update(date="2026.12.21")),
            ("bad_target", lambda d: d.update(target_date="2026-12-24")),
            ("bad_thumb", lambda d: d.update(thumb="../secret.php")),
            ("draft_status", lambda d: d.update(status="draft")),
        ]
        with tempfile.TemporaryDirectory() as td:
            for name, mutator in cases:
                with self.subTest(case=name):
                    data = make_valid_article()
                    mutator(data)
                    p = pathlib.Path(td) / f"{data['slug']}.json"
                    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        pef.validate_article(p)

    def test_merge_and_render_are_lossless_and_static(self) -> None:
        existing = [
            {
                "slug": "2026-12-22-wave-today-20261222",
                "date": "2026.12.22",
                "title": "12月22日 朝の波情報",
                "category": "波予報",
                "status": "published",
                "thumb": "img/ai-20261222-070200.png",
                "excerpt": "今朝の波情報です。",
            },
            {
                "slug": "2026-12-20-wave-today-20261220",
                "date": "2026.12.20",
                "title": "12月20日 朝の波情報",
                "category": "波予報",
                "status": "published",
                "thumb": "img/ai-20261220-070202.png",
                "excerpt": "日曜の波情報です。",
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            tdp = pathlib.Path(td)
            art_path = tdp / "2026-12-22-wave-forecast-20261223.json"
            art_path.write_text(
                json.dumps(make_valid_article(), ensure_ascii=False), encoding="utf-8"
            )
            entry = pef.validate_article(art_path)

            merged, replaced = pef.merge_articles(existing, entry)
            self.assertFalse(replaced)
            self.assertEqual(len(merged), 3)
            self.assertEqual(merged[0]["slug"], entry["slug"])
            self.assertEqual(merged[1:], existing)

            # Re-running replaces in-place with zero duplicates
            merged2, replaced2 = pef.merge_articles(merged, entry)
            self.assertTrue(replaced2)
            self.assertEqual(len(merged2), 3)

            html_doc = pef.render_post_html(entry, existing)
            self.assertNotIn("<?", html_doc)
            self.assertIn('<h1 class="article-title">', html_doc)
            self.assertIn("../img/ai-20261206-170104.png", html_doc)
            self.assertIn("2026-12-22-wave-today-20261222.php", html_doc)
            self.assertNotIn("2026-12-22-wave-forecast-20261223.php", html_doc)

    def test_remove_article_only_drops_matching_slug(self) -> None:
        existing = [
            {"slug": "2026-12-31-wave-forecast-20270101", "title": "1/1予想"},
            {"slug": "2026-12-31-wave-today-20261231", "title": "12/31波情報"},
        ]
        updated, removed = pef.remove_article(existing, "2026-12-31-wave-forecast-20270101")
        self.assertTrue(removed)
        self.assertEqual(updated, [existing[1]])
        updated2, removed2 = pef.remove_article(updated, "2026-12-31-wave-forecast-20270101")
        self.assertFalse(removed2)
        self.assertEqual(updated2, [existing[1]])
        with self.assertRaises(ValueError):
            pef.remove_article(existing, "2026-12-31-wave-today-20261231")


if __name__ == "__main__":
    unittest.main()
