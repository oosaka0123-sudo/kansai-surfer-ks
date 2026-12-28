# Kansai Surfer KS deployment configuration

Kansai Surfer KS keeps real server credentials in GitHub secret storage, not in repository files.

This document is the canonical repository reference for deployment configuration names and safety rules. It does not contain passwords, FTP user names, or other secret values.

## Targets

- `production` — production site `https://kansai.rss7.net/`
- `nami` — test/staging site `https://nami.rss7.net/`

Target remote directories and deployment controls must remain separate. Separate production and `nami` credentials are the desired end state, not the current verified state: legacy workflows in this repository also use the `KS_NAMI_FTP_*` Repository secrets for `/kansai`.

## `production` configuration

Site layout and code releases remain manual and explicitly scoped. Existing scheduled data, blog, Instagram cache and LINE processes remain enabled; this is not authorization to create new automatic site-wide uploads. Do not add or enable a whole-site production upload until the repository contains audited production-equivalent source and its upload exclusions are reviewed.

Reserved production secret names:

- `KS_PROD_FTP_USER`
- `KS_PROD_FTP_PASSWORD`

Verified non-secret production settings may be documented or hardcoded only after the hosting configuration is confirmed. Do not guess the production remote directory.

## `nami` configuration

`nami` is the first deployment target used for connection testing. It remains isolated from production.

To minimize manual setup, the verified non-secret `nami` connection values are fixed in `.github/workflows/test-nami-ftp.yml`:

- host: `ftp.lolipop.jp`
- explicit FTPS scheme: `ftp`
- port: `21`
- remote directory: `/nami`
- base URL: `https://nami.rss7.net/`

Only two repository Actions secrets are required:

- `KS_NAMI_FTP_USER`
- `KS_NAMI_FTP_PASSWORD`

The Lolipop public upload folder for `nami.rss7.net` has been verified as `nami`, so the FTP-session remote path is `/nami`.

### Manual connection test

`.github/workflows/test-nami-ftp.yml` is manual-only (`workflow_dispatch`). It does not deploy the site.

The workflow:

1. reads only the two `KS_NAMI_*` repository secrets above;
2. hard-checks the verified `ftp.lolipop.jp:21`, `/nami`, and `https://nami.rss7.net/` target values;
3. connects using explicit FTPS with TLS forced by `lftp`;
4. writes one uniquely named temporary probe file into `/nami`;
5. immediately deletes that probe file;
6. never mirrors or deletes existing site content.

This provides a real write-permission check without treating the incomplete repository as deployable site source.

### Isolated redesign preview

`.github/workflows/deploy-nami-preview.yml` is a manual owner-only preview deployment path for the isolated redesign prototype under `prototype/ks-redesign/`.

Trigger phrase:

- `@deploy-nami-preview`

The workflow runs only when the repository owner posts the trigger on a GitHub Issue. It is not triggered by pushes or merges.

Preview destination:

- FTP path: `/nami/ks-redesign`
- Public URL: `https://nami.rss7.net/ks-redesign/`
- Isonoura preview: `https://nami.rss7.net/ks-redesign/isonoura.html`

Safety properties:

1. deployment source is restricted to `prototype/ks-redesign/`;
2. required prototype files must exist before upload;
3. the host, port, `/nami` root, `ks-redesign` subdirectory, and public preview URL are hard-checked;
4. upload uses the existing `KS_NAMI_*` secrets and explicit FTPS/TLS settings;
5. remote delete/mirror-delete behavior is not used;
6. production files and the production FTP target are never referenced;
7. after upload, GitHub Actions verifies both public preview URLs return HTML successfully.

This preview path is intentionally separate from a future audited full-site deployment to `nami`.

## Security migration (2026-12-27)

Main must require PRs and successful `guardrails`, and block force-push and deletion. The `production` Environment is restricted to main. Treat Repository-scoped FTP credentials as legacy until the owner privately verifies the Environment registration and cutover. Do not publish secret registration status or values in this public repository.

### Keep these existing routes working

- `deploy-lolipop-production.yml`: manual scoped nine-spot preflight and publish, main only; drift blocks publishing. Never run an older branch release.
- `daily-blog-publish.yml`, `kansai-home-daily-blog-link.yml`, `publish-evening-forecast.yml`, `kansai-local-blog.yml`: existing publish jobs bound to main-only Environment; schedules and content logic are unchanged.
- `build-nami-morning-context.yml`, `refresh-nami-search-wave.yml`, `line-bot-daily-reminder.yml`, `kansai-instagram-cache-only.yml`: main-only Environment binding; keep the existing schedule and functionality.
- `blog-research-publish.yml`: main's branch-signal shadow validates immutable research Markdown without FTP. The existing content-branch publisher remains in place until a coordinated verified cutover. Never mistake SHADOW_VALIDATED_NO_PUBLISH for publication.

