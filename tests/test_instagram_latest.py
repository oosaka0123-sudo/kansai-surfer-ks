import datetime as dt
import unittest
from scripts.instagram_latest import collect, select, Failure
NOW=dt.datetime(2026,12,12,tzinfo=dt.timezone.utc)
def row(code,time):
    return {"permalink":"https://www.instagram.com/p/"+code+"/","timestamp":time}
OLD=row("Old123","2026-12-10T00:00:00Z")
NEW=row("New123","2026-12-11T00:00:00Z")
class InstagramTests(unittest.TestCase):
    def test_order(self):
        for rows in ([OLD,NEW],[NEW,OLD],[OLD,NEW,NEW]):
            self.assertTrue(select(rows,NOW)["permalink"].endswith("New123/"))
    def test_invalid(self):
        for rows in ([],[dict(NEW,permalink="https://evil.invalid/")],[dict(NEW,timestamp="2026-12-13T00:00:00Z")],[NEW,dict(OLD,timestamp=NEW["timestamp"])],[dict(NEW,timestamp="bad")]):
            with self.assertRaises(Failure): select(rows,NOW)
    def run_case(self,kind="IMAGE",assigned=True,user="kansaisurfer.ks",missing=False):
        from scripts.instagram_latest import TARGET
        def get(path,params):
            if path=="me/assigned_instagram_accounts":
                return {"data":[{"id":"123"},{"id":TARGET if assigned else "99"}]}
            if path==TARGET:return {"id":TARGET,"username":user}
            if path=="456/children":return {"data":[{"media_type":"IMAGE","media_url":"cover"}]}
            self.assertEqual(path,TARGET+"/media")
            self.assertEqual(params["limit"],"5")
            return {"data":[OLD,dict(NEW,id="456",media_type=kind,media_url="photo",
                    media_product_type="REELS" if kind=="VIDEO" else "FEED",
                    thumbnail_url=None if missing else "thumb")]}
        return collect(get,lambda:NOW,lambda url:url)
    def test_covers(self):
        for kind,cover in (("IMAGE","photo"),("VIDEO","thumb"),("CAROUSEL_ALBUM","cover")):
            self.assertEqual(self.run_case(kind)["webp"],cover)
    def test_reject(self):
        for args in (dict(assigned=False),dict(user="wrong"),dict(kind="VIDEO",missing=True)):
            with self.assertRaises(Failure):self.run_case(**args)
    def test_offline_preserves_file(self):
        import sys,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from scripts.instagram_latest import main
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"cache.json"
            p.write_text("previous")
            with patch.object(sys,"argv",["check",str(p)]), patch("scripts.instagram_latest.api_get",side_effect=Failure("offline")):
                with self.assertRaises(Failure):main()
            self.assertEqual(p.read_text(),"previous")
