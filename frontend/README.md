# JobHunter Frontend (`frontend/`)

Responsive React + TypeScript + Vite + Tailwind CSS client implementing `docs/DATA_CONTRACT.md` and `docs/ARCHITECTURE.md`.

## Environment Variables
Create `frontend/.env.local` (never committed) using only public browser-safe variables:

```env
VITE_SUPABASE_URL=https://uyxwccvsmontecbuklau.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=<your-supabase-publishable-or-anon-key>
# Optional: set to true only when intentionally running with local test fixtures
# VITE_DEMO_MODE=false
# Optional: set to true in public production to hide the Demo Mode button on the login screen
# VITE_HIDE_DEMO_BUTTON=false
```

Never place `SUPABASE_SERVICE_ROLE_KEY` or any secret in `VITE_*` variables.

## Commands
From `frontend/`:

```bash
npm install
npm run dev
npm run typecheck
npm run test
npm run build
# Two-account live RLS isolation verification (requires two confirmed test accounts in env):
npm run verify:rls
```

## Contract & Safety Guardrails
- Authenticated users only read shared `employers` and `jobs`, and upsert only their own `profiles` and `saved_jobs`.
- `crawl_runs` is never queried from the client.
- Verified jobs filter strictly enforces: `status = 'open'`, `employment_type = 'full_time'`, `sponsorship_status IN ('offered', 'conditional', 'transfer_only')`, and `verified_at IS NOT NULL`.
- Jobs sort strictly by `posted_date DESC NULLS LAST` without substituting `first_seen_at`.
- Fake fixture data is used only in explicit Demo Mode (via UI opt-in, `?demo=1`, or `VITE_DEMO_MODE=true`).
- No admin controls, no billing checkout, and no automatic applications.
- Commercial hosting deployment is intentionally deferred pending cost approval.
