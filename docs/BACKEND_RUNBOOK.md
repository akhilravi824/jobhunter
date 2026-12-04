# Backend discovery — first vertical slice

Python 3.10+, standard library only. Based on the public Greenhouse Job Board API, Ashby Job Postings API and Lever Postings API (links below). Verify employer board ownership and access/usage terms before adding each source. No private or paid ATS API is required.

1. Create a LOCAL sources.json array of objects with employer_slug, ats (greenhouse, ashby, lever, lever_eu) and board (verified public board token). No employers are seeded automatically.
2. Run: python3 -m unittest discover -s tests
3. Run: python3 -m backend.discovery --sources sources.json --output review.json
4. Open review.json privately. For each eligible role, confirm US location, full-time regular direct hire, active application path, and exact positive employment sponsorship language in the original ad. Verify conflicts/clearance/transfer caveats. Set reviewed=true only after checking; write review_note and reviewed_posted_date (ISO date) only if the original posting date is confirmed. Leave unknown dates null. Do not change source dates into original posted dates. Structured feed metadata and classifier alone are not enough.
5. Run: python3 -m backend.publish review.json (validation only).
6. After applying the reviewed Supabase migration and seeding verified employer slugs, set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY privately in your shell or CI secrets. Run with --apply to actually upsert approved jobs. Recheck rows in Supabase. Do not upload secrets or review artifacts to GitHub.

The public board feed review status only covers that feed, not every company portal or individual job. Blocked/partial scans never close jobs. Unknown type or country needs human verification before publication; correct reviewed metadata against source. The schema has no source-date provenance column yet; raw feed date and kind are retained only in the local review file. No automatic coverage database write, closure handling, scheduling, matching or billing yet. The foundation migration and rollback-only database role tests are verified; no live ads or publisher ingestion writes have been verified.

Official docs:
- https://docs.greenhouse.io/job-board
- https://developers.ashbyhq.com/docs/public-job-posting-api
- https://github.com/lever/postings-api

The Workday adapter remains Gemini-owned and can emit the same review record shape after integration. Coordinate changes through docs/DATA_CONTRACT.md.

Supabase target: https://uyxwccvsmontecbuklau.supabase.co. The existing foundation
is already applied; do not rerun it. Set SUPABASE_URL to that exact project and
use its own server credential. See SUPABASE_SETUP.md for verification results
and remaining runtime setup. On hosts with an older default Python, explicitly
use Python 3.10+ (validation for this change used python3.12).
