import pathlib,sys,unittest,json
from datetime import datetime,timezone
from urllib.error import HTTPError,URLError
from unittest.mock import Mock,patch
from contextlib import redirect_stdout
from io import StringIO
import ssl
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
class RetryTests(unittest.TestCase):
 def test_transient_read_retries_then_success(self):
  response=Mock(status=200)
  response.__enter__=Mock(return_value=response)
  response.__exit__=Mock(return_value=False)
  response.read.return_value=b"atom"
  opener=Mock(side_effect=[HTTPError(m.FEED,429,"private message",{},None),URLError("private reason"),response])
  sleep=Mock()
  logs=StringIO()
  with redirect_stdout(logs):
   self.assertEqual(m.fetch_feed(opener,sleep),b"atom")
  self.assertEqual(opener.call_count,3)
  self.assertEqual([x.args[0] for x in sleep.call_args_list],[3,9])
  self.assertIn("HTTP 429",logs.getvalue())
  self.assertNotIn("private",logs.getvalue())

 def test_permanent_denial_stops(self):
  for exc in (HTTPError(m.FEED,403,"private",{},None),URLError(ssl.SSLError("private")),HTTPError(m.FEED,429,"private",{"Retry-After":"120"},None)):
   opener=Mock(side_effect=exc);sleep=Mock()
   with self.assertRaises(type(exc)):m.fetch_feed(opener,sleep)
   self.assertEqual(opener.call_count,1);sleep.assert_not_called()

 def test_max_attempts_and_preserve_cache(self):
  opener=Mock(side_effect=HTTPError(m.FEED,503,"private",{},None));sleep=Mock()
  with self.assertRaises(HTTPError):m.fetch_feed(opener,sleep)
  self.assertEqual(opener.call_count,3)
  with patch.object(m,"fetch_feed",side_effect=HTTPError(m.FEED,429,"private",{},None)),patch.object(m,"FTP_TLS") as ftp:
   logs=StringIO()
   with redirect_stdout(logs),self.assertRaises(HTTPError):m.run()
   ftp.assert_not_called()
   self.assertIn("RSS fetch failed: HTTP 429",logs.getvalue())
   self.assertNotIn("private",logs.getvalue())

 def test_invalid_feed_stops_before_ftp(self):
  with patch.object(m,"fetch_feed",return_value=b"invalid XML"),patch.object(m,"FTP_TLS") as ftp:
   logs=StringIO()
   with redirect_stdout(logs),self.assertRaises(Exception):m.run()
   ftp.assert_not_called()
   self.assertIn("Atom validation failed: Invalid XML",logs.getvalue())

 def test_retry_after_and_no_secret_text(self):
  response=Mock(status=200)
  response.__enter__=Mock(return_value=response)
  response.__exit__=Mock(return_value=False)
  response.read.return_value=b"data"
  sleep=Mock()
  self.assertEqual(m.fetch_feed(Mock(side_effect=[HTTPError(m.FEED,429,"private",{"Retry-After":"12"},None),response]),sleep),b"data")
  sleep.assert_called_once_with(12)
  self.assertEqual(m.safe_error(ValueError("TOP SECRET")),"Validation error")
  self.assertEqual(m.safe_error(RuntimeError("TOP SECRET")),"Operation error")

if __name__=="__main__":unittest.main()
