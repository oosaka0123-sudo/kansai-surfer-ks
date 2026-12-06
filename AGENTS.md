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
9. Review changes before proposing merge.
10. Production deployment uses the existing guarded manual-dispatch workflows; only the project owner may change the deployment mechanism. Claude Code Projects may use the existing path only within the approved scope below.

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

## Claude Code Projects 自動マージ・デプロイ

この規定は、このリポジトリの Claude Code Projects に限る。この規定を追加する PR はオーナー本人がマージする。プロジェクトの指示や GitHub の権限が未対応・不一致の間は、PR で停止し、オーナーに確認する。ai-master の共通ルールと GitHub の保護設定は維持する。

### マージ条件（すべて必須）
- ai-master の Task Review Level で Lv1〜Lv2。Lv2 は独立した確認を1件行う。
- 対象 PR の最新コミットで、必要なテストと CI がすべて実行され、成功している。未実行・結果不明・失敗の場合はマージしない。
- PR 本文に「変更内容」「テスト結果（コマンド・結果）」「未確認点」を書く。本番の表示・動作に関わる未確認点がないこと。

### PR で止めてオーナーに確認する変更
- 波データの取得・定期更新の仕組み、関連 GitHub Actions、デプロイ用ワークフロー、サーバー設定、.htaccess、DNS。
- 秘密情報・Secrets・認証・権限・課金に関わる変更。
- 複数ページにまたがる大きなテンプレート変更、原因不明の不具合など Lv3 以上、ファイルの大量削除、元に戻しにくい変更。
- 必要なテスト・CI が失敗・未実行、またはマージ条件を満たさない変更。

### マージ後
- 既存の公開経路だけを使い、該当コミットのデプロイ成功と本番トップ・変更箇所の表示／動作を確認する。公開を確認できない場合は完了としない。
- 結果を PR コメントに記録する（デプロイ結果、確認した URL、問題の有無）。
- 公開後に問題があれば速やかに自分の変更だけを戻す revert PR を作る。安全に単独で戻せて必要なテスト・CI が成功した場合はマージし、本番復旧を確認して報告する。それ以外は即報告し、オーナーの判断を待つ。

### 共通
- 1タスク＝1担当。GitHub Actions 版の Claude Code や他の AI と重複実装しない。
- PR 本文・コメントに `@claude` を書かない。
- main への直接プッシュ・強制プッシュは禁止。必ず PR を経由する。
