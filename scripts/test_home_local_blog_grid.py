import unittest
from patch_home_local_blog_grid import patch, PANEL, STYLE, HOME_PANEL, HOME_STYLE
class TestLocalHomeGrid(unittest.TestCase):
    def fixture(self, newline="\n"):
        return ("<html><head></head><body>\n  <!-- ============ ブログ一覧（フッター上） ============ -->\n  <section>\n    最新ブログ記事\n    <div id=\"blogCardGrid\">old</div>\n  </section></body></html>").replace("\n",newline).encode()
    def test_exact_additions(self):
        for newline in ("\n","\r\n"):
            old = self.fixture(newline)
            new = patch(old)
            style = HOME_STYLE.replace("\n",newline).encode()
            panel = HOME_PANEL.replace("\n",newline).encode()
            self.assertEqual(new.replace(style,b"",1).replace(panel,b"",1),old)
            self.assertLess(new.index(panel),new.index("最新ブログ記事".encode()))
            self.assertIn(b"repeat(2,minmax(0,1fr))",new)
            self.assertIn(b"title.textContent = post.title",new)
            self.assertIn(b'image.loading = "lazy"; image.decoding = "async"',new)
            self.assertIn(b"++count === 4",new)
    def test_isonoura_only_moves_region_panel(self):
        old = self.fixture().replace("ブログ一覧（フッター上）".encode(), "磯ノ浦 関連ブログ".encode()).replace(b" ============ -->",b" -->",1).replace(b"<!-- ============ ",b"<!-- ",1).replace("最新ブログ記事".encode(),"磯ノ浦 関連ブログ".encode())
        block = b'<!--ks-local-blog-cards--><section data-area="isonoura">old region</section><!--/ks-local-blog-cards-->'
        old = old.replace(b"</body>",block+b"</body>")
        new = patch(old,"isonoura")
        self.assertNotIn(block,new)
        self.assertIn(b'data-region="wakayama"',new)
        panel = PANEL.replace('id="ks-local-home-titles"', 'id="ks-local-home-titles" data-region="wakayama"').encode()
        self.assertEqual(new.replace(panel,b"",1).replace(STYLE.encode(),b"",1),old.replace(block,b"",1))
        self.assertLess(new.index(panel),new.index("磯ノ浦 関連ブログ".encode()))
    def test_upgrades_only_exact_home_panel(self):
        for newline in ("\n","\r\n"):
            original = self.fixture(newline)
            new = patch(original)
            old_title_only = new.replace(HOME_STYLE.replace("\n",newline).encode(),STYLE.replace("\n",newline).encode(),1).replace(HOME_PANEL.replace("\n",newline).encode(),PANEL.replace("\n",newline).encode(),1)
            self.assertEqual(patch(old_title_only),new)
            self.assertEqual(new.replace(HOME_STYLE.replace("\n",newline).encode(),STYLE.replace("\n",newline).encode(),1).replace(HOME_PANEL.replace("\n",newline).encode(),PANEL.replace("\n",newline).encode(),1),old_title_only)
            for bad in (old_title_only.replace(b'link.textContent = post.title', b'link.textContent = post.title.trim()'),
                        old_title_only.replace(b'ks-local-home-titles"></ul>', b'ks-local-home-titles" data-region="wakayama"></ul>'),
                        old_title_only.replace(b'id="blogCardGrid"', b'id="ks-local-home-grid"')):
                with self.assertRaises(ValueError): patch(bad)
            with self.assertRaises(ValueError): patch(old_title_only,"isonoura")
    def test_refuses_duplicate(self):
        with self.assertRaises(ValueError): patch(patch(self.fixture()))
    def test_refuses_missing_anchor(self):
        with self.assertRaises(ValueError): patch(b"<head></head><section>wrong</section>")
    def test_refuses_ambiguous_anchor(self):
        with self.assertRaises(ValueError): patch(self.fixture()+self.fixture())
if __name__ == "__main__":
    unittest.main()
