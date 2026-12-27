from unittest import TestCase, mock
from pathlib import Path
import tempfile
from scripts import ks_private_backup as backup
from scripts.backup_artifact_guard import decrypt_backup
import json

class FakeFTP:
    def __init__(self, root):
        self.root = root
    def mlsd(self, remote, facts):
        return self.root[remote]
    def retrbinary(self, command, consume):
        consume(b"abc")

class PrivateBackupTests(TestCase):
    def test_rooted_transfer_hash_and_count(self):
        tree = {"/kansai":[("data",{"type":"dir"}),("index.html",{"type":"file","size":"3"})],
                "/kansai/data":[("public.json",{"type":"file","size":"3"})]}
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"source"
            records, dirs, size=backup.download_tree(FakeFTP(tree),target,100)
            self.assertEqual(size,6)
            self.assertEqual(len(records),2)
            self.assertEqual((target/"data/public.json").read_bytes(),b"abc")
            self.assertEqual(dirs,["/data","/"])

    def test_path_traversal_and_unknown_types_fail(self):
        for n in ("..","../admin","a/b","a\\b","CON","x.","bad\nname"):
            with self.assertRaises(RuntimeError):
                backup.validated_name(n)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                backup.download_tree(FakeFTP({"/kansai":[("link",{"type":"os.unix=slink"})]}),Path(d)/"x",100)

    def test_transfer_and_size_limit_fail(self):
        with tempfile.TemporaryDirectory() as d:
            for i,(reported,limit) in enumerate([(4,100),(3,2)]):
                with self.assertRaises(RuntimeError):
                    backup.download_tree(FakeFTP({"/kansai":[("a",{"type":"file","size":str(reported)})]}),Path(d)/str(i),limit)

    def test_local_fixture_backup_and_restore_no_raw_output(self):
        # Synthetic mock transport even when unit tests run in CI.
        tree={"/kansai":[("index.html",{"type":"file","size":"3"})]}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(backup.os.environ, {"GITHUB_ACTIONS":"false", backup.PRIVATE_KEY:"synthetic-local-fixture-key-0123456789abcd"}), \
                mock.patch.object(backup,"connect") as connect:
            root=Path(d);out=root/"private";out.mkdir()
            connect.return_value.__enter__.return_value=FakeFTP(tree)
            filename,count,size=backup.make_backup(out,100)
            self.assertEqual((count,size),(1,3))
            self.assertEqual([x.name for x in out.iterdir()],[filename])
            dest=root/"restored"
            decrypt_backup(out/filename,dest,env_var=backup.PRIVATE_KEY)
            self.assertEqual((dest/"kansai/index.html").read_bytes(),b"abc")
            manifest=json.loads((dest/"private-backup-manifest.json").read_text())
            self.assertEqual(manifest["files"][0]["path"],"index.html")

    def test_sync_destination_is_rejected_before_login(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(backup.os.environ,{"GITHUB_ACTIONS":"false"}), mock.patch.object(backup,"connect") as connect:
            p=Path(d)/"OneDrive - Personal";p.mkdir()
            with self.assertRaisesRegex(RuntimeError,"private local"):
                backup.make_backup(p,100)
            connect.assert_not_called()

    def test_public_ci_cannot_backup(self):
        with mock.patch.dict(backup.os.environ,{"GITHUB_ACTIONS":"true"}), mock.patch.object(backup,"connect") as connect:
            with self.assertRaisesRegex(RuntimeError,"prohibited"):
                backup.make_backup(Path("/tmp"),100)
            connect.assert_not_called()
