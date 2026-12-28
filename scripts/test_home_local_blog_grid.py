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

    def ks_fixture(self, newline="\n"):
        from patch_home_local_blog_grid import KS_OLD_HEADER, KS_OLD_BUILDER, KS_SELECTION
        fixture = ('<html><head>'+HOME_STYLE+'</head><body>\n'+HOME_PANEL+
            '<!-- ============ ブログ一覧（フッター上） ============ -->\n'+KS_OLD_HEADER+
            '\n<p>説明と一覧リンク</p><div id="blogCardGrid">old</div></section>\n<script>\n'+
            KS_OLD_BUILDER+'\n'+KS_SELECTION+'\n</script></body></html>')
        return fixture.replace("\n",newline).encode()
    def test_ks_blog_exact_scope_lf_and_crlf(self):
        from patch_home_local_blog_grid import KS_OLD_HEADER, KS_NEW_HEADER, KS_OLD_BUILDER, KS_NEW_BUILDER, KS_SELECTION, KS_STYLE
        for newline in ("\n","\r\n"):
            old = self.ks_fixture(newline)
            new = patch(old)
            enc = lambda text: text.replace("\n",newline).encode()
            restored = new.replace(enc(KS_NEW_HEADER),enc(KS_OLD_HEADER),1).replace(
                enc(KS_NEW_BUILDER),enc(KS_OLD_BUILDER),1).replace(enc(KS_STYLE),b"",1)
            self.assertEqual(restored,old)
            self.assertIn(enc(HOME_STYLE),new)
            self.assertIn(enc(HOME_PANEL),new)
            self.assertIn(enc(KS_SELECTION),new)
            self.assertIn(b"repeat(2,minmax(0,1fr))",enc(KS_STYLE))
            self.assertIn(b'loading="lazy" decoding="async"',enc(KS_NEW_BUILDER))
            self.assertNotIn(b'bec-cat',enc(KS_NEW_BUILDER))
            self.assertNotIn(b'excerpt',enc(KS_NEW_BUILDER))
            with self.assertRaises(ValueError): patch(new)
            with self.assertRaises(ValueError): patch(old,"isonoura")
    def test_ks_blog_refuses_drift_and_partial_update(self):
        old=self.ks_fixture()
        for bad in (old.replace(b'.slice(0, 4)',b'.slice(0, 3)'),
                    old.replace(b'const title = escapeHtml(a.title',b'const title = escapeHtml(a.description'),
                    old.replace(b'id="blogCardGrid"',b'id="wrong"'),
                    old.replace(b'id="blogCardGrid"',b'id="ks-home-blog-style"'),
                    old.replace(b'width:1200', b'width:1201') if b'width:1200' in old else old.replace(b'image.width = 1200',b'image.width = 1201')):
            with self.assertRaises(ValueError): patch(bad)

    def test_refuses_duplicate(self):
        with self.assertRaises(ValueError): patch(patch(self.fixture()))
    def test_refuses_missing_anchor(self):
        with self.assertRaises(ValueError): patch(b"<head></head><section>wrong</section>")
    def test_refuses_ambiguous_anchor(self):
        with self.assertRaises(ValueError): patch(self.fixture()+self.fixture())
class HomeSnsFaviconPatchTests(unittest.TestCase):
    def test_exact_reversible(self):
        import patch_home_sns_favicon as fix
        old = b"<head>"+fix.OLD_ICON+fix.VALID_ICON+b"</head><body>"+b"\n".join(fix.OLD_LISTENERS)+b"</body>"
        updated = fix.patch(old)
        self.assertIn(fix.NEW_ICON,updated)
        for before,after in zip(fix.OLD_LISTENERS,fix.NEW_LISTENERS):
            self.assertNotIn(before,updated)
            self.assertEqual(updated.count(after),1)
            updated=updated.replace(after,before,1)
        self.assertEqual(updated.replace(fix.NEW_ICON,fix.OLD_ICON,1),old)
        for bad in (old.replace(fix.OLD_ICON,b""), old+fix.OLD_LISTENERS[0], fix.patch(old)):
            with self.assertRaises(ValueError): fix.patch(bad)

if __name__ == "__main__":
    unittest.main()
