# Instagram latest block (homepage only)

- Remove the hard-coded post immediately. The official profile link is the safe fallback. Display exactly one post only if same-origin /data/ks-instagram-latest.json contains verified account, valid Instagram permalink, publication date and check date less than 24 hours old.
- Source of truth must be the authorized Instagram API (read-only), not scraping, pinned order or guessed shortcodes. The current repository has no matching Meta/Instagram secret; no verified feed data is available. The data writer and authorization are not enabled by this change. No credential changes or recurring deployment.
- JSON public schema: {"account":"kansaisurfer.ks","permalink":"https://www.instagram.com/p/<verified-shortcode>/","published_at":"<ISO timestamp>","checked_at":"<ISO timestamp>"}. Never include tokens or personal/private data. See PR #284 for the existing selector preflight; #283's profile embed cannot guarantee one latest post. Do not deploy #283 over this change.
- On API success, future collector should verify account identity and newest timestamp (not pinned ordering), write only this cache atomically and expire verification on failure. Use official Instagram Login read scope, no publishing scope. No new paid API is approved.
- LINE button changes are deferred by the owner. Do not change LINE behavior, the global stylesheet or wave data.
- Existing homepage-only guarded release workflow: manual, exact reviewed public SHA, backup and compare FTPS/HTTPS, preserve all outside Instagram block.
