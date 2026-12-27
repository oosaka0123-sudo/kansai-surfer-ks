from unittest import TestCase, mock
from scripts import ks_point_release as ks

A, B, C = (b"<html>" + x + b"</html>" for x in [b"a", b"b", b"c"])


class ReleaseTests(TestCase):
    def test_matrix(self):
        for reads, apply, valid, writes, fail in [
                ([A], False, True, [], False),
                ([B], True, True, [], False),
                ([C], False, True, [], True),
                ([A], False, False, [], True),
                ([B], False, False, [], True),
                ([C], True, True, [], True),
                ([A, C], True, True, [], True),
                ([A, A, B], True, True, [B], False),
                ([A, A, B, B, A], True, False, [B, A], True),
                ([A, A, B, C], True, False, [B], True)]:
            with mock.patch.object(ks, "read", side_effect=reads), \
                    mock.patch.object(ks, "write") as write, \
                    mock.patch.object(ks, "public_matches", return_value=valid):
                args = ("isonoura.html", A, B, apply)
                if fail:
                    self.assertRaises(RuntimeError, ks.release, *args)
                else:
                    ks.release(*args)
                self.assertEqual([c.args[1] for c in write.call_args_list], writes)

    def test_invalid(self):
        for page in ["index.html", "../isonoura.html", "admin/config.php"]:
            self.assertRaises(RuntimeError, ks.release, page, A, B, True)

    def test_stage_before_rename(self):
        for data, live, ok in [(B, A, True), (C, A, False), (B, C, False)]:
            with mock.patch.object(ks, "connect") as connect:
                ftp = connect.return_value.__enter__.return_value
                versions = iter([data, live])
                ftp.retrbinary.side_effect = lambda cmd, callback: callback(next(versions))
                if ok:
                    ks.write("isonoura.html", B, A)
                else:
                    self.assertRaises(RuntimeError, ks.write, "isonoura.html", B, A)
                self.assertEqual(ftp.rename.called, ok)
                self.assertTrue(ftp.storbinary.call_args.args[0].startswith("STOR .ks-"))

    def test_no_anonymous_login(self):
        with mock.patch.dict(ks.os.environ, {}, clear=True), mock.patch.object(ks, "FTP_TLS") as client:
            self.assertRaises(RuntimeError, ks.connect)
            client.assert_not_called()
