#!/usr/bin/env python3
"""Unit tests for public backup security guardrails."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import backup_artifact_guard as guard
import check_public_backup_guardrails as auditor


class TestBackupArtifactGuard(unittest.TestCase):
    def test_reject_link_before_archiving(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "link").symlink_to(root / "missing")
            self.assertTrue(guard.check_directory(root))
            with self.assertRaisesRegex(ValueError, "symlinks"):
                guard.encrypt_backup(root, root / "archive.gpg")

    def test_manual_originals_are_encrypted(self):
        workflows = Path(__file__).resolve().parents[1] / ".github/workflows"
        for name in ("add-footer-nakama-link", "add-local-blog-nav-link", "add-local-blog-related"):
            body = (workflows / (name + ".yml")).read_text()
            self.assertIn("/backup.tar.gpg\n          if-no-files-found: error", body)
            self.assertLess(body.index("backup_artifact_guard.py encrypt-backup"), body.rindex("actions/upload-artifact@"))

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


    def test_rejects_multiline_or_blank_key(self):
        for key in ("short\n" + "a" * 40, "a" * 32 + "\r", "a" * 32 + "\x00", " " * 40):
            with mock.patch.object(guard.os, "environ", {"KS_TEST_KEY": key}):
                with self.assertRaises(ValueError):
                    guard._require_passphrase("KS_TEST_KEY")

    def test_preserves_existing_encrypted_output(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {"KS_TEST_KEY": "a" * 40}):
            src = Path(td) / "src.txt"
            src.write_text("synthetic")
            dest = Path(td) / "out.gpg"
            dest.write_bytes(b"previous encrypted fixture")
            with mock.patch.object(guard.subprocess, "run") as run:
                with self.assertRaises(FileExistsError):
                    guard.encrypt_backup(src, dest, env_var="KS_TEST_KEY")
                run.assert_not_called()
            self.assertEqual(dest.read_bytes(), b"previous encrypted fixture")

    def test_unverified_ciphertext_never_gets_output_name(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, {"KS_TEST_KEY": "a" * 40}):
            src = Path(td) / "src.txt"
            src.write_text("synthetic")
            dest = Path(td) / "out.gpg"
            def fake_run(args, **kwargs):
                if "--symmetric" in args:
                    self.assertIn("--s2k-mode", args)
                    self.assertIn("SHA256", args)
                    Path(args[args.index("--output")+1]).write_bytes(b"cipher fixture")
                    return mock.Mock()
                return mock.Mock(stdout=b"wrong tar bytes")
            with mock.patch.object(guard.subprocess, "run", side_effect=fake_run):
                with self.assertRaisesRegex(RuntimeError, "round-trip"):
                    guard.encrypt_backup(src, dest, env_var="KS_TEST_KEY")
            self.assertFalse(dest.exists())
            self.assertEqual(list(Path(td).glob(".ks-cipher-*")), [])


class TestWorkflowAuditor(unittest.TestCase):
    def test_ftp_directory_artifact_requires_review_and_exact_baseline(self):
        # Synthetic fixture; never contacts an FTP host or reads real credentials.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wf = root / ".github/workflows/fixture.yml"
            wf.parent.mkdir(parents=True)
            wf.write_text(
                "jobs:\n  deploy:\n    env:\n"
                "      FTP_USER: ${{ secrets.TEST_FTP_USER }}\n"
                "    steps:\n      - uses: actions/upload-artifact@v4\n"
                "        with:\n          path: output\n",
                encoding="utf-8",
            )
            self.assertTrue(any("FTP_ARTIFACT_REVIEW_REQUIRED" in v
                                for v in auditor.audit_repository(root)))
            baseline = root / auditor.LEGACY_PATH
            baseline.parent.mkdir()
            baseline.write_text(json.dumps({
                wf.relative_to(root).as_posix(): hashlib.sha256(wf.read_bytes()).hexdigest()
            }), encoding="utf-8")
            self.assertEqual(auditor.audit_repository(root), [])
            wf.write_text(wf.read_text() + "# modified\n")
            self.assertTrue(any("FTP_ARTIFACT_REVIEW_REQUIRED" in v
                                for v in auditor.audit_repository(root)))
            wf.write_text("jobs:\n  deploy:\n    steps:\n      - run: echo public output\n")
            self.assertEqual(auditor.audit_repository(root), [])

    def test_blocks_quoted_upload_artifact_yaml(self):
        # Quoted YAML keys and values are valid; neither may bypass either rule.
        for key in ("uses", "'uses'", '"uses"'):
            for value in ("actions/upload-artifact@v4",
                          "'actions/upload-artifact@v4'",
                          '"actions/upload-artifact@v4"'):
                with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    wf = root / ".github/workflows/fixture.yml"
                    wf.parent.mkdir(parents=True)
                    wf.write_text(
                        "jobs:\n  deploy:\n    env:\n"
                        "      FTP_USER: ${{ secrets.TEST_FTP_USER }}\n"
                        f"    steps:\n      - {key}: {value}\n"
                        "        with:\n          path: original.php\n",
                        encoding="utf-8",
                    )
                    findings = auditor.audit_repository(root)
                    self.assertTrue(any("UNENCRYPTED_SENSITIVE_ARTIFACT" in v for v in findings))
                    self.assertTrue(any("FTP_ARTIFACT_REVIEW_REQUIRED" in v for v in findings))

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

    def test_allows_public_html_maps_embed_key_only(self) -> None:
        fake_maps = "AIza" + ("C" * 35)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "guide.html").write_text(
                f'<iframe src="https://www.google.com/maps/embed/v1/place?q=test&key={fake_maps}"></iframe>\n'
                f'<script id="guide-places-ui" data-key="{fake_maps}"></script>\n',
                encoding="utf-8",
            )
            self.assertEqual(guard.check_directory(root), [])

            # Same pattern in a JS or JSON file must still be blocked
            (root / "config.json").write_text(f'{{"key": "{fake_maps}"}}', encoding="utf-8")
            v = guard.check_directory(root)
            self.assertEqual(len(v), 1)
            self.assertIn("google_api_key", v[0])
            self.assertNotIn(fake_maps, v[0])

    def test_blocks_non_fail_closed_encryption_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "bad-enc.yml").write_text(
                """name: Soft skip encryption
