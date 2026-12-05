# Backend implementation status

Database foundation and core production browser account flow verified; ingestion testing pending:
- Supabase initial migration and customer RLS.
- Public Greenhouse/Ashby/Lever feed adapters, explicit coverage scope and bounded retries.
- Conservative heuristic sponsorship classification; review gate before positive publication.
- Local review workflow, server-only Supabase publishing and readback; single writer assumption.
- Employer registry importer (authorized CSV, explicit ranking year; no bundled dataset).
- Explainable title/location/freshness shortlist, not full resume matching.

Registry commands (dry-run first): python3 -m backend.registry path/to/authorized.csv --year 2024
Add --apply only after reviewing output and applying the database migration; use an appropriately licensed data source. No 2026 Fortune membership is implied. Register verified ATS board tokens separately.

Still pending: live ingestion tests, actual employer board registry population, reviewed Gemini Workday/frontend integration, scheduled ingestion, source-specific closure evidence, richer date provenance, full resume matching, admin API, complete password recovery, two-account browser isolation, billing, commercial deployment. Do not present this as a launched service.

## Restored Supabase target (2026-12-04)

Active project: https://uyxwccvsmontecbuklau.supabase.co. Publisher allowlist,
environment template and data contract use this project; the retired project is
rejected. Authenticated administration inspected the empty project, applied the
existing foundation SQL unchanged, and verified five RLS tables, expected
policies, all 15 role/table grant checks, and rollback-only two-user isolation.
Remote foundation version: `20261204233740`; do not reapply the source migration.

Backend tests: 21 passed with Python 3.12. The documented minimum is Python 3.10;
the host's default Python 3.9 cannot import the existing type syntax.

Gemini branch `feature/gemini-frontend-workday` was inspected at `c095010`.
Its URL already matches the restored target; its frontend and Workday work were
preserved without branch writes or merges. Vercel Production and Preview now have the matching public key, and the
existing project URL was confirmed. Backend service credentials
were not configured, and live ingestion remains unverified. The core production
browser signup/login/profile/reload/logout flow passed. Full recovery is limited
by an invalid/expired callback and the email sending quota.
Both rls_auto_enable execution-grant security warnings were resolved with a
permission-only migration; application RLS/grants and two-user isolation passed
again. The existing Vercel frontend was redeployed with its public key and the
live missing-key error is fixed. See VERCEL_VERIFICATION.md for browser-test status. See `docs/SUPABASE_SETUP.md` for evidence and remaining steps.

## Production redirect fix and browser test (2026-12-04)
Supabase Site URL and its exact allowed redirect now use
https://jobhunter-green.vercel.app instead of the localhost fallback. A fresh
recovery email verified that destination. The approved test account successfully
logged in, saved and reloaded its private profile, retained its session across a
full reload, and logged out. Final database verification showed no test sessions.
The empty catalog prevented real job/tracker mutation tests. Full recovery did
not pass: callback otp_expired, followed by email rate limit exceeded. No limits
were weakened and no paid service was added. See VERCEL_VERIFICATION.md.
