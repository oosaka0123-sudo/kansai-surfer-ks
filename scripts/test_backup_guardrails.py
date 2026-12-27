#!/usr/bin/env python3
"""Unit tests for public backup security guardrails."""

from __future__ import annotations

import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import backup_artifact_guard as guard
import check_public_backup_guardrails as auditor


class TestBackupArtifactGuard(unittest.TestCase):
    def test_allows_clean_static_public_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "index.html").write_text("<html><body>Hello</body></html>", encoding="utf-8")
            (root / "assets").mkdir()
            (root / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")
            (root / "data.json").write_text('{"spot": "isonoura"}', encoding="utf-8")
            self.assertEqual(guard.check_directory(root), [])

    def test_blocks_php_env_htaccess_and_sensitive_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "admin").mkdir()
            (root / "admin" / "config.php").write_text("<?php // cfg", encoding="utf-8")
            (root / "secret" / "includes").mkdir(parents=True)
            (root / "secret" / "includes" / "users.php").write_text("<?php // users", encoding="utf-8")
            (root / ".htaccess").write_text("Deny from all", encoding="utf-8")
            (root / ".env.production").write_text("FOO=bar", encoding="utf-8")
            violations = guard.check_directory(root)
            joined = "\n".join(violations)
            self.assertIn("admin/config.php", joined)
            self.assertIn("secret/includes/users.php", joined)
            self.assertIn(".htaccess", joined)
            self.assertIn(".env.production", joined)

    def test_blocks_secrets_without_echoing_secret_values(self) -> None:
        # Synthetic test token constructed dynamically so static scanners do not flag test code
        fake_anthropic = "sk-" + "ant-" + "api03-" + ("A" * 24)
        fake_google = "AIza" + ("B" * 35)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "sample.js").write_text(
                f'const a = "{fake_anthropic}";\nconst g = "{fake_google}";\n',
                encoding="utf-8",
            )
            violations = guard.check_directory(root)
            self.assertEqual(len(violations), 2)
            joined = "\n".join(violations)
            self.assertIn("anthropic_api_key", joined)
            self.assertIn("google_api_key", joined)
            # Secret values MUST NEVER appear in guardrail output
            self.assertNotIn(fake_anthropic, joined)
            self.assertNotIn(fake_google, joined)

    def test_inspects_nested_zip_and_tar_archives(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zpath = root / "bundle.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("index.html", "<h1>ok</h1>")
                zf.writestr("line/webhook.php", "<?php echo 'hi';")
            violations = guard.check_directory(root)
            self.assertTrue(any("webhook.php" in v for v in violations))

            zpath.unlink()
            tpath = root / "bundle.tar.gz"
            inner_file = Path(td) / "_inner.txt"
            inner_file.write_text("secret_data", encoding="utf-8")
            with tarfile.open(tpath, "w:gz") as tf:
                tf.add(inner_file, arcname="admin/api_error.log")
            inner_file.unlink()
            violations_tar = guard.check_directory(root)
            self.assertTrue(any("admin/api_error.log" in v for v in violations_tar))

    def test_blocks_oversized_full_site_dump(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "big.html").write_bytes(b"a" * 2048)
            violations = guard.check_directory(root, max_total_bytes=1024)
            self.assertTrue(any("exceeds limit" in v for v in violations))

    def test_encrypt_and_decrypt_round_trip(self) -> None:
        env_var = "KS_TEST_BACKUP_ENC_KEY"
        os.environ[env_var] = "unit-test-passphrase-at-least-32-chars-long-012345"
        try:
            with tempfile.TemporaryDirectory() as td:
                src = Path(td) / "src"
                src.mkdir()
                (src / "original.php").write_text("<?php echo 'protected';\n", encoding="utf-8")
                out_gpg = Path(td) / "out" / "backup.tar.gpg"

                guard.encrypt_backup(src, out_gpg, env_var=env_var)
                self.assertTrue(out_gpg.is_file())
                # Encrypted file must not contain plaintext payload
                self.assertNotIn(b"protected", out_gpg.read_bytes())

                restored = Path(td) / "restored"
                guard.decrypt_backup(out_gpg, restored, env_var=env_var)
                self.assertEqual(
                    (restored / "original.php").read_text(encoding="utf-8"),
                    "<?php echo 'protected';\n",
                )
        finally:
            os.environ.pop(env_var, None)

    def test_rejects_short_passphrase(self) -> None:
        env_var = "KS_TEST_SHORT_KEY"
        os.environ[env_var] = "too-short"
        try:
            with tempfile.TemporaryDirectory() as td:
                src = Path(td) / "a.txt"
                src.write_text("hi", encoding="utf-8")
                with self.assertRaises(ValueError):
                    guard.encrypt_backup(src, Path(td) / "a.tar.gpg", env_var=env_var)
        finally:
            os.environ.pop(env_var, None)


class TestWorkflowAuditor(unittest.TestCase):
    def test_blocks_full_site_mirror_with_upload_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            bad_wf = wf_dir / "bad-backup.yml"
            bad_wf.write_text(
                """name: Bad full backup
jobs:
  backup:
    steps:
      - run: |
          lftp -e 'mirror --parallel=6 /kansai /tmp/snap; bye'
      - uses: actions/upload-artifact@v4
        with:
          name: prod-backup
          path: /tmp/snap
""",
                encoding="utf-8",
            )
            violations = auditor.audit_repository(repo)
            self.assertTrue(any("FULL_SITE_PUBLIC_BACKUP" in v for v in violations))

    def test_blocks_unencrypted_php_upload_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            bad_wf = wf_dir / "bad-php.yml"
            bad_wf.write_text(
                """name: Bad php backup
jobs:
  backup:
    steps:
      - uses: actions/upload-artifact@v4
        with:
          name: php-orig
          path: ${{ runner.temp }}/original.php
""",
                encoding="utf-8",
            )
            violations = auditor.audit_repository(repo)
            self.assertTrue(any("UNENCRYPTED_SENSITIVE_ARTIFACT" in v for v in violations))

    def test_allows_encrypted_gpg_upload_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            ok_wf = wf_dir / "ok-gpg.yml"
            ok_wf.write_text(
                """name: Encrypted backup
jobs:
  backup:
    steps:
      - uses: actions/upload-artifact@v4
        with:
          name: php-orig-enc
          path: ${{ runner.temp }}/original.php.tar.gpg
""",
                encoding="utf-8",
            )
            self.assertEqual(auditor.audit_repository(repo), [])

    def test_current_repository_passes_guardrails(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        self.assertEqual(auditor.audit_repository(repo_root), [])


if __name__ == "__main__":
    unittest.main()