jobs:
  deploy:
    steps:
      - run: |
          echo "encrypted=false" >> "$GITHUB_OUTPUT"
          python3 scripts/backup_artifact_guard.py encrypt-backup --src a --out b.tar.gpg
""",
                encoding="utf-8",
            )
            violations = auditor.audit_repository(repo)
            self.assertTrue(any("NON_FAIL_CLOSED_ENCRYPTION" in v for v in violations))

    def test_current_repository_passes_guardrails_and_wiring(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        self.assertEqual(auditor.audit_repository(repo_root), [])

        # patch-auto-wave-today-research.yml must be manual-only and fail-closed before FTP
        patch_wf = (repo_root / ".github/workflows/patch-auto-wave-today-research.yml").read_text(encoding="utf-8")
        self.assertNotIn("\n  push:", patch_wf)
        self.assertLess(
            patch_wf.index("Require backup encryption key before any production change"),
            patch_wf.index("Deploy patched PHP, verify, and auto-rollback on error"),
        )
        self.assertLess(
            patch_wf.index("Upload encrypted backup artifact before production write"),
            patch_wf.index("Deploy patched PHP, verify, and auto-rollback on error"),
        )

        # These recurring paths keep their rollback copy in the current runner;
        # require the same check before any publish and forbid a public upload.
        for wf_name, publish_step in (
            ("publish-evening-forecast.yml", "Publish single article and articles.json with rollback"),
            ("kansai-home-daily-blog-link.yml", "Swap the notice for the link and verify both public routes"),
        ):
            txt = (repo_root / ".github/workflows" / wf_name).read_text(encoding="utf-8")
            self.assertNotIn("actions/upload-artifact@", txt)
            self.assertLess(txt.index("backup_artifact_guard.py check-dir"), txt.index(publish_step))


if __name__ == "__main__":
    unittest.main()