### Cutover and credential rotation

1. Inventory remaining active writers and their destinations, including scheduled, manual, content-branch and cross-repository routes. Keep 13 scheduled workflows running. Do not disable a workflow only because its last run is old.
2. The owner enters verified FTP credentials directly into the restricted Environment, not chat, logs, code or Artifact. GitHub does not reveal an existing secret's value. Do not reset a shared hosting password just to obtain it. Keep the old Repository secrets intact until the migrated routes have actually succeeded; Environment-first with same names preserves compatibility while registered.
3. The LINE self-intro reminder has a dependency on FTP credential configuration. Before rotating, identify and coordinate the server-side token configuration and consumers in the `/nami` deployment. Check LINE and other sites using the same account. Never print credentials or derived tokens. Prefer a dedicated independently rotatable LINE cron secret, validated without disrupting the live service.
4. Validate actual next scheduled executions (including skipped vs published), main-only manual read-only FTPS/HTTPS preflight, and the branch-signal shadow. Before enabling a new writer, stop the superseded writer without interrupting production, then verify actual published output. No two writers for the same data path.
5. Only after those checks and a safe replacement route for remaining manual jobs, remove the old Repository FTP secret scope and rotate exposed credentials. Do not remove credentials used by other sites or delete old branches in bulk. Artifact deletion does not revoke copied secrets.
6. Keep a private, recoverable backup outside public Actions Artifacts. Manual encrypted-backup jobs must fail closed until the owner has registered and securely retained a recovery key. Do not generate an unrecoverable key; never store an original server backup in a public Artifact.

### Ownership and default-deny release scope

`scripts/ks_deploy_scope.py` is the shared default-deny policy for the single-point publisher. Only the nine named root HTML pages are currently eligible, and each still needs a verified last-published record. Runtime data (`data`, generated blogs, diary, cache, uploads and nested hourly data) and production-specific settings (`admin`, secret/config, PHP, LINE, hidden files and the server-managed homepage) are excluded. Guide pages and other static files remain unreviewed until ownership, live baseline and dependencies are established in a separate task. Tracked development/tests/docs are never blanket-uploaded. Reject noncanonical paths, traversal, unexpected suffixes and encoded paths. Do not treat a Git-tracked path as automatically deployable.

### Reconcile the baseline before unified deploy

On 2026-12-27 the nine published spot HTML URLs and the same Git main versions all returned HTTP 200 but all 9 differed in content, not only newline encoding. Each published page had seven additional local/regional site links. A previously successful GitHub run is not a faithful last deployed manifest. Do not use the historical nine-spot manifest or previous Git commit as permission to overwrite these pages. Read-only comparison, public-safe source reconciliation in a separate PR, and FTPS/HTTPS agreement are prerequisites for a verified last-published per-path SHA-256 manifest.

For the read-only nine-page audit, run `deploy-lolipop-production.yml` on main with `page: all`, `baseline: inspect_live`, `publish: false`. It reads only the nine allowlisted public HTML files from FTPS, checks exact matching HTTPS bytes, and prints only per-page SHA256/size/main-match metadata. No upload, no deletion and no Artifact. Any HTTP/FTPS failure or content drift returns nonzero, while retaining the metadata for each inspected file. `all` can never publish. A matching main page can emit a record candidate; drift cannot.

The single-point publisher now accepts `baseline: previous_git` only for read-only comparison, and `baseline: last_verified` for publishing. `docs/ks-last-published-records.json` is initially empty; do not invent records. When a read-only run proves current main HTML matches both FTPS and HTTPS, its `VERIFIED_RECORD_CANDIDATE` contains the path, source commit, SHA-256 and GitHub run ID (metadata only). Review the successful exact run and commit the record via a PR. Any later publish must use that verified Git ancestor and checksum, must still compare the live bytes, and can emit a replacement candidate only after successful read-back. The record PR itself never publishes.

Plan a dedicated isolated noindex access-controlled deployment test with harmless fixture HTML and companion versioned JS. Verify successful upload, read-only conflict stop, verification failure, and interrupted two-file release without touching live pages. Keep manual rollback from a known-good private backup as the conservative default; do not overwrite unrecognized concurrent changes.

## Safety rules

- Never commit real FTP/FTPS credentials, passwords, tokens, or server-only secret values.
- Do not copy secret values into Markdown, Issues, PR descriptions, logs, or chat-persistence files.
- Deployment must fail closed when a required secret or verified target setting is missing.
- Deployment scripts must not echo or persist secret values.
- Do not use destructive mirror/delete synchronization unless it is separately reviewed and explicitly approved.
- Keep site layout/code deployment manual unless the project owner explicitly approves a change; preserve the existing scheduled data/contents jobs.
- A merge to `main` does not by itself mean production deployment.
- Preserve existing reviewed NAMI scheduled data processes and manual preview boundaries. Do not introduce new automatic preview or full-site uploads.
- Do not create a production upload workflow until the repository contains the audited production-equivalent source and its upload exclusions are reviewed.

