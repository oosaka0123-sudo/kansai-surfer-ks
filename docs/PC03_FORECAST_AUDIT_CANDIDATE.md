# PC03 evening evidence candidate

Separate from #173 official scheduled archive. No production code, API provider, coefficient, credentials or GitHub archive admission change. Uses only nine already-public KS JSON endpoints, two bounded HTTPS read passes, strict JST timezone and data validation, no overwrite on local NTFS. Raw-source SHA-256 values and snapshot digest are recorded; not authentication. Read-only inspect does not save. Capture uses actual clock, 19:30–22:00 JST only, next-day hours 07–10. Any missing field or changed source fails closed. A machine owner can alter local records; provenance and independent review are required before comparison. No backfill.

    node --test tests/pc03-forecast-audit-candidate.test.cjs
    node scripts/pc03-forecast-audit-candidate.cjs inspect
    node scripts/pc03-forecast-audit-candidate.cjs capture PRIVATE_DIRECTORY

The approved operational design is a distinct local task, not production deployment. Use a stable user-local non-web directory containing the two reviewed scripts, and a separate local archive. Run at 19:45 JST; keep the existing GitHub schedules and 20:15 diagnostic separate. Task should not require new credentials or elevate privileges. Actual first scheduled execution and local clock/scheduler availability must be verified; if the machine is asleep/offline or user session unavailable, record missing. No formal archive import or claim of accuracy. Keep logs and candidate files out of git. Disable/remove only the new task to roll back; preserve evidence.