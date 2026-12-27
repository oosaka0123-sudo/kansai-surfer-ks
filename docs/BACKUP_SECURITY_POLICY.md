# Public Backup Security Policy (`kansai-surfer-ks`)

本リポジトリは Public リポジトリとして運用されているため、GitHub Actions Artifact に平文のサーバー側ファイルや認証情報が出力されると、インターネット上から取得可能になります。再発防止のため、以下のルールと自動検査を標準化します。

## 禁止事項

1. **本番全量バックアップの公開Artifact化禁止**
   - `/kansai`・`/nami` 等の本番ルートディレクトリを対象とした `lftp mirror` と `actions/upload-artifact` の組み合わせを禁止します。
2. **危険ファイル・秘密情報の平文アップロード禁止**
   - `.php` / `.env` / `.htaccess` / `.sql` / `.log` / `.bak` / `.key` / `.pem` および `admin/`・`secret/`・`line/webhook.php`・`config.php`・`users.php` 等を平文のまま Artifact へ保存することを禁止します。
3. **秘密情報のログ出力・直書き禁止**
   - APIキー・パスワード・トークンをコード・ワークフロー・エラーログへ出力しません。

## 必須ガードレール

- **CI自動監査**（`.github/workflows/security-backup-guardrails.yml`）
  - PR・`main` push 時に `scripts/test_backup_guardrails.py` および `scripts/check_public_backup_guardrails.py` を自動実行します（読み取り専用のため、既存の定期自動更新ワークフローや本番サイトには影響しません）。
- **アップロード前検査**（`scripts/backup_artifact_guard.py check-dir`）
  - 公開静的ファイルの部分バックアップを Artifact 化する場合は、事前に以下を実行して危険ファイル・秘密情報・サイズ上限超過（既定 50 MiB）が無いことを確認します。
  ```bash
  python3 scripts/backup_artifact_guard.py check-dir "$STAGING_DIR"
  ```
- **バックアップの暗号化（Fail-Closed）**（`scripts/backup_artifact_guard.py encrypt-backup`）
  - やむを得ずサーバー側ファイルのロールバック用バックアップを Artifact へ保存する場合は、**本番変更の前に**32文字以上の専用パスフレーズ（例: `secrets.KS_DAILY_BACKUP_KEY`）の必須チェックを行い、**未設定時は本番変更ごと `exit 1` で停止**します。
  - 取得したバックアップは AES-256 GPG 暗号化＋復号検証を行い、`.tar.gpg` のみをアップロード完了してから本番書き込みへ進みます。
  ```bash
  python3 scripts/backup_artifact_guard.py encrypt-backup \
    --src "$BACKUP_SOURCE" \
    --out "$RUNNER_TEMP/backup.tar.gpg" \
    --env-var BACKUP_ENCRYPTION_KEY
  ```
  - 復旧時は `decrypt-backup` を使用します（パストラバーサル防止付き）。
  ```bash
  python3 scripts/backup_artifact_guard.py decrypt-backup \
    --src backup.tar.gpg \
    --dest ./restored \
    --env-var BACKUP_ENCRYPTION_KEY
  ```

## 今後の差分デプロイ導入時の前提

- 差分デプロイワークフローを新規追加する際は、必ず上記 `check-dir`（公開静的ファイルのみ）または `encrypt-backup`（要保護ファイル）を組み込み、`security-backup-guardrails.yml` が GREEN であることをマージ条件とします。

## 段階移行ガード（FTP と公開 Artifact）

- FTP認証または転送処理の参照と Artifact のアップロードが同じワークフローに含まれる場合、アップロード先が単なるフォルダ名でも、本番原本を含まないことは保証できません。
- 新規または変更された該当ワークフローはCIで停止します。公開アップロードを削除し、必要なロールバック原本を同じジョブ内に残すか、別途承認・検証された非公開の保管経路へ移してください。
- 移行中に既存の定時更新を止めないため、既存定義の正確なSHA-256のみを `scripts/legacy_ftp_artifact_workflows.json` に記録しています。これは安全認定ではなく暫定の改変検知です。対象ファイル変更時は従来の例外を自動継承しません。従来の危険ファイル・全量mirror・秘密情報検査は例外対象外です。
- 例外を増やしたり自動更新したりしないでください。既存公開原本・旧ブランチの残存リスク、Secrets移行は別途解消が必要です。本検査は静的な追加防御であり、すべての間接呼び出しや悪意あるCI改変の検出を保証するものではありません。

### Local encryption output safety

New backups use GnuPG AES-256 symmetric encryption with explicitly iterated and salted S2K, SHA-256 and an explicit iteration count. The passphrase must be a securely retained random value of at least 32 characters; line breaks, NUL and whitespace-only keys are rejected before encryption. Ciphertext is staged in a private temporary directory, decrypted and checked byte-for-byte, then linked into the final output path without replacing an existing archive. Any failed or unverified encryption leaves no final backup artifact. This hardening is not permission to store production originals in public Actions Artifacts; prefer private backup storage.

### PC-local private production backup (prepared; hosting login/PC setup required)

`python scripts/ks_private_backup.py --output-dir <existing-private-encrypted-local-directory> --max-gib 5 --confirmed-private-encrypted-local-volume` is an explicitly local-only backup utility. It rejects execution in GitHub Actions, uses certificate-verified FTPS rooted at `/kansai`, checks remote names, size, counts, and every downloaded file's SHA-256, fails instead of silently omitting files, and produces only the verified encrypted archive on the selected private local volume. This is not a transactional server snapshot; file content may change during collection. Do not place the directory under cloud sync or a shared/network folder. The operator must verify that local volume encryption and user-only permissions are enabled before running the command, and retain the independent `KS_PRIVATE_BACKUP_KEY` in a recoverable private password manager. FTP credentials are supplied securely only on the local PC. The script must never be run in a public CI job. Do not schedule until one backup and a recovery into an isolated private directory are verified, and the disk capacity/retention policy is confirmed. No production restoration or writing is performed by the script.
