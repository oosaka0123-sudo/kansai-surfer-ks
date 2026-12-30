#!/usr/bin/env python3
"""Unit tests for Kansai Surfer KS Phase 1 writer wave forecast."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import build_preview  # noqa: E402
import make_hero_webp  # noqa: E402


class WriterForecastTests(unittest.TestCase):
    def test_all_nine_spots_have_base_images_and_isonoura_has_three(self) -> None:
        for key, _name, _area in build_preview.SPOTS:
            imgs = make_hero_webp.list_spot_images(key)
            self.assertGreaterEqual(len(imgs), 1, f"{key} must have at least 1 base image")
        self.assertGreaterEqual(len(make_hero_webp.list_spot_images("isonoura")), 3)

    def test_isonoura_random_selection_reaches_multiple_images(self) -> None:
        picked = {make_hero_webp.select_spot_image("isonoura", seed=f"seed-{i}").name for i in range(30)}
        self.assertEqual(picked, {"01.webp", "02.webp", "03.webp"})

    def test_compose_hero_webp_valid_dimensions_and_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp) / "cover.webp"
            src = make_hero_webp.select_spot_image("kounohama", seed="test")
            size, quality = make_hero_webp.compose(
                src=src,
                dst=dst,
                title="12/30 関西波予想\n1位は三重・国府の浜 朝イチ狙い目",
                badge="#関西サーファー 渚の波予想 12/30(水)",
            )
            self.assertTrue(dst.is_file())
            self.assertGreater(size, 1000)
            self.assertLessEqual(size, 450_000)
            self.assertIn(quality, (82, 76, 70, 62, 54))
            with Image.open(dst) as im:
                self.assertEqual(im.format, "WEBP")
                self.assertEqual(im.size, (1200, 675))

    def test_rejects_source_box_and_urls_in_article(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = pathlib.Path(tmp) / "bad.md"
            bad.write_text(
                "---\n"
                "title: テスト\n"
                "slug: 2026-12-29-test\n"
                "publish_at: 2026-12-29T17:00:00+09:00\n"
                "description: 説明\n"
                "status: published\n"
                "top_spot: isonoura\n"
                "hero_title: テスト\n"
                "---\n"
                "※目安であり現地確認が必要です。\n\n出典: https://example.com\n",
                encoding="utf-8",
            )
            with self.assertRaises(build_preview.ArticleError):
                build_preview.parse_article(bad)

    def test_build_preview_generates_complete_tohoku_parity_site(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dist = pathlib.Path(tmp) / "dist"
            posts = build_preview.build_site(dist_dir=dist, deterministic_seed=True)
            self.assertGreaterEqual(len(posts), 2)

            index_html = (dist / "index.html").read_text(encoding="utf-8")
            self.assertIn("ks-wave-hero", index_html)
            self.assertIn("ks-rel-card", index_html)
            self.assertIn("ks-writer-card", index_html)

            profile_html = (dist / "profile" / "index.html").read_text(encoding="utf-8")
            self.assertIn("朝倉 渚", profile_html)
            self.assertTrue((dist / "assets" / "writer" / "avatar.webp").is_file())

            latest = posts[0]
            art_dir = dist / "articles" / latest["slug"]
            self.assertTrue((art_dir / "cover.webp").is_file())
            art_html = (art_dir / "index.html").read_text(encoding="utf-8")

            # Structured BEST9 ranking cards + tiers + spot detail link
            self.assertIn("ks-rank-card ks-rank-1", art_html)
            self.assertIn("ks-rank-card ks-rank-2", art_html)
            self.assertIn("ks-rank-card ks-rank-3", art_html)
            self.assertIn("https://kansai.rss7.net/kounohama.html", art_html)
            self.assertIn("ks-rank-metrics", art_html)

            # Safety notice present, source box hidden
            self.assertIn("ks-safety-note", art_html)
            self.assertNotIn("<h2>出典</h2>", art_html)

            # Writer profile card & horizontal related cards present
            self.assertIn("ks-writer-card", art_html)
            self.assertIn("専属モデル・公式ライター", art_html)
            self.assertIn("ks-rel-card", art_html)
            self.assertIn("いい波の日も、そうじゃない日も、海が好き。", profile_html)


if __name__ == "__main__":
    unittest.main()
