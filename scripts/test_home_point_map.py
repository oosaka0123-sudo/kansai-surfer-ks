import hashlib
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import patch_home_point_map as module
from patch_home_point_map import ANCHOR, FRAGMENT, START, patch

ROOT = pathlib.Path(__file__).parent.parent
IDS = {"isonoura", "kounohama", "ikumi", "komatsu", "irago", "shizunami", "hamadutu", "takahama", "hakuto",
       "hokuriku-mikuni-itsuki", "hokuriku-ohama"}
NO_GUIDE = {"hokuriku-ohama"}
HTML = FRAGMENT.decode("utf8")


class Tests(unittest.TestCase):
    def fixture(self, newline=b"\n"):
        return (b"<body>\n" + ANCHOR + b'\n<section class="all-spots-section">list</section></body>').replace(b"\n", newline)

    def test_only_inserts_before_spot_list(self):
        for newline in (b"\n", b"\r\n"):
            old = self.fixture(newline)
            new = patch(old)
            block = FRAGMENT.replace(b"\n", newline)
            self.assertEqual(new.replace(block, b"", 1), old)
            self.assertLess(new.index(block), new.index(ANCHOR))

    def test_replaces_only_the_reviewed_previous_map(self):
        previous = START + b'\n<section id="ks-point-map">old</section>\n'
        saved = module.PREVIOUS_SHA256
        self.addCleanup(setattr, module, "PREVIOUS_SHA256", saved)
        module.PREVIOUS_SHA256 = hashlib.sha256(previous).hexdigest()
        for newline in (b"\n", b"\r\n"):
            plain = self.fixture(newline)
            published = plain.replace(ANCHOR, previous.replace(b"\n", newline) + ANCHOR)
            self.assertEqual(patch(published), patch(plain))
            for bad in (published.replace(b"old", b"edited"), published + b"ks-point-map"):
                with self.assertRaises(ValueError):
                    patch(bad)

    def test_refuses_duplicate_missing_ambiguous_or_moved_anchor(self):
        old = self.fixture()
        for bad in (patch(old), b"<body></body>", old + old, old.replace(b"all-spots-section", b"other")):
            with self.assertRaises(ValueError):
                patch(bad)

    def test_spots_have_dot_line_button_and_pages(self):
        for tag in ("line", "circle", 'button type="button"'):
            found = re.findall(rf'<{tag} data-point="([a-z-]+)"', HTML)
            self.assertEqual(sorted(found), sorted(IDS), tag)
        for spot in IDS:
            self.assertTrue((ROOT / f"{spot}.html").is_file(), spot)
            self.assertEqual((ROOT / f"{spot}_guide.html").is_file(), spot not in NO_GUIDE, spot)
        self.assertEqual(set(re.findall(r'data-point="([a-z-]+)"[^>]* data-no-guide', HTML)), NO_GUIDE)

    def test_nothing_selected_no_external_load_no_wave_size(self):
        self.assertNotIn('aria-pressed="true"', HTML)
        self.assertNotRegex(HTML, r'class="[^"]*is-(on|open|lit)')
        self.assertNotRegex(HTML, r"\bsrc=|fetch\(|@import|url\(")
        self.assertIn(">波予報を見る</a>", HTML)
        self.assertIn(">ガイド</a>", HTML)
        self.assertNotIn("波の高さ", HTML)


if __name__ == "__main__":
    unittest.main()
