from unittest import TestCase, mock
import hashlib
from scripts import ks_point_release as ks

A, B, C = (b"<html>" + x + b"</html>" for x in [b"a", b"b", b"c"])


class ReleaseTests(TestCase):
    def test_matrix(self):
        for reads, apply, valid, writes, fail in [
                ([A], False, [True], [], False),
                ([B], True, [True], [], False),
                ([C], False, [], [], True),
                ([A], False, [False], [], True),
                ([B], False, [False], [], True),
                ([C], True, [], [], True),
                ([A], True, [False], [], True),
                ([A, C], True, [True], [], True),
                ([A, A, B], True, [True, True], [B], False),
                ([A, A, B, B, A], True, [True, False, True], [B, A], True),
                ([A, A, B, B, A], True, [True, False, False], [B, A], True),
                ([A, A, B, C], True, [True, False], [B], True)]:
            with mock.patch.object(ks, "read", side_effect=reads), \
                    mock.patch.object(ks, "write") as write, \
                    mock.patch.object(ks, "public_matches", side_effect=valid):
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
                name = ftp.storbinary.call_args.args[0].removeprefix("STOR ")
                self.assertRegex(name, r"^\.ks-[0-9a-f]{32}\.html$")
                if ok:
                    ftp.delete.assert_not_called()
                else:
                    ftp.delete.assert_called_once_with(name)

    def test_failed_upload_and_rename_clean_only_temp(self):
        for failure in ("storbinary", "rename"):
            with mock.patch.object(ks, "connect") as connect:
                ftp = connect.return_value.__enter__.return_value
                versions = iter([B, A])
                ftp.retrbinary.side_effect = lambda cmd, callback: callback(next(versions))
                getattr(ftp, failure).side_effect = OSError("mock failure")
                with self.assertRaises(OSError):
                    ks.write("isonoura.html", B, A)
                name = ftp.storbinary.call_args.args[0].removeprefix("STOR ")
                ftp.delete.assert_called_once_with(name)
                self.assertRegex(name, r"^\.ks-[0-9a-f]{32}\.html$")

    def test_cleanup_error_preserves_original_failure(self):
        with mock.patch.object(ks, "connect") as connect, \
                mock.patch("sys.stderr"):
            ftp = connect.return_value.__enter__.return_value
            ftp.storbinary.side_effect = OSError("original failure")
            ftp.delete.side_effect = OSError("cleanup failure")
            with self.assertRaisesRegex(OSError, "original failure"):
                ks.write("isonoura.html", B, A)
            ftp.delete.assert_called_once()
            ftp.rename.assert_not_called()

    def test_read_only_live_inspection(self):
        with mock.patch.object(ks, "read", return_value=A), \
                mock.patch.object(ks, "public_matches", return_value=True), \
                mock.patch.object(ks, "write") as write:
            row = ks.inspect_live("ikumi.html", B)
            self.assertFalse(row["main_matches"])
            self.assertEqual(row["live_sha256"], hashlib.sha256(A).hexdigest())
            self.assertNotIn("body", row)
            self.assertTrue(ks.inspect_live("ikumi.html", A)["main_matches"])
            write.assert_not_called()

    def test_inspection_conflict_and_all_pages(self):
        with mock.patch.object(ks, "read", return_value=A), \
                mock.patch.object(ks, "public_matches", return_value=False), \
                mock.patch.object(ks, "write") as write:
            with self.assertRaisesRegex(RuntimeError, "disagree"):
                ks.inspect_live("ikumi.html", A)
            with self.assertRaisesRegex(RuntimeError, "never writes"):
                ks.inspect_pages("all", True)
            write.assert_not_called()
        with mock.patch.object(ks.Path, "read_bytes", return_value=A), \
                mock.patch.object(ks, "inspect_live", side_effect=lambda p, b: {"path": p, "main_matches": p == "ikumi.html"}), \
                mock.patch.object(ks, "write") as write:
            rows, failed = ks.inspect_pages("all", False, "a"*40, 42)
            self.assertFalse(failed)
            self.assertEqual({r["path"] for r in rows}, ks.PAGES)
            self.assertEqual(sum("verified_record_candidate" in r for r in rows), 1)
            write.assert_not_called()

    def test_no_anonymous_login(self):
        with mock.patch.dict(ks.os.environ, {}, clear=True), mock.patch.object(ks, "FTP_TLS") as client:
            self.assertRaises(RuntimeError, ks.connect)
            client.assert_not_called()
