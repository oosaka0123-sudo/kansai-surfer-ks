#!/usr/bin/env python3
"""Offline tests for the KS daily research blog. No network, no paid API."""
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generate  # noqa: E402
import svg_art  # noqa: E402

FILLED = HERE / "fixtures" / "research-filled-sample.md"
EMPTY = HERE / "fixtures" / "research-empty-sample.md"
DAY = date(2026, 12, 10)


def sample_article(**over):
    para = ("磯ノ浦は腰から腹のサイズで、南うねり8秒が届く予報です（テスト波サイトA）。朝は北風が弱く、"
            "面が整いやすい時間帯になりそうです。満潮は9時10分ごろなので、潮が引き始める時間を目安にすると"
            "入りやすいでしょう。")
    data = {
        "title": "12月10日（木）関西は朝が狙い目、太平洋側に腰腹の波",
        "excerpt": "太平洋側に南東うねりが残り、磯ノ浦や生見は朝に面が整う見込みです。日本海側は小波。"
                   "天気は晴れで、国内大会とWSLの話題もまとめました。",
        "sections": [
            {"heading": "今日の傾向", "paragraphs": [para]},
            {"heading": "関西の波（地点ごと）", "paragraphs": [para, para]},
            {"heading": "関西の天気", "paragraphs": [para]},
            {"heading": "まとめ", "paragraphs": [para]},
        ],
        "sources": [{"name": "テスト波サイトA", "url": "https://example.com/waves-a"},
                    {"name": "怪しいリンク", "url": "javascript:alert(1)"}],
        "art": {"palette": ["#0b3954", "#087e8b", "#e0f2f1", "#ff9f1c"],
                "mood_words": ["澄んだ青", "朝日", "穏やか"], "wave_energy": 3,
                "swell_period_sec": 9, "wind": "offshore", "sky": "clear",
                "alt_text": "朝日と穏やかなうねりの抽象画"},
    }
    data.update(over)
    return generate.DailyArticle.model_validate(data)


class FakeClient:
    def __init__(self, article=None, stop_reason="end_turn"):
        self.calls = 0
        self.kwargs = None
        self.article = article or sample_article()
        self.stop_reason = stop_reason
        self.messages = self

    def parse(self, **kwargs):
        self.calls += 1
        self.kwargs = kwargs
        return SimpleNamespace(stop_reason=self.stop_reason, parsed_output=self.article,
                               usage=SimpleNamespace(input_tokens=6000, output_tokens=3000))


class ResearchChecks(unittest.TestCase):
    def test_empty_sample_is_refused_without_api_call(self):
        client = FakeClient()
        with tempfile.TemporaryDirectory() as tmp:
            rc = generate.main(["--research", str(EMPTY), "--date", "2026-12-10", "--out", tmp], client)
            self.assertEqual(rc, 2)
            self.assertEqual(client.calls, 0)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_filled_sample_passes(self):
        self.assertEqual(generate.check_research(FILLED.read_text(encoding="utf-8"), DAY), [])

    def test_wrong_date_is_refused(self):
        problems = generate.check_research(FILLED.read_text(encoding="utf-8"), date(2026, 12, 11))
        self.assertTrue(any("date" in p for p in problems))


class Generation(unittest.TestCase):
    def run_main(self, client):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "out"
        rc = generate.main(["--research", str(FILLED), "--date", "2026-12-10", "--out", str(out)], client)
        return rc, out

    def test_draft_written_in_cms_shape(self):
        client = FakeClient()
        rc, out = self.run_main(client)
        self.assertEqual(rc, 0)
        self.assertEqual(client.kwargs["model"], "claude-haiku-5-5")
        self.assertIn("<research>", client.kwargs["messages"][0]["content"])
        draft = json.loads((out / "draft.json").read_text(encoding="utf-8"))
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["slug"], "2026-12-10-surf-brief")
        self.assertEqual(draft["category"], "サーフニュース")
        self.assertTrue(draft["title"].startswith("関西サーフ朝刊｜"))
        self.assertEqual(draft["thumb"], "/blog/img/surf-brief/2026-12-10.svg")
        self.assertEqual(draft["date"], "2026.12.10")
        self.assertIn("<h2>関西の天気</h2>", draft["htmlBody"])
        self.assertNotIn("javascript:", draft["htmlBody"])
        self.assertIn("https://example.com/waves-a", draft["htmlBody"])
        meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
        self.assertAlmostEqual(meta["estimated_usd"], 0.0021)
        self.assertTrue((out / "preview.html").read_text(encoding="utf-8").startswith("<!doctype html>"))

    def test_second_blog_never_uses_the_other_daily_slots(self):
        # PR 268 の毎朝記事（wave-today）と GPT版（gpt-wave-brief）の欄に入らないこと。
        draft = generate.build_draft(sample_article(), DAY)[0]
        self.assertNotRegex(draft["slug"], r"wave-today|gpt-wave-brief")
        self.assertNotEqual(draft["category"], "波情報")

    def test_first_person_field_claim_is_refused(self):
        bad = sample_article(sections=[{"heading": "今日の傾向",
                                        "paragraphs": ["今朝見てきましたが、とても良い波でした。" * 20]}] * 3)
        rc, out = self.run_main(FakeClient(bad))
        self.assertEqual(rc, 3)
        self.assertFalse(out.exists())

    def test_markup_in_text_is_refused(self):
        bad = sample_article(title="12月10日（木）<script>x</script>の波情報です")
        rc, _ = self.run_main(FakeClient(bad))
        self.assertEqual(rc, 3)

    def test_refusal_stop_reason(self):
        rc, out = self.run_main(FakeClient(stop_reason="refusal"))
        self.assertEqual(rc, 3)
        self.assertFalse(out.exists())


class Svg(unittest.TestCase):
    def render(self, **over):
        raw = sample_article().art.model_dump()
        raw.update(over)
        return svg_art.render(svg_art.normalise(raw), "2026-12-10")

    def test_valid_light_and_safe(self):
        for sky in svg_art.SKIES:
            for wind in svg_art.WINDS:
                for energy in (1, 3, 5):
                    svg = self.render(sky=sky, wind=wind, wave_energy=energy)
                    root = ET.fromstring(svg)
                    self.assertTrue(root.tag.endswith("svg"))
                    self.assertNotIn("<script", svg.lower())
                    self.assertNotIn("href", svg)
                    self.assertNotIn("on", " ".join(a for el in root.iter() for a in el.attrib
                                                     if a.startswith("on")))
                    self.assertLess(len(svg.encode()), 25_000)

    def test_changes_with_conditions_and_is_deterministic(self):
        self.assertEqual(self.render(), self.render())
        self.assertNotEqual(self.render(), self.render(wave_energy=5, sky="storm"))

    def test_bad_values_fall_back(self):
        art = svg_art.normalise({"palette": ["red", "#12345", "url(x)"], "wave_energy": 99,
                                 "swell_period_sec": "x", "wind": "hurricane", "sky": "<b>",
                                 "alt_text": '"><script>'})
        self.assertEqual(art.palette, tuple(svg_art.DEFAULT_PALETTE))
        self.assertEqual((art.wave_energy, art.swell_period_sec, art.wind, art.sky), (5, 9, "calm", "clear"))
        svg = svg_art.render(art, "x")
        ET.fromstring(svg)
        self.assertNotIn("<script>", svg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
