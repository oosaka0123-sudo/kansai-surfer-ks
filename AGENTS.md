# Kansai Surfer KS - AI Agent Rules

## Purpose
Safely maintain the existing Kansai Surfer KS website without breaking production behavior.

## Core rules
1. Preserve the current production directory structure and existing PHP paths.
2. Do not reorganize directories during the initial migration.
3. Never commit passwords, API keys, authentication secrets, private runtime data, logs, or secret_data.
4. Do not modify production deployment settings or add automatic deployment unless explicitly approved.
5. Existing CLI-only cron scripts must remain CLI-only. Do not convert them to browser/URL execution.
6. Before changing PHP path logic, verify all require/include/file paths and external data dependencies.
7. Do not invent or replace runtime data merely to make code appear functional.
8. Prefer small, reviewable changes.
9. Review and test changes before merging.
10. AI may execute existing site-specific production deployment after verified merge, without separate owner approval.
    (Superseded by "PR・Merge・Deploy Rule — Owner Approval per PR" below: merge only after the owner approves that specific PR.)

## Workflow
- Work on a feature/fix branch.
- Self-review the diff.
- Check for accidental secrets and path breakage.
- Open a pull request.
- main represents the confirmed source version.
- Merging to main does NOT automatically mean production deployment.

## AI collaboration
Claude Code, Codex/ChatGPT, Gemini, and GitHub Copilot may review the project. Avoid having multiple agents independently rewrite the same files at the same time. One agent implements; other agents review when practical.

## Chat persistence and knowledge routing
When the user says `このチャット内容をリポジトリに保存して` or gives an equivalent instruction, do not copy the conversation log into the repository. Normalize only durable or restart-critical information and route it to the existing Project source of truth.

- Current confirmed project specification -> update `PROJECT_SPEC.md` in place.
- Important long-lived design rationale -> create or update `DECISIONS.md` only when such a decision actually exists.
- Reproducible operational procedure -> create or update `RUNBOOK.md` only when a reusable procedure actually exists.
- Unfinished work needed by the next AI/session -> use the Project handoff location defined by `ai-master`; if this Project has no dedicated handoff rule, use `HANDOFF.md`. Create it only when needed.
- Work history already recoverable from code, Issue, Pull Request, Actions, or Commit history -> do not duplicate it into Markdown.

Before writing, separate confirmed decisions, unresolved items, and next actions. Prefer state replacement for current specification and handoff state; avoid append-only chat summaries that can become stale. After saving, report which files were changed and what information was intentionally not duplicated.

## 自律マージ・本番配信（2026-12-07 オーナー承認）

※本節は下記「PR・Merge・Deploy Rule — Owner Approval per PR」（2026-12-09）が優先する。マージはオーナーがそのPRを承認した場合のみ行う。

- 実装 → PR → 差分確認・テスト・CI・必要な独立レビュー → 修復 → マージ → 既存の当サイト専用配信経路でデプロイ → 本番検証まで、AIが都度オーナー承認なしで実行する。GitHub標準のAuto-mergeが無効でも、検証合格後は通常のマージを使用できる。
- 失敗時は原因修復と再検証、必要に応じて既存の復旧手順に従う。未検証・失敗・権限不足を成功としない。テスト・必要な独立レビュー・配信範囲確認・バックアップ／ロールバックの安全策は維持する。
- 許可は当サイトの通常変更・既存配信経路の実行に限定する。main直接push・force-push、他サイト変更、認証・権限・Secret・DNS・課金設定変更、未承認の追加課金、破壊的操作、新たな配信基盤の変更は対象外。共通マスターの安全ルールを維持する。
- 既存文書の通常マージ・既存経路による配信に関する都度承認待ち記述より本方針を優先する。

## PR・Merge・Deploy Rule — Owner Approval per PR
本ルールは従来の自動マージ許可（Project側ルールやユーザー方針による、PRごとのオーナー承認なしのMerge / Deploy許可）より優先する。

### PR・マージ・デプロイ共通ルール
1. 作業ブランチで実装・テストを行い、PRを作成する。
2. PR番号・URL・変更内容・テスト結果をオーナーに報告し、承認を待つ。
3. オーナーが特定のPRのマージを承認した場合のみ、マージを実行する。
4. 承認はPR単位とする。承認後に内容を変更した場合は再承認を得る。
5. マージ前に全テスト・CI・必須チェックの成功を確認する。失敗や未確認があればマージしない。
6. マージ後は既存のデプロイ経路で公開し、本番URLの表示・動作を確認する。
7. PR番号・デプロイ結果・本番確認結果を報告する。
8. ファイル削除・ブランチ削除・課金操作は別途承認を得る。
9. mainへの直接プッシュ・強制プッシュは禁止。
10. 1 Task = 1 Active Ownerを厳守し、重複作業を防止する。

### 作業停止を防ぐルール
- 調査、実装、テスト、PR作成までは承認不要。
- マージ承認待ちのPRだけを保留し、次の独立したタスクへ進む。
- 承認済みPRは再確認不要で、テスト確認→マージ→デプロイ→本番検証まで完遂する。
- 障害が発生した場合も、安全に進められる他の作業を継続する。
- 承認待ちのPRは一覧にまとめて報告する。
- 同一タスクの重複作業は禁止する。
