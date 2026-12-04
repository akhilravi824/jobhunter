# Backend implementation status

Implemented in source, runtime testing pending:
- Supabase initial migration and customer RLS.
- Public Greenhouse/Ashby/Lever feed adapters, explicit coverage scope and bounded retries.
- Conservative heuristic sponsorship classification; review gate before positive publication.
- Local review workflow, server-only Supabase publishing and readback; single writer assumption.
- Employer registry importer (authorized CSV, explicit ranking year; no bundled dataset).
- Explainable title/location/freshness shortlist, not full resume matching.

Registry commands (dry-run first): python3 -m backend.registry path/to/authorized.csv --year 2024
Add --apply only after reviewing output and applying the database migration; use an appropriately licensed data source. No 2026 Fortune membership is implied. Register verified ATS board tokens separately.

Still pending: live tests, deployed DB, actual employer board registry population, Workday integration, scheduled ingestion, source-specific closure evidence, richer date provenance, full resume matching, admin API, auth integration tests, billing, commercial deployment. Do not present this as a launched service.
