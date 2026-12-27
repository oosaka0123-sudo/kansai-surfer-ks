# Instagram homepage preview

Only @kansaisurfer.ks (17841436359576405). Graph v27.0, SUAT with instagram_basic.
Repository secret KS_INSTAGRAM_ACCESS_TOKEN must contain only the raw token.
Repository variable KS_INSTAGRAM_API_VERSION is v27.0. Never log signed URLs or API responses.

The collector verifies assignment and profile, then selects the newest timestamp
among five returned items. This assumes a recent-first API window. Ties fail closed.
Images, reel thumbnails and the first carousel child are re-encoded to WebP
(up to 150 KB) in a single JSON document, without captions, signed URLs or tokens.
The patch fetches same-origin data near the viewport. Invalid responses preserve
the last rendered card. On cold start the entire section stays hidden until an image decodes successfully.
The last successful server cache survives API errors, without an age cutoff.
Review removals manually when a post is deleted or private. Older replacements are blocked.

## Verification and release
Run python3 -m unittest discover -s tests -p test_instagram_latest.py
and node scripts/patch-home-instagram.cjs --self-test.
Read-only SUAT verification succeeded in Actions run 51918446619 on this branch.
The temporary push trigger has been removed. Live carousel coverage is pending.

After owner approval and merge, run the cache workflow on main manually with
publish=false to verify credentials without FTP. Review retention and deletion
handling. With publication approval, run publish=true once and verify the
JSON before the separately approved homepage patch. Confirm the card in a browser.
Only then set repository variable KS_INSTAGRAM_AUTO_PUBLISH to true.
An unset or false value skips scheduled jobs. Manual owner runs remain independent.
The schedule targets minutes 07, 22, 37 and 52 each hour, up to 96 runs daily.
Check runner budget before enabling. Actions may delay or skip runs.
To pause, set the variable to false and check for in-flight jobs.
Inspect failed runs in Actions, never print tokens or media URLs. For 401/190
rotate the raw repository secret and use the manual read-only check.
