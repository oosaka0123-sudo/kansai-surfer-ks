import unittest
from patch_static_sister_sites import patch, ALL, COPY, NAKAMA, HOSTS
from patch_home_sister_sites import OLD,NEW,STYLE

def page(old=True, newline="\n"):
    s=b'<html><head><title>Keep</title></head><body><footer>\n  <img src="/img/logo-ks-white.png">\n'
    if old:s+=OLD.encode()+b'\n'
    s+=NAKAMA+b'>Keep</div>\n'+COPY+b'\n</footer><script>keep()</script></body></html>'
    return s.replace(b'\n',newline.encode())
class Tests(unittest.TestCase):
    def test_replace_and_insert_exact(self):
        for old in (False,True):
            for newline in ('\n','\r\n'):
                data=page(old,newline)
                after=patch(data)
                n=lambda s:s.replace('\n',newline).encode()
                restored=after.replace(n(STYLE),b'',1).replace(n(NEW) if old else n(NEW+ '\n'),n(OLD) if old else b'',1)
                self.assertEqual(restored,data)
                self.assertEqual(patch(after),after)
                self.assertTrue(all(after.count(h)==1 for h in HOSTS))
    def test_add_without_nakama(self):
        data=page(False).replace(NAKAMA+b'>Keep</div>\n',b'')
        self.assertLess(patch(data).index(NEW.encode()),patch(data).index(COPY))
    def test_refuse_drift(self):
        before=page()
        for invalid in [before.replace(OLD.encode(),OLD.encode()+OLD.encode()),before.replace(b'0.68rem',b'0.69rem'),before.replace(b'</head>',b''),before.replace(COPY,b''),page(False).replace(COPY,HOSTS[0]+COPY),patch(before).replace(b'nofollow',b'follow')]:
            with self.assertRaises(ValueError):patch(invalid)
    def test_scope(self):
        self.assertEqual(len(ALL),40)
        self.assertNotIn('index.html',ALL)
        self.assertTrue(all(p.endswith('.html') for p in ALL))
        self.assertTrue(all(not p.startswith(('blog/','daily/','local-blog/','admin/','data/')) for p in ALL))
if __name__=="__main__":unittest.main()
