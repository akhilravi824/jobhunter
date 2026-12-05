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

## Live account end-to-end test

Tested against the production Vercel site with one explicitly approved test
account. No demo mode or local frontend was used for these checks.

| Check | Result |
| --- | --- |
| Signup and confirmation email delivery | Passed; test account created and email confirmed |
| Password length validation | Server rejected a password over its 72-character limit; valid-length signup then succeeded |
| Login with confirmed account | Passed |
| Private profile save | Passed; database readback confirmed every submitted test field |
| Session persistence after full reload | Passed |
| Profile reload from Supabase | Passed; all saved test values reappeared |
| Jobs, Employer Coverage and Tracker views | Passed for the empty catalog |
| Logout | Passed; login form returned and server refresh sessions were cleared |
| Full reload after logout | Passed; authenticated workspace remained inaccessible |
| Re-login followed by final logout | Passed; final server check confirmed no test-account sessions remained |

The test account and its clearly labeled private test profile were retained.
Passwords, tokens, email links and personal account identifiers are not stored in
this repository. No employers or jobs were fabricated or seeded.

## Localhost redirect bug — fixed

The owner's existing Supabase Dashboard session showed:
- Previous Site URL: http://localhost:3000
- Previous Redirect URLs: none

Saved and verified:
- Site URL: https://jobhunter-green.vercel.app
- Exact allowed redirect: https://jobhunter-green.vercel.app

A newly issued recovery email contained the production Vercel redirect, and its
callback navigated to that origin instead of localhost. The callback itself was
rejected by Supabase with access_denied / otp_expired (invalid or expired link).
One additional recovery request was rejected with email rate limit exceeded.
No more email requests were made, no limits were weakened, and no paid email
service was added. A complete password-reset flow therefore remains unverified;
this report does not claim it passed. Use a newly issued link when the email
quota permits another request. Existing confirmation/recovery links are one-use
and may already be consumed or expired.

## Remaining coverage

The catalog has zero jobs and employers, so saving a real role and updating or
removing a tracker entry were not exercised in the production browser. Two-user
isolation passed at the database role level, but a two-account browser test was
not performed. No full password change or session-expiry simulation was run.

The Python ingestion runtime is separate from the Vite frontend. Its service
credential and human-reviewed employer/job inputs are not configured by adding
the public frontend key. No live job publication or ingestion deployment is
claimed by this verification.
