import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from patch_home_point_map import ANCHOR, FRAGMENT, patch

ROOT = pathlib.Path(__file__).parent.parent
IDS = {"isonoura", "kounohama", "ikumi", "komatsu", "irago", "shizunami", "hamadutu", "takahama", "hakuto"}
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

    def test_refuses_duplicate_missing_ambiguous_or_moved_anchor(self):
        old = self.fixture()
        for bad in (patch(old), b"<body></body>", old + old, old.replace(b"all-spots-section", b"other")):
            with self.assertRaises(ValueError):
                patch(bad)

    def test_nine_spots_have_dot_line_button_and_both_pages(self):
        for tag in ("line", "circle", 'button type="button"'):
            found = re.findall(rf'<{tag} data-point="([a-z]+)"', HTML)
            self.assertEqual(sorted(found), sorted(IDS), tag)
        for spot in IDS:
            self.assertTrue((ROOT / f"{spot}.html").is_file(), spot)
            self.assertTrue((ROOT / f"{spot}_guide.html").is_file(), spot)

    def test_nothing_selected_no_external_load_no_wave_size(self):
        self.assertNotIn('aria-pressed="true"', HTML)
        self.assertNotRegex(HTML, r'class="[^"]*is-(on|open|lit)')
        self.assertNotRegex(HTML, r"\bsrc=|fetch\(|@import|url\(")
        self.assertIn(">波予報を見る</a>", HTML)
        self.assertIn(">ガイド</a>", HTML)
        self.assertNotIn("波の高さ", HTML)


if __name__ == "__main__":
    unittest.main()
