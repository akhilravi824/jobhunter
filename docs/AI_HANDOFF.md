# AI handoff
ChatGPT branch: feature/chatgpt-backend. Gemini should branch from this commit for development or merge reviewed contract into develop/main first, then branch. PRs must state base branch and dependencies. Do not merge or force-push without review.
Gemini: frontend/ React + TypeScript + Vite + Tailwind; crawlers/workday/ Python; UI for employer coverage, jobs, onboarding and tracker. Follow DATA_CONTRACT.md. Avoid editing supabase/ or backend/. Write fixture tests and build commands; configure commercial-use hosting only after approval of costs. Use fake fixture data only in explicit test/demo mode.
ChatGPT: RLS migration, sponsorship classifier, other ATS adapters, ingestion, matching, billing and integration tests. Foundation is applied and database RLS/grants and rollback-only two-user isolation are verified; browser Auth and live ingestion remain untested. No actual jobs scraped by this change.

## Supabase coordination update (2026-12-04)
The user restored project `uyxwccvsmontecbuklau`:
https://uyxwccvsmontecbuklau.supabase.co. Backend config and DATA_CONTRACT.md
now match it. The existing migration was applied unchanged (remote version
`20261204233740`); do not rerun it.

Inspected Gemini head: `c095010f4e0536520bcb293faaffc015afc69d96` on
`feature/gemini-frontend-workday`. The checked-in client default and frontend
README already use the restored URL. No frontend/Workday branch files were
changed, merged or cherry-picked. Gemini should confirm local/hosting overrides
and the matching publishable key, then coordinate browser Auth tests. Never
place the backend service_role credential in VITE_ variables. See
SUPABASE_SETUP.md for database results, version mapping and outstanding work.

## Vercel production and security follow-up
Production https://jobhunter-green.vercel.app was redeployed from unchanged
Gemini commit c095010 with the public key configured in Vercel Production and
Preview. No frontend source or branch was changed. The missing-key banner is
resolved; authenticated browser testing is tracked in VERCEL_VERIFICATION.md.
The automatic-RLS helper's browser execution grants were revoked separately
(remote migration 20261204235740); both security warnings cleared and application
RLS/grants and rollback-only isolation still pass. Do not reapply either migration.

## Production account end-to-end result (2026-12-04)
The localhost redirect bug was fixed in the Supabase dashboard: Site URL and the
exact allowed callback now use https://jobhunter-green.vercel.app. The approved
production test account completed confirmed login, private profile save/readback,
full-reload session/profile persistence, and logout. Final session count was zero.
No frontend source or Gemini branch changes were needed. Recovery email routing
is correct, but full reset is unverified after otp_expired and an email quota
error. Real job/tracker mutations were not tested against the empty catalog.
Detailed scope and limitations are in VERCEL_VERIFICATION.md.
