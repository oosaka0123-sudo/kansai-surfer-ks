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
10. Follow the PR・Merge・Deploy Rule below for review, approval scope, and production changes.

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

## PR・Merge・Deploy Rule — Owner Approval per PR
通常変更は本ルールを適用する。オーナーが現行タスクについて明示的に範囲を定めて承認した場合は、その範囲内でのみ進める。恒久的な権限変更とみなさない。セキュリティ・認証情報・配信経路・他サイトには影響範囲を広げない。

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
10. 1 Task = 1 Active Ownerを厳守し、重複作業を防止する。1タスク1作業ブランチ1PRを基本にし、未マージPRの対象パスと競合する場合は先に調整する。
11. 本番配信前に公開対象・前回配信記録・現行本番の差異を確認する。差異や検証不能を成功扱いしない。定期処理とサイトデザインの所有範囲を分離し、保護対象の本番固有設定を取得・公開Artifact化・上書きしない。
12. 新規・変更する配信ワークフローは、既存の定期処理と競合しないこと、秘密情報を直接記述しないこと、アップロード対象の検査を経ることをレビューする。

### 2026-12-27 セキュリティ移行中の公開ルール
- 旧作業ブランチの公開ワークフローは手動起動しない。最新版mainから、許可された対象のみ公開する。変更・テスト・PR・mainマージを分ける。
- `production` Environmentに接続しただけでは旧Repository secretsによる書込みはまだ遮断されない。秘密の移行・交換・削除の完了を推測で報告しない。
- 定時の波情報、日誌、地域ブログ、夕刊、Instagramキャッシュ、LINEを維持する。研究ブランチ信号の新シャドー経路は読み取りのみであり、旧公開処理を停止してはならない。
- 主要9地点は実質的な本番差異が確認済み。Gitの旧版で本番を一括上書きしない。先に読み取り照合と差分の保存・レビューを行う。
- 移行順序・秘密を露出させない手順は `docs/PRODUCTION_DEPLOY.md` の移行節に従う。

### 作業停止を防ぐルール
- 調査、実装、テスト、PR作成までは承認不要。
- マージ承認待ちのPRだけを保留し、次の独立したタスクへ進む。
- 承認済みPRは再確認不要で、テスト確認→マージ→デプロイ→本番検証まで完遂する。
- 障害が発生した場合も、安全に進められる他の作業を継続する。
- 承認待ちのPRは一覧にまとめて報告する。
- 同一タスクの重複作業は禁止する。
