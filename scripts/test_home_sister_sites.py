"""Regression checks for the exact home regional footer replacement."""
import unittest
from html.parser import HTMLParser
from patch_home_sister_sites import OLD, NEW, STYLE, patch

def fixture(newline="\n"):
    return ("<!doctype html>\n<html><head><title>KS</title></head><body>\n"
            "<footer>\n<div>Keep SNS, guides and other links</div>\n" + OLD +
            "\n<div>Keep copyright</div>\n</footer>\n</body></html>").replace("\n", newline).encode()

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.details = []
        self.summary = 0
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))
        if tag == "details":
            self.details.append(dict(attrs))
        if tag == "summary":
            self.summary += 1

class TestSisterSites(unittest.TestCase):
    def test_exact_replacement_and_crlf(self):
        for newline in ("\n", "\r\n"):
            before = fixture(newline)
            after = patch(before)
            enc = lambda s: s.replace("\n", newline).encode()
            self.assertEqual(after.replace(enc(NEW), enc(OLD)).replace(enc(STYLE), b""), before)
    def test_links_default_closed(self):
        p = Links()
        p.feed(NEW)
        self.assertEqual(p.summary, 1)
        self.assertEqual(len(p.details), 1)
        self.assertNotIn("open", p.details[0])
        self.assertEqual([a["href"] for a in p.links], [
            "https://kanto.rss7.net/", "https://kyushu.rss7.net/",
            "https://okinawa.rss7.net/", "https://tohoku.rss7.net/"])
        self.assertTrue(all(a["rel"] == "nofollow" for a in p.links))
        self.assertNotIn("<script", NEW + STYLE)
    def test_duplicate_and_repeat_fail_closed(self):
        before = fixture()
        for invalid in (before.replace(OLD.encode(), (OLD+OLD).encode()), patch(before)):
            with self.assertRaises(ValueError):
                patch(invalid)
    def test_drift_and_missing_head_fail_closed(self):
        before = fixture()
        for invalid in (before.replace(b"0.68rem", b"0.7rem"), before.replace(b"</head>", b"")):
            with self.assertRaises(ValueError):
                patch(invalid)
    def test_wrong_location_fail_closed(self):
        before = fixture()
        with self.assertRaises(ValueError):
            patch(before.replace(b"<footer>", b"<main>").replace(b"</footer>", b"</main>"))
        with self.assertRaises(ValueError):
            patch(before.replace(OLD.encode(), b"").replace(b"<footer>", OLD.encode()+b"<footer>"))

if __name__ == "__main__":
    unittest.main()
