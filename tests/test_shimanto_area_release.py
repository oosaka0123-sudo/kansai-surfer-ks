import unittest
from scripts import publish_shimanto_area as release

DATA = b"<html>test</html>"


class FakeFTP:
    def __init__(self, files=None):
        self.files = dict(files or {})
        self.writes = []
    def cwd(self, path):
        self.path = path
    def pwd(self):
        return self.path
    def nlst(self):
        return list(self.files)
    def retrbinary(self, command, receiver):
        receiver(self.files[command.split(" ", 1)[1]])
    def storbinary(self, command, stream):
        name = command.split(" ", 1)[1]
        self.writes.append(name)
        self.files[name] = stream.read()
    def rename(self, old, new):
        self.files[new] = self.files.pop(old)
    def delete(self, name):
        assert name.startswith(".ks-shimanto-")
        self.files.pop(name, None)


class ReleaseTests(unittest.TestCase):
    def baseline(self, url):
        return (500 if url.endswith("index.html") else 403), b""
    def test_preflight_is_read_only(self):
        ftp = FakeFTP({"spot-candidates.json": b"keep"})
        self.assertIn("preflight", release.release(ftp, DATA, False, self.baseline))
        self.assertEqual(ftp.files, {"spot-candidates.json": b"keep"})
        self.assertEqual(ftp.writes, [])
    def test_publish_only_index(self):
        ftp = FakeFTP({"spot-candidates.json": b"keep"})
        def read(url):
            return (200, DATA) if "index.html" in ftp.files else self.baseline(url)
        self.assertIn("verification passed", release.release(ftp, DATA, True, read))
        self.assertEqual(ftp.files, {"spot-candidates.json": b"keep", "index.html": DATA})
    def test_existing_different_never_overwritten(self):
        ftp = FakeFTP({"index.html": b"existing"})
        with self.assertRaises(RuntimeError):
            release.release(ftp, DATA, True, self.baseline)
        self.assertEqual(ftp.files["index.html"], b"existing")
        self.assertEqual(ftp.writes, [])
    def test_existing_matching_no_write(self):
        ftp = FakeFTP({"index.html": DATA})
        self.assertIn("already", release.release(ftp, DATA, True, lambda _: (200, DATA)))
        self.assertEqual(ftp.writes, [])
    def test_baseline_change_stops(self):
        ftp = FakeFTP()
        with self.assertRaises(RuntimeError):
            release.release(ftp, DATA, True, lambda _: (200, b"other"))
        self.assertEqual(ftp.writes, [])
    def test_concurrent_creation_preserved(self):
        ftp = FakeFTP()
        orig = ftp.storbinary
        def write(cmd, stream):
            orig(cmd, stream)
            ftp.files["index.html"] = b"concurrent"
        ftp.storbinary = write
        with self.assertRaises(RuntimeError):
            release.release(ftp, DATA, True, self.baseline)
        self.assertEqual(ftp.files, {"index.html": b"concurrent"})


if __name__ == "__main__":
    unittest.main()