## Repository policy

Do not add FTP `.env` example files merely to mirror GitHub secret configuration. Keep secret values in GitHub secret storage and keep verified non-secret target configuration in reviewed workflow/docs files.

## Nine-spot maintenance (current production-equivalent scope)

Use current main for development of the nine spot pages; do not assume its bytes equal production. The December 27 nine-page drift check blocks a blind release; the rest of the site is still a partial migration. Keep manual, explicitly scoped production deployment. Never use generic whole-site deployment to publish these pages: a broad exclusion of data directories would omit the dedicated hourly tide JSON files.

The manifest at docs/nine-spot-unification-release-manifest.json lists all 65 spot files and their current SHA256 in the second element of each pair. The first element describes the previous release baseline. Validate against Git blob bytes (not Windows working-tree CRLF bytes). The shared nami_common.js digest is recorded separately for read-only verification; do not import or overwrite that shared file as part of this scope.

Run the 15 named regression files in tests (105 tests at the November 2026 baseline):

    node --test tests/isonoura-consistency.test.cjs tests/isonoura-unify-20261126.test.cjs tests/kounohama-20261125.test.cjs tests/kounohama-unify-20261126.test.cjs tests/ikumi-20261126.test.cjs tests/ikumi-unify-20261126.test.cjs tests/komatsu-20261126.test.cjs tests/komatsu-unify-20261126.test.cjs tests/irago-20261126.test.cjs tests/irago-unify-20261126.test.cjs tests/shizunami-20261126.test.cjs tests/hamadutu-20261126.test.cjs tests/takahama-20261126.test.cjs tests/hakuto-20261126.test.cjs tests/nine-spot-final-regression.test.cjs

For live verification run node scripts/audit-nine-spot-release.cjs from a clean main checkout. This is read-only: no FTP, no credential access, no production writes.

Before a later release, explicitly confirm destination and current source, back up all files that will change, verify existing HTTPS and FTPS bytes, upload only the scoped assets and page, confirm all new hashes and real browser behavior, and retain a rollback copy. Update the manifest for any changed file. Historical successful guarded release recipes are on the ops branches linked from PR #163. Do not rerun old recipes as their hashes and source commits are pinned to the previous release. Existing general production credentials/settings and workflow triggers must not be changed without a separate task.

Protect the spot-specific forecast coordinates, wind/swell rules, JMA station metadata, Isonoura beach-wave estimator, and Takahama D-audit input (35.65,135.45 marine; 35.49133,135.55782 weather). Tide JSON is astronomical prediction, not beach observation. At the end of each year, check the next year's official JMA tide tables. Missing data must remain unavailable; never fabricate a forecast.

### Issue #168 current-condition safety isolation

The manifest v3 adds one dedicated asset (nami_spot_current.js), used by the eight non-Isonoura pages. Isonoura continues its dedicated script and beach estimator. The legacy shared nami_common.js is not modified. The audit counts 66 spot assets plus the unchanged legacy shared file. Validate the 16 existing/new regression files (116 cases at this release). New assets must be verified before replacing the HTML that references them. Keep a previous HTML and script backup.

### Issue #168 forecast resilience and spot UX

The follow-up release updates the existing nine spot pages without changing forecast coordinates, scoring, tide tables, ranking, home, or legacy shared JS. Use all 20 regression files introduced by the nine-spot integration and #168 fixes (150 tests at this baseline). Hourly data re-fetches at JST rollover and every 15 minutes, rejects empty responses, and re-reads the applicable tide year. The map enlargement is keyboard accessible; only the preview is lazy-loaded until expansion. The Isonoura, Kounohama, Shizunami camera title convention is retained. Irago external HTTP camera embedding is replaced by a labeled link because a valid HTTPS certificate was not verified. Do not bypass TLS verification. Performance gains have not been quantified; independent provider outages can still delay initial chart rendering.

### Issue #168 progressive hourly initial rendering

The adapter launches wave/wind, rain and local tide independently and starts the existing app when the first source settles. Partial payloads carry pending_sources, and unavailable values remain blank. The app receives later snapshots without reload. Subsequent 15-minute and date rollover refreshes remain atomic and concurrent requests are coalesced. Source validity, wave/score logic and tide station rules are unchanged. Version 20261127-1 pins the updated iframe, adapter and app. Use all 21 regression files (159 tests at this baseline). The 9-page controlled browser test holds the rain response until wave data renders; the old page waits for rain. This is a controlled dependency test, not a field Core Web Vitals benchmark.
