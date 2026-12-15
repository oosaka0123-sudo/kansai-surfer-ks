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
    def test_paginated(self):
        def get(path,params):
            if path=="me":return {"id":"123","username":"kansaisurfer.ks"}
            if "after" not in params:return {"data":[OLD],"paging":{"next":"ignored","cursors":{"after":"cursor"}}}
            return {"data":[NEW]}
        self.assertTrue(collect(get,lambda:NOW)["permalink"].endswith("New123/"))
    def test_wrong_account(self):
        with self.assertRaises(Failure):collect(lambda *_:{"username":"wrong"},lambda:NOW)
    def test_cursor_loop(self):
        def get(path,params):
            if path=="me":return {"id":"123","username":"kansaisurfer.ks"}
            return {"data":[OLD],"paging":{"next":"ignored","cursors":{"after":"cursor"}}}
        with self.assertRaises(Failure):collect(get,lambda:NOW)
if __name__=="__main__":unittest.main()
