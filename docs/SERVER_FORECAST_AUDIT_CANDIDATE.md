# Server-side forecast audit capture (candidate only)

Related: #173. GitHub schedule lateness is not corrected by this code. The candidate is a separate CLI-only reader of the nine existing published JSON files. No new provider calls, edits to forecast calculation, production cron, credentials or ranking. Do not treat candidate records as successful GitHub scheduled artifacts. Existing archive/observation comparison gates remain unchanged.

## Local tests

    php -l scripts/server-forecast-audit-candidate.php
    php tests/server-forecast-audit-candidate.test.php

All tests use temporary synthetic files only. The CLI never takes a timestamp parameter; the test functions accept one for deterministic testing.

## Deployment prerequisites (not yet installed)

Confirm actual hosting CLI PHP version (8.1+), the exact public data directory and all web-accessible roots, private archive directory outside them (0700, no aliases or public routes), local filesystem hard link and fsync support, clock and timezone, storage quota, existing hourly generation timing and cron capability. Confirm directory ownership and other writers. Independent review and explicit manual scoped deployment are required. Keep both executable and adjacent library outside every public document root. Do not modify the existing generator or its schedule. The candidate reads only allowlisted public numeric forecast JSON; no secrets or user data. Before enabling an independent host cron, verify the hosting schedule and capture at actual 19:30–22:00 JST; no retrospective reconstruction.

    php /confirmed/private/server-forecast-audit-candidate.php /confirmed/public/data /confirmed/private/archive /confirmed/public

Paths above are placeholders, not verified deployment paths. Output is a candidate envelope, one file per next-day date, first complete successful capture wins; retries cannot overwrite it. Incomplete inputs cause no successful output. SHA-256 covers the exact PHP ksEncode(snapshot) representation (including JSON_PRESERVE_ZERO_FRACTION); this is an integrity check, not authentication. No importer or production archive migration is implemented. Require independently verified host provenance, immutable evidence, retrieval and end-to-end comparison before adopting this separate cohort. No automatic deletion or public publication. Missing data and missed runs are not zero; retain existing audit failure visibility. Existing schedule-only archive policy is not relaxed.

Rollback: disable the new isolated cron (if installed) and remove only the candidate executable after preserving archive records. Existing production generator, data, HTML and rankings remain unchanged.


## Source contract and limits (2026-12-02)

Read-only inspection of all nine public endpoints at 13:05 JST found Asia/Tokyo and UTC offset 32400 for both sources, direction unit U+00B0, nine fresh 168-hour pairs and all next-morning values. This was not an evening capture. The candidate enforces that timezone, records per-source byte digests inside the candidate snapshot, rejects update-time spread over 120 seconds, and re-reads to reject changed files. This is a conservative consistency screen, not proof of one atomic generator batch. The existing snapshot field issued is the KS source updated_at (fetch time), not provider initialization time. Actual host generator atomicity, approved per-spot grids, directory ownership/ACLs/all document roots, host clock, monitor for absent candidate file, retention and authenticated import remain deployment gates. The first complete candidate wins; the owner can still modify or delete it. No-overwrite is not tamper-proof storage. Never claim operational completion from fixtures.
