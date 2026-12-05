# Vercel production verification — 2026-12-04

Production site: https://jobhunter-green.vercel.app
Project: traders5/jobhunter
Deployment: https://vercel.com/traders5/jobhunter/DSN83fmcFS12zzSnUgABQNfeiWux
Deployment URL: https://jobhunter-bd6b5pcbh-traders5.vercel.app
Source branch: feature/gemini-frontend-workday
Source commit: c095010f4e0536520bcb293faaffc015afc69d96

## Completed on the hosted site

- Vercel reported the production redeployment Ready and Current, assigned to the
  existing production domain. It rebuilt the existing frontend source.
- The existing VITE_SUPABASE_URL configuration was inspected and is
  https://uyxwccvsmontecbuklau.supabase.co.
- The project's enabled browser-safe publishable key was added as
  VITE_SUPABASE_PUBLISHABLE_KEY for Production and Preview. Key values are not
  included in this repository.
- After redeployment and reloading the production site, the missing-key banner
  disappeared and live sign-in became enabled.
- A single sign-in attempt for a nonexistent example.invalid test identity
  reached Supabase and displayed Invalid login credentials. No test account,
  signup email or fabricated job was created by this check.
- The frontend and Workday GitHub branch was neither changed nor merged.
- No service_role or secret API key was added to frontend build variables.

## Database security follow-up

Applied a narrow permission-only migration that revokes EXECUTE on the existing
public.rls_auto_enable() helper from PUBLIC, anon and authenticated. The function
body, owner, service_role grant and ensure_rls event trigger were preserved.
Source file: supabase/migrations/20261204235720_restrict_rls_auto_enable_execute.sql
Remote migration: 20261204235740_restrict_rls_auto_enable_execute

All five helper checks returned true: browser access blocked, owner/service_role
access retained, automatic-RLS event trigger still enabled. The two WARN-level
security advisor findings cleared. The remaining INFO for crawl_runs having no
browser RLS policy is expected; browser roles have no table privileges.

All 15 application table/role grant checks and the rollback-only two-user
database isolation script passed again after this change.

## Pending authenticated browser checks

The production confirmation/recovery redirect configuration requires the owner's
Supabase Dashboard session. The database connector does not expose Auth URL
configuration. No Auth protections were disabled to bypass this requirement.

After the redirect configuration is verified, complete signup/email confirmation,
sign-in, profile save/readback, session restore, two-account isolation, sign-out,
and recovery through the production Vercel frontend. Enter passwords directly in
the browser; do not store them in repository fixtures or chat. No authenticated
browser success is claimed yet.

The Python ingestion runtime is separate from the Vite frontend. Its service
credential and human-reviewed employer/job inputs are not configured by adding
the public frontend key. No live job publication or ingestion deployment is
claimed by this verification.
