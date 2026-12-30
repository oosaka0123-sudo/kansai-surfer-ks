import unittest
from unittest.mock import patch
from scripts import publish_shimanto_area as core
from scripts import publish_shimanto_area_update as updater
from test_shimanto_area_release import FakeFTP

OLD=b"<html>old</html>"
NEW=b"<html>new</html>"


class UpdateTests(unittest.TestCase):
    def call(self,ftp,publish,baseline=core.digest(OLD),target="page_update",before=OLD,after=NEW):
        directory,name,urls=updater.PAGE_DIR,updater.PAGE_NAME,updater.PAGE_URLS
        if target=="sitemap":
            directory,name,urls=updater.SITEMAP_DIR,updater.SITEMAP_NAME,updater.SITEMAP_URLS
        with patch.object(updater,"candidate",return_value=(directory,name,urls,after)):
            def public(url):
                return (200,ftp.files[name]) if url in urls else (200,b"page")
            return updater.release(ftp,target,baseline,core.digest(after),publish,public)
    def test_readonly(self):
        ftp=FakeFTP({"index.html":OLD,"data.json":b"keep"})
        self.assertIn("preflight",self.call(ftp,False))
        self.assertEqual(ftp.writes,[])
    def test_update(self):
        ftp=FakeFTP({"index.html":OLD,"data.json":b"keep"})
        self.assertIn("verification passed",self.call(ftp,True))
        self.assertEqual(ftp.files,{"index.html":NEW,"data.json":b"keep"})
    def test_wrong_baseline(self):
        ftp=FakeFTP({"index.html":OLD})
        with self.assertRaises(RuntimeError): self.call(ftp,True,core.digest(b"unexpected"))
        self.assertEqual(ftp.writes,[])
    def test_sitemap_only_one_entry(self):
        before=b"<urlset>\n</urlset>\n"
        after=before.replace(b"</urlset>",b"  <url><loc>https://kansai.rss7.net/shimanto/</loc></url>\n</urlset>")
        ftp=FakeFTP({"sitemap-pages.xml":before,"sitemap.xml":b"keep"})
        self.assertIn("verification passed",self.call(ftp,True,core.digest(before),"sitemap",before,after))
        self.assertEqual(ftp.files,{"sitemap-pages.xml":after,"sitemap.xml":b"keep"})
    def test_sitemap_extra_changes_stopped(self):
        before=b"<urlset>\n</urlset>\n"
        after=b"<urlset>\n<extra/>\n  <url><loc>https://kansai.rss7.net/shimanto/</loc></url>\n</urlset>\n"
        ftp=FakeFTP({"sitemap-pages.xml":before})
        with self.assertRaises(RuntimeError):self.call(ftp,True,core.digest(before),"sitemap",before,after)
        self.assertEqual(ftp.writes,[])

if __name__=="__main__":unittest.main()
