from unittest import TestCase
from scripts.ks_deploy_scope import ALLOWED_POINT_HTML, classify, allowed_point

class ScopeTests(TestCase):
    def test_exact_nine_root_html_only(self):
        self.assertEqual(len(ALLOWED_POINT_HTML),9)
        for path in ALLOWED_POINT_HTML:
            self.assertTrue(allowed_point(path))
        for path in ("ikumi_guide.html", "ikumi-hourly/index.html", "index.html", "gear/index.html",
                     "hakuto.html.bak", "HAKUTO.HTML"):
            self.assertFalse(allowed_point(path))

    def test_blocks_runtime_and_sensitive_paths(self):
        for path in ("data/wave.json", "blog/articles.json", "daily/index.json",
                     "local-blog/index.html", "ikumi-hourly/data/L7-2027.json"):
            self.assertEqual(classify(path),"runtime-owned")
            self.assertFalse(allowed_point(path))
        for path in ("admin/config.php","secret_data/a.txt","line-bot/webhook.php",
                     "rider/common.php",".env","docs/ks-last-published-records.json"):
            self.assertEqual(classify(path),"protected")
            self.assertFalse(allowed_point(path))

    def test_canonical_paths_only(self):
        for path in ("/hakuto.html","./hakuto.html","../hakuto.html","a/../hakuto.html",
                     "a//hakuto.html","ikumi%2ehtml","a\\hakuto.html","hakuto.html?x",
                     "hakuto.html#x","hakuto.html\n",None,""):
            self.assertEqual(classify(path),"invalid")
            self.assertFalse(allowed_point(path))
