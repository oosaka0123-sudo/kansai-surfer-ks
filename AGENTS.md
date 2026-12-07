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

- 実装 → PR → 差分確認・テスト・CI・必要な独立レビュー → 修復 → マージ → 既存の当サイト専用配信経路でデプロイ → 本番検証まで、AIが都度オーナー承認なしで実行する。GitHub標準のAuto-mergeが無効でも、検証合格後は通常のマージを使用できる。
- 失敗時は原因修復と再検証、必要に応じて既存の復旧手順に従う。未検証・失敗・権限不足を成功としない。テスト・必要な独立レビュー・配信範囲確認・バックアップ／ロールバックの安全策は維持する。
- 許可は当サイトの通常変更・既存配信経路の実行に限定する。main直接push・force-push、他サイト変更、認証・権限・Secret・DNS・課金設定変更、未承認の追加課金、破壊的操作、新たな配信基盤の変更は対象外。共通マスターの安全ルールを維持する。
- 既存文書の通常マージ・既存経路による配信に関する都度承認待ち記述より本方針を優先する。
