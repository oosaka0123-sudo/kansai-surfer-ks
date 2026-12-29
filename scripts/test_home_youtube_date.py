import pathlib,sys,unittest,json
from datetime import datetime,timezone
sys.path.insert(0,str(pathlib.Path(__file__).parent))
import patch_home_youtube_date as p
import refresh_home_youtube_metadata as m

class Tests(unittest.TestCase):
 def test_exact_patch(self):
  b=b"<section>"+p.FRAME+b"></iframe>\n"+p.ANCHOR+b"></a></section>tail"
  out=p.patch(b)
  self.assertIn(p.FRAME.replace(b"<iframe ",b'<iframe id="ks-youtube-frame" '),out)
  self.assertTrue(out.endswith(b"tail"))
  self.assertRaises(ValueError,p.patch,out)
 def test_actual_acquisition_not_publish_date(self):
  feed=f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="{m.NS["yt"]}"><entry><yt:channelId>{m.CHANNEL}</yt:channelId><yt:videoId>abcdEFGH123</yt:videoId><published>2026-12-28T05:00:00Z</published></entry><entry><yt:channelId>{m.CHANNEL}</yt:channelId><yt:videoId>ZYXWVU12345</yt:videoId><published>2026-12-29T05:00:00Z</published></entry></feed>'.encode()
  now=datetime(2026,12,30,tzinfo=timezone.utc)
  got=json.loads(m.parse(feed,now))
  self.assertEqual(got['video_id'],'ZYXWVU12345')
  self.assertEqual(got['acquired_at'],now.isoformat())
  self.assertNotEqual(got['published_at'],got['acquired_at'])
  self.assertRaises(ValueError,m.parse,feed.replace(m.CHANNEL.encode(),b"other"),now)
  self.assertRaises(ValueError,m.parse,b"<bad/>",now)
if __name__=="__main__":unittest.main()
