import datetime as dt
import ftplib
import io
import json
import unittest
from scripts import publish_instagram_cache as p
from scripts.instagram_latest import Failure, ACCOUNT, iso

def fixture():
    now=dt.datetime.now(dt.timezone.utc)
    return {"account":ACCOUNT,"permalink":"https://www.instagram.com/reel/Example123/","published_at":iso(now-dt.timedelta(minutes=20)),"checked_at":iso(now)}
class FakeFTP:
    def __init__(self, files=None):
        self.files=dict(files or {})
        self.writes=[]
    def mlsd(self):
        return [(k,{"type":"file"}) for k in self.files]
    def retrbinary(self,cmd,cb):
        cb(self.files[cmd.split(" ",1)[1]])
    def storbinary(self,cmd,stream):
        name=cmd.split(" ",1)[1]
        self.files[name]=stream.read()
        self.writes.append(name)
    def rename(self,src,dst):
        self.files[dst]=self.files.pop(src)
        self.writes.append(dst)
    def delete(self,name):
        self.files.pop(name)
        self.writes.append(name)
class CacheTest(unittest.TestCase):
    def test_valid_cache(self):
        result=fixture()
        self.assertEqual(json.loads(p.encode(result)),result)
    def test_wrong_account_and_stale(self):
        for data in [dict(fixture(),account="wrong"),dict(fixture(),checked_at="2025-01-01T00:00:00Z"),dict(fixture(),permalink="https://evil.invalid/")]:
            with self.assertRaises(Failure): p.encode(data)
    def test_create_and_update_only_cache(self):
        ftp=FakeFTP({"line_posts.json":b"untouched"})
        data=p.encode(fixture())
        p.replace(ftp,None,data,".ks-ig-123-1.tmp")
        self.assertEqual(p.snapshot(ftp),data)
        next_data=p.encode(dict(fixture(),permalink="https://www.instagram.com/p/NewPost123/"))
        p.replace(ftp,data,next_data,".ks-ig-123-2.tmp")
        self.assertEqual(p.snapshot(ftp),next_data)
        self.assertEqual(ftp.files["line_posts.json"],b"untouched")
        self.assertEqual(set(ftp.files),{"line_posts.json",p.NAME})
    def test_refuse_concurrent_change(self):
        data=p.encode(fixture())
        ftp=FakeFTP({p.NAME:data})
        with self.assertRaises(Failure):p.replace(ftp,None,data,".ks-ig-123-1.tmp")
        self.assertEqual(ftp.writes,[])
    def test_refuse_invalid_existing_cache(self):
        ftp=FakeFTP({p.NAME:b"not JSON"})
        with self.assertRaises(Failure):p.snapshot(ftp)
    def test_refuse_invalid_stage(self):
        ftp=FakeFTP()
        with self.assertRaises(Failure):p.replace(ftp,None,p.encode(fixture()),"../index.html")
        self.assertEqual(ftp.writes,[])
if __name__=="__main__":unittest.main()
