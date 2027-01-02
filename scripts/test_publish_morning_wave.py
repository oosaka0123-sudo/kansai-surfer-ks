#!/usr/bin/env python3
"""Unit tests for scripts/publish_morning_wave.py."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import tempfile
import unittest

import scripts.publish_morning_wave as pmw


def _sample_article(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "slug": "2027-01-02-wave-today-20270102",
        "date": "2027.01.02",
        "category": "波予報",
        "region": "関西9地点",
        "status": "published",
        "thumb": "img/2027-01-02-wave-today-20270102.webp",
        "title": "1月2日 関西サーフィン波情報｜冬型緩み太平洋側は朝イチ狙い目",
        "excerpt": "1月2日の関西定番9地点の波情報。気象庁の沿岸波浪予報と公開波情報を照合し、磯ノ浦・国府の浜・生見・日本海側の最新傾向を木山が整理します。",
        "published_at": "2027-01-02T07:35:00+09:00",
        "sources": [
            {
                "name": "気象庁 沿岸波浪予報",
                "url": "https://www.jma.go.jp/bosai/wave/",
                "checked_at": "2027-01-02T07:32:00+09:00",
            },
            {
                "name": "海上保安庁 沿岸域情報提供システム",
                "url": "https://www6.kaiho.mlit.go.jp/",
                "checked_at": "2027-01-02T07:33:00+09:00",
            },
        ],
        "htmlBody": (
            "<p>おはようございます、木山です。今朝の大阪は晴れ、朝の気温は5度前後と冷え込んでいます。"
            "年始の連休に合わせて海へ向かう方も多いタイミングですね。</p>"
            "<h2>今日 1/2（土）の波情報概況</h2>"
            "<p>冬型の気圧配置が次第に緩む予想です。太平洋側は朝のうち北寄りのオフショアで面が整いやすく、"
            "日本海側は強い季節風による高波が残る見込みです。</p>"
            "<h2>各スポット波情報</h2>"
            "<h3>【磯ノ浦】ヒザ〜モモ（予想）</h3>"
            "<p>南西うねりは弱めで小波中心の予想です。初心者の練習向け。</p>"
            "<h3>【生見】コシ〜ハラ（予想）</h3>"
            "<p>朝のうちは北西のオフショアでまとまりやすく、最もコンディションが安定しそうです。</p>"
            "<h2>本日のアドバイス</h2>"
            "<p>※沖合の波高と実際のサーフサイズは異なります。出発前に最新の警報・注意報を確認してください。</p>"
            "<p>今日も良い波を！木山でした〜</p>"
        ),
    }
    base.update(overrides)
    return base


class PublishMorningWaveTests(unittest.TestCase):
    def test_default_slug_uses_jst_same_day(self) -> None:
        now = dt.datetime(2027, 1, 1, 22, 30, tzinfo=dt.timezone.utc)  # 2027-01-02 07:30 JST
        self.assertEqual(
            pmw.default_slug_for_jst(now),
            "2027-01-02-wave-today-20270102",
        )

    def test_validate_article_success_and_strips_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            p.write_text(json.dumps(_sample_article(), ensure_ascii=False), encoding="utf-8")
            entry = pmw.validate_article(p)
            self.assertEqual(entry["slug"], "2027-01-02-wave-today-20270102")
            self.assertEqual(entry["date"], "2027.01.02")
            self.assertNotIn("sources", entry)

    def test_validate_rejects_open_meteo_in_body_or_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            bad_body = _sample_article(
                htmlBody=str(_sample_article()["htmlBody"]) + "<p>Open-Meteoの数値です。</p>"
            )
            p.write_text(json.dumps(bad_body, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Open-Meteo"):
                pmw.validate_article(p)

            bad_src = _sample_article(
                sources=[
                    {
                        "name": "Open-Meteo Marine",
                        "url": "https://marine-api.open-meteo.com/v1/marine",
                        "checked_at": "2027-01-02T07:31:00+09:00",
                    }
                ]
            )
            p.write_text(json.dumps(bad_src, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Open-Meteo"):
                pmw.validate_article(p)

    def test_validate_rejects_fabricated_visit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            body = str(_sample_article()["htmlBody"]).replace(
                "今朝の大阪は晴れ",
                "今朝、磯ノ浦をチェックしてきましたが晴れ",
            )
            p.write_text(json.dumps(_sample_article(htmlBody=body), ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "fabricated"):
                pmw.validate_article(p)

    def test_validate_rejects_missing_greeting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            body = str(_sample_article()["htmlBody"]).replace("おはようございます、木山です。", "こんにちは。")
            p.write_text(json.dumps(_sample_article(htmlBody=body), ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "greeting"):
                pmw.validate_article(p)

    def test_validate_rejects_literal_escaped_newline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            body = str(_sample_article()["htmlBody"]).replace("</p><h2>", "</p>\\n<h2>")
            p.write_text(json.dumps(_sample_article(htmlBody=body), ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "escaped newline"):
                pmw.validate_article(p)

    def test_merge_articles_blocks_duplicate_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            p.write_text(json.dumps(_sample_article(), ensure_ascii=False), encoding="utf-8")
            entry = pmw.validate_article(p)
            existing = [{"slug": "2027-01-02-wave-today-20270102", "title": "旧記事"}]

            with self.assertRaisesRegex(ValueError, "duplicate morning slug"):
                pmw.merge_articles(existing, entry)

            merged, replaced = pmw.merge_articles(existing, entry, allow_replace=True)
            self.assertTrue(replaced)
            self.assertEqual(len(merged), 1)
            self.assertEqual(merged[0]["title"], entry["title"])

    def test_render_html_includes_kiyama_card_facebook_and_no_open_meteo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "2027-01-02-wave-today-20270102.json"
            p.write_text(json.dumps(_sample_article(), ensure_ascii=False), encoding="utf-8")
            entry = pmw.validate_article(p)
            existing = [
                {
                    "slug": "2027-01-01-wave-forecast-20270102",
                    "title": "1/2 夕刊波予想",
                    "category": "波予報",
                    "excerpt": "夕刊の予想",
                    "thumb": "img/sample.webp",
                    "status": "published",
                }
            ]
            html_doc = pmw.render_post_html(entry, existing)
            self.assertIn("writer-kiyama-avatar.webp?v=20270102-photo", html_doc)
            self.assertIn("Main Forecaster / Surf Writer", html_doc)
            self.assertIn("https://www.facebook.com/mkkiyama", html_doc)
            self.assertIn(pmw.KIYAMA_PROFILE_LINK_HTML, html_doc)
            self.assertEqual(html_doc.count('href="/kiyama/"'), 1)
            self.assertIn("../../isonoura.html", html_doc)
            self.assertIn("../../ikumi.html", html_doc)
            self.assertNotIn("Open-Meteo", html_doc)
            self.assertNotIn("<?", html_doc)

    def test_update_sitemap_inserts_once_and_is_idempotent(self) -> None:
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n</urlset>\n'
        updated, added = pmw.update_sitemap(xml, "2027-01-02-wave-today-20270102", "2027-01-02")
        self.assertTrue(added)
        self.assertIn("https://kansai.rss7.net/blog/posts/2027-01-02-wave-today-20270102.php", updated)

        updated2, added2 = pmw.update_sitemap(updated, "2027-01-02-wave-today-20270102", "2027-01-02")
        self.assertFalse(added2)
        self.assertEqual(updated2, updated)


if __name__ == "__main__":
    unittest.main()
