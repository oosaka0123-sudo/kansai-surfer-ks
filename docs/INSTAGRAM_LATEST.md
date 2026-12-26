# Instagram homepage preview

Only @kansaisurfer.ks (17841436359576405). Graph v27.0, SUAT with instagram_basic.
Repository secret KS_INSTAGRAM_ACCESS_TOKEN must contain only the raw token.
Repository variable KS_INSTAGRAM_API_VERSION is v27.0. Never log signed URLs or API responses.

The collector verifies assignment and profile, then selects the newest timestamp
among five returned items. This assumes a recent-first API window. Ties fail closed.
Images, reel thumbnails and the first carousel child are re-encoded to WebP
(up to 150 KB) in a single JSON document, without captions, signed URLs or tokens.
The patch fetches same-origin data near the viewport. Invalid responses preserve
the last rendered card. On cold start without a usable cache only the profile appears.
The last successful server cache survives API errors, without an age cutoff.
Review removals manually when a post is deleted or private. Older replacements are blocked.

## Verification only
Run python3 -m unittest discover -s tests -p test_instagram_latest.py
and node scripts/patch-home-instagram.cjs --self-test.
The owner-only feature branch push check runs when this workflow file changes.
After correcting a secret, re-run the failed check job for this branch in Actions.
Only the check step receives Graph credentials. It cannot publish.
The main manual release path remains gated. No scheduled publication.
Before merging remove the branch push trigger, confirm live API success,
review media retention and verify the carousel case with live data.
Release requires separate approval. Publish the new cache before the homepage patch.
