from pathlib import Path
import runpy, subprocess, unittest
from tempfile import TemporaryDirectory
mod = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/patch-guide-glow.py'))
class GuideGlowTest(unittest.TestCase):
    def test_nine_exact_changes(self):
        for spot in mod['SPOTS']:
            with self.subTest(spot=spot):
                name=spot+'.html'
                old=subprocess.check_output(['git','show',mod['BASE']+':'+name])
                new=Path(name).read_bytes()
                self.assertEqual(mod['patch'](old,spot).replace(b'\r\n',b'\n'),new.replace(b'\r\n',b'\n'))
                before=mod['anchor'](old,spot)
                after=mod['anchor'](new,spot)
                self.assertEqual(before.split(b'>',1)[1].replace(b'\r\n',b'\n'),after.split(b'>',1)[1].replace(b'\r\n',b'\n'))
                self.assertEqual(new.count(b'id="ks-guide-glow-style"'),1)
                self.assertIn(b'From Uiverse.io by bhaveshxrawat',new)
                self.assertIn(b'MIT License, Copyright (c) bhaveshxrawat (Bhavesh Rawat)',new)
                with self.assertRaises(ValueError):mod['patch'](new,spot)
                altered=old.replace(before,before.replace(b'</a>',b'changed</a>'),1)
                with self.assertRaises(ValueError):mod['patch'](altered,spot,old)
                extra=old.replace(b'</head>',b'<!-- live only marker --></head>',1)
                self.assertIn(b'<!-- live only marker -->',mod['patch'](extra,spot,old))
if __name__=='__main__':unittest.main()
