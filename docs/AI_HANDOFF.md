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
