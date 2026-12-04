# JobHunter Supabase setup

Active project: `uyxwccvsmontecbuklau`
API URL: https://uyxwccvsmontecbuklau.supabase.co

The user restored this existing project on 2026-12-04. The retired project
`ugjvomfebvolcrwmoilc` is not an authorized backend publishing target.

## Applied foundation

Authenticated administration confirmed the active project ID, API URL and
ACTIVE_HEALTHY status. Before applying the migration, public tables and migration
history were empty, and no jobhunter_touch_updated_at function existed.

The exact, unchanged contents of
`supabase/migrations/202612030001_foundation.sql` were applied once through
Supabase's migration tool as `foundation`. Supabase recorded version
`20261204233740`. This is the same migration blob on the inspected backend and
Gemini branches (`46c5e054d41c351930e27372db50a2d983215d1b`).
Do not reapply it. The remote version differs from the source filename; reconcile
that baseline before any future CLI migration push. No CLI history repair was run.

Verification on 2026-12-04:
- All five tables exist with RLS enabled.
- Four expected policies protect own profiles/saved jobs and allow authenticated
  catalog reads. crawl_runs intentionally has no browser policy.
- The original `supabase/verify_foundation.sql` passed, and the
  role/table/privilege matrix now appended to that file passed all 15 rows.
- `supabase/test_isolation.sql` passed using two temporary user identities and
  actual authenticated, anon and service_role database roles. Own CRUD worked;
  cross-user reads, inserts, ownership reassignment, updates and deletes were
  blocked. Catalog writes and crawl log reads were blocked for customers.
- All fixture inserts were rolled back. All five application tables were empty
  after verification. No real customer data was imported or modified.

The SQL isolation test verifies database roles and claims. It does not verify
email delivery, browser login, redirect configuration, or session refresh.
The Auth settings endpoint confirmed email authentication enabled, signup enabled,
and email confirmation required (mailer_autoconfirm=false). No Auth settings were
changed and no signup emails were sent.

## Runtime configuration and coordination

Backend environment, stored privately:
```env
SUPABASE_URL=https://uyxwccvsmontecbuklau.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<this project's legacy service_role JWT>
```
The existing publisher uses this legacy JWT as both apikey and Bearer credential.
Do not put service credentials in VITE_ variables, chat, Git or browser hosting
public environment settings. No runtime service credential was retrieved or
installed during this task, and live publisher ingestion remains untested.

Gemini owns `feature/gemini-frontend-workday`. At inspected commit
`c095010f4e0536520bcb293faaffc015afc69d96`, its client default URL,
frontend README and root environment template already target this project.
That branch was not edited or merged. Coordinate any environment overrides with
Gemini; confirm `frontend/.env.local` uses:
```env
VITE_SUPABASE_URL=https://uyxwccvsmontecbuklau.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=<this project's enabled publishable key>
```
The project has an enabled publishable key; keys are not committed here.

Before live use, verify email/password signup/sign-in, confirmation and recovery,
allowed redirect URLs, sign-out/session expiry, and two-account behavior through
the frontend. Run reviewed ingestion only after privately configuring the backend
credential and a verified employer registry. No deployment, paid service, data
transfer, billing, or automatic job applications were performed.

## Existing security advisories

The advisor reports two WARN findings on the existing
`public.rls_auto_enable()` SECURITY DEFINER helper: anon and authenticated can
execute it. This helper is not created by the foundation migration. Its grants
were left unchanged to preserve existing project work; review them before launch:
[anonymous execution](https://supabase.com/docs/guides/database/database-linter?lint=0028_anon_security_definer_function_executable)
and [authenticated execution](https://supabase.com/docs/guides/database/database-linter?lint=0029_authenticated_security_definer_function_executable).
The INFO finding for crawl_runs having RLS without policies is expected: browser
roles have no table grants, and service_role owns ingestion access.

## Rechecking safely

Run `supabase/verify_foundation.sql` for read-only structure, policy and grant
checks. Run the entire `supabase/test_isolation.sql` in one SQL Editor execution
as postgres; it rolls back its random-ID fixtures and raises on failure. Never
run only its fixture setup section or replace its ROLLBACK with COMMIT.
