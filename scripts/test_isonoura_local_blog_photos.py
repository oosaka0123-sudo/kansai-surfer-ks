import unittest
from patch_isonoura_local_blog_photos import patch,STYLE_END,STYLE_WITH_PHOTOS,LINK_LINE,LINK_WITH_PHOTOS

class IsonouraPhotoTests(unittest.TestCase):
    def fixture(self,nl=b"\n"):
        return (b'<style id="ks-local-home-grid-style">\n'+STYLE_END+b'\n<section><ul id="ks-local-home-titles" data-region="wakayama"></ul>\n<script>\n'+LINK_LINE+b'\n</script></section><div id="isonouraBlogGrid"></div>').replace(b"\n",nl)
    def test_exact_scoped_changes(self):
        for nl in (b"\n",b"\r\n"):
            original=self.fixture(nl)
            result=patch(original)
            reversed_result=result.replace(STYLE_WITH_PHOTOS.replace(b"\n",nl),STYLE_END.replace(b"\n",nl),1).replace(LINK_WITH_PHOTOS.replace(b"\n",nl),LINK_LINE.replace(b"\n",nl),1)
            self.assertEqual(reversed_result,original)
            self.assertIn(b'image.loading = "lazy"',result)
            self.assertIn(b'post.image.startsWith(post.url)',result)
    def test_reject_other_page(self):
        with self.assertRaises(ValueError): patch(self.fixture().replace(b' data-region="wakayama"',b''))
    def test_reject_duplicate(self):
        with self.assertRaises(ValueError): patch(patch(self.fixture()))

if __name__ == "__main__":
    unittest.main()
