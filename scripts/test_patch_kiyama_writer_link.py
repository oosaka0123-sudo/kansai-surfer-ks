import unittest
from scripts.patch_kiyama_writer_link import patch
from scripts.publish_morning_wave import _kiyama_writer_card, KIYAMA_PROFILE_LINK_HTML

class PatchKiyamaLinkTests(unittest.TestCase):
    def setUp(self):
        self.link = KIYAMA_PROFILE_LINK_HTML.encode()
        self.new = _kiyama_writer_card().encode()
        self.old = self.new.replace(self.link, b"", 1)
        self.article = b"<main>\n" + self.old + b"\n</main>"
    def test_only_one_link_inserted(self):
        self.assertEqual(patch(self.article), b"<main>\n" + self.new + b"\n</main>")
        self.assertEqual(patch(self.article).replace(self.link, b"", 1), self.article)
    def test_idempotent(self):
        self.assertEqual(patch(patch(self.article)), patch(self.article))
    def test_missing_card_fails(self):
        with self.assertRaises(ValueError):
            patch(b"<main>not a writer card</main>")
    def test_multiple_cards_fail(self):
        with self.assertRaises(ValueError):
            patch(self.article + self.old)
    def test_drift_fails(self):
        with self.assertRaises(ValueError):
            patch(self.article.replace(b"Main Forecaster", b"Other writer"))
    def test_duplicate_link_fails(self):
        with self.assertRaises(ValueError):
            patch(self.article + self.link)

if __name__ == "__main__":
    unittest.main()
