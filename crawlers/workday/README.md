# Workday Crawler Adapter (`crawlers/workday/`)

Server-side adapter implementing the Workday section of `docs/DATA_CONTRACT.md`.

## Contract Guarantees
- **Explicit tenant configuration only:** Requires `employer_slug`, `https://` `tenant_base_url`, `tenant_id`, and `site_id`. Never guesses tenant URLs or bypasses authentication, CAPTCHAs, or rate limits.
- **No fabricated posting dates:** Only explicit ISO calendar dates (`YYYY-MM-DD`) are parsed into `posted_date`. Relative labels like `Posted 30+ Days Ago` resolve to `None`.
- **Conservative employment type:** Defaults to `unknown` unless confirmed by structured Workday metadata (`full_time`, `part_time`, `contract`, `temporary`, `internship`).
- **U.S. location verification:** Tags `is_us_location` and `us_location_evidence` conservatively; non-U.S. and ambiguous `"Remote"` entries are marked `is_us_location=False`.
- **Transient full ad text:** `WorkdayJobRecord.transient_source_text` is passed to the backend's `backend.sponsorship.classify()` and omitted from `to_persisted_dict()` so full employer descriptions are not persisted by default.
- **Safe failure handling:** Captures `pages_checked`, `ads_checked`, and `blockers`. `can_mark_missing_closed` is strictly `False` after any partial, blocked, truncated, or failed run.
- **No direct database writes:** Returns normalized records to the backend ingestion pipeline.

## Running Fixture Tests
From the repository root (Python 3.10+ for all tests including `backend/sponsorship.py`):

```bash
python3 -m unittest discover -s tests
```
