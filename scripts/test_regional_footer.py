import unittest
from pathlib import Path
from regional_footer import patch,URLS,OLD_FRAGMENT,FRAGMENT
class FooterTest(unittest.TestCase):
    def test_sample(self):
        source='<main>original</main>\n<footer>\n  <div class="attr">© 2026 KS</div>\n</footer>\n<script>keep()</script>'.encode()
        out=patch(source)
        self.assertTrue(out.startswith(b'<main>original</main>'))
        self.assertTrue(out.endswith(b'</footer>\n<script>keep()</script>'))
        self.assertEqual(patch(out),out)
        for u in URLS:self.assertEqual(out.count(u),1)
    def test_upgrade(self):
        for nl in [b'\n',b'\r\n']:
            source=b'<main>keep</main>'+nl+b'<footer>'+nl+OLD_FRAGMENT.replace(b'\n',nl)+nl+b'</footer>'
            out=patch(source)
            self.assertEqual(out,source.replace(OLD_FRAGMENT.replace(b'\n',nl),FRAGMENT.replace(b'\n',nl)))
            self.assertEqual(patch(out),out)
    def test_crlf(self):
        source=b'<footer>\r\n</footer>\r\n'
        out=patch(source)
        self.assertNotIn(b'\n',out.replace(b'\r\n',b''))
        self.assertEqual(patch(out),out)
    def test_reject(self):
        for bad in [b'no footer',b'<footer></footer><footer></footer>',b'<footer>https://kanto.rss7.net/</footer>']:
            with self.assertRaises(ValueError):patch(bad)
    def test_repo_pages(self):
        for name in ['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto']:
            data=Path(name+'.html').read_bytes()
            self.assertEqual(patch(data),data,name)
if __name__=='__main__':unittest.main()
