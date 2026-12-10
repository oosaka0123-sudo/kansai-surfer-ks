"""Offline tests for scripts/weekly_blog_check.py (no network)."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weekly_blog_check as w  # noqa: E402


class FakeFetcher(w.Fetcher):
    def __init__(self, pages):
        super().__init__(delay=0)
        self.pages = pages
        self.requested = []

    def get(self, url, want_body=True):
        self.requested.append(url)
        if url in self.pages:
            return 200, self.pages[url]
        if url.startswith("https://dead.example/"):
            return 404, ""
        return 200, "<html><body>ok</body></html>"


def kansai_post(title, body, img="/blog/img/a.png"):
    return (f"<html><head><title>{title}</title></head><body><header><nav>メニュー 不明</nav></header>"
            f"<article><h1>{title}</h1><img src='{img}'><p>{body}</p>"
            f"<a href='https://dead.example/x'>x</a></article><footer>フッター</footer></body></html>")


class Args:
    days = 3
    posts_dir = None


class TestText(unittest.TestCase):
    def test_missing_word(self):
        hints = w.missing_word_hints("国府の浜は腰。の安定した三角波が続く。磯ノ浦は小さめ。")
        self.assertEqual(hints, ["の安定した三角波が続く"])

    def test_normal_sentence_has_no_hint(self):
        self.assertEqual(w.missing_word_hints("のんびり入れる波です。はじめての人にも。"), [])

    def test_warn_counts(self):
        self.assertEqual(w.warn_counts("風は不明。うねり不明。"), {"不明": 2})

    def test_chrome_text_excluded(self):
        p = w.parse(kansai_post("t", "本文です"))
        self.assertIn("本文です", p.text())
        self.assertNotIn("メニュー", p.text())


class TestKansai(unittest.TestCase):
    def test_report(self):
        base = "https://kansai.rss7.net/blog/posts/"
        idx = "".join(f"<a href='posts/{s}.php'>{t}</a>" for s, t in [
            ("2026-12-12-wave-today-20261212", "12月12日 波情報"),
            ("2026-12-13-wave-today-20261213", "12月13日 波情報"),
            ("2026-12-13-wave-forecast-20261214", "12月14日 波予報"),
        ])
        body = "おはようございます、木山です。大阪は晴れ。磯ノ浦はヒザ前後で風は北東の弱い風が続きます。"
        pages = {
            "https://kansai.rss7.net/blog/index.php": f"<html><body>{idx}</body></html>",
            base + "2026-12-12-wave-today-20261212.php": kansai_post("12月12日 波情報", body),
            base + "2026-12-13-wave-today-20261213.php": kansai_post("12月13日 波情報", body + "風向きは不明。"),
            base + "2026-12-13-wave-forecast-20261214.php": kansai_post("12月14日 波予報", "明日は小さめ。"),
        }
        f = FakeFetcher(pages)
        rep = w.run_kansai(Args(), f, dt.datetime(2026, 12, 14, 7, 30, tzinfo=w.JST))
        text = rep.render()
        # 12/12 forecast and 12/14 today (before 8:00 no) -> 12/12 forecast missing only
        self.assertIn("12/12 17時「明日の波予想」", text)
        self.assertIn("「不明」1回", text)
        self.assertIn("リンク切れ", text)
        self.assertIn("前日とよく似ています", text)
        self.assertNotIn("12/14 7時", text)  # not due yet at 7:30


class TestKanto(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            for date, slug, area in [("2026-12-12", "a", "kugenuma"), ("2026-12-13", "b", "kugenuma")]:
                with open(os.path.join(d, f"{date}-{slug}.json"), "w", encoding="utf-8") as fh:
                    json.dump({"date": date, "slug": slug, "area": area, "category": "event",
                               "title": f"題名{slug}", "lead": "リード文です。", "sections": [],
                               "sources": [{"url": "https://dead.example/s"}]}, fh, ensure_ascii=False)
            pages = {
                "https://kanto.rss7.net/blog/": "<a href='/blog/2026-12-12-a/'>a</a>",
                "https://kanto.rss7.net/blog/2026-12-12-a/": "<main><h1>題名a</h1><svg></svg></main>",
                "https://kanto.rss7.net/blog/2026-12-13-b/": "<main><h1>題名b</h1></main>",
            }
            args = Args()
            args.posts_dir = [d]
            args.days = 5
            rep = w.run_kanto(args, FakeFetcher(pages), dt.datetime(2026, 12, 14, 9, 0, tzinfo=w.JST))
            text = rep.render()
            self.assertIn("記事が出ていない日 1 日: 12/14", text)
            self.assertIn("同じ地域（kugenuma）", text)
            self.assertIn("リンク切れ", text)
            self.assertIn("最初の記事 12/12 より前は数えていません", text)


if __name__ == "__main__":
    unittest.main()
