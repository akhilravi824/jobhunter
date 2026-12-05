"""Offline unit tests for crawlers/auto_sync.py safety and contract rules."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any, Optional

from backend.ats import Candidate
from crawlers.auto_sync import (
    CrawlBatch,
    NormalizedJob,
    compute_sync_plan,
    sync_sources,
)
from crawlers.workday import HttpResponse

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "crawlers" / "workday" / "fixtures"


def _load_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


class _FakeSyncStore:
    def __init__(self, initial_open_jobs: Optional[list[dict[str, Any]]] = None) -> None:
        self.employers_updated: list[dict[str, Any]] = []
        self.upserted_jobs: list[dict[str, Any]] = []
        self.closed_job_ids: list[str] = []
        self.crawl_runs: list[dict[str, Any]] = []
        self._open_jobs = list(initial_open_jobs or [])

    def ensure_employer(self, batch: CrawlBatch) -> str:
        self.employers_updated.append(
            {
                "slug": batch.employer_slug,
                "coverage_status": batch.coverage_status,
                "note": batch.coverage_note,
            }
        )
        return f"emp-{batch.employer_slug}"

    def list_open_jobs(self, employer_id: str) -> list[dict[str, Any]]:
        del employer_id
        return list(self._open_jobs)

    def upsert_jobs(self, employer_id: str, rows: list[dict[str, Any]]) -> int:
        for row in rows:
            self.upserted_jobs.append({**row, "employer_id": employer_id})
        return len(rows)

    def close_jobs(self, job_ids: list[str]) -> int:
        self.closed_job_ids.extend(job_ids)
        return len(job_ids)

    def record_crawl_run(
        self, employer_id: str, batch: CrawlBatch, eligible_count: int
    ) -> None:
        self.crawl_runs.append(
            {
                "employer_id": employer_id,
                "outcome": batch.crawl_outcome,
                "ads_checked": batch.ads_checked,
                "eligible_count": eligible_count,
            }
        )


class AutoSyncSafetyTests(unittest.TestCase):
    def test_preserves_existing_posted_date_and_closes_missing_only_on_clean_crawl(self) -> None:
        clean_batch = CrawlBatch(
            employer_slug="acme",
            employer_name="Acme Corp",
            ats="greenhouse",
            sector="Tech",
            career_url="https://acme.example.com/jobs",
            coverage_status="reviewed",
            crawl_outcome="success",
            can_mark_missing_closed=True,
            ads_checked=1,
            jobs=(
                NormalizedJob(
                    employer_slug="acme",
                    requisition_id="REQ-1",
                    title="Backend Engineer",
                    location="Austin, TX",
                    employment_type="full_time",
                    apply_url="https://acme.example.com/jobs/1",
                    posted_date=None,
                    sponsorship_status="offered",
                    sponsorship_evidence="Visa sponsorship is available for this position",
                    verified_at="2026-12-04T12:00:00Z",
                    is_us_location=True,
                ),
            ),
            coverage_note="clean",
            started_at="2026-12-04T12:00:00Z",
            finished_at="2026-12-04T12:00:05Z",
        )

        existing = [
            {"id": "job-uuid-1", "requisition_id": "REQ-1", "posted_date": "2026-11-15"},
            {"id": "job-uuid-old", "requisition_id": "REQ-OLD", "posted_date": "2026-10-01"},
        ]
        upserts, to_close = compute_sync_plan(clean_batch, existing)

        self.assertEqual(len(upserts), 1)
        self.assertEqual(upserts[0]["posted_date"], "2026-11-15")
        self.assertEqual(to_close, ["job-uuid-old"])

    def test_partial_or_blocked_crawl_never_closes_existing_open_jobs(self) -> None:
        partial_batch = CrawlBatch(
            employer_slug="acme",
            employer_name="Acme Corp",
            ats="workday",
            sector=None,
            career_url=None,
            coverage_status="partial",
            crawl_outcome="partial",
            can_mark_missing_closed=False,
            ads_checked=1,
            jobs=(),
            coverage_note="Workday partial: rate_limited",
            started_at="2026-12-04T12:00:00Z",
            finished_at="2026-12-04T12:00:05Z",
        )
        existing = [
            {"id": "job-uuid-1", "requisition_id": "REQ-1", "posted_date": "2026-11-15"}
        ]
        upserts, to_close = compute_sync_plan(partial_batch, existing)
        self.assertEqual(upserts, [])
        self.assertEqual(to_close, [])

    def test_sync_sources_greenhouse_and_workday_apply_and_dry_run(self) -> None:
        def fake_discover(source: Any) -> tuple[list[Candidate], dict[str, Any]]:
            return (
                [
                    Candidate(
                        employer_slug=source.employer_slug,
                        ats=source.ats,
                        requisition_id="GH-100",
                        title="Senior SWE",
                        location="San Francisco, CA, US",
                        employment_type="full_time",
                        apply_url="https://boards.greenhouse.io/acme/jobs/100",
                        posted_date=None,
                        source_date="2026-12-01T00:00:00Z",
                        source_date_kind="updated_at",
                        us_location=True,
                        sponsorship_status="offered",
                        sponsorship_evidence="Visa sponsorship is available for this position",
                        checked_at="2026-12-04T12:00:00Z",
                    ),
                    Candidate(
                        employer_slug=source.employer_slug,
                        ats=source.ats,
                        requisition_id="GH-UK",
                        title="London Engineer",
                        location="London, UK",
                        employment_type="full_time",
                        apply_url="https://boards.greenhouse.io/acme/jobs/200",
                        posted_date=None,
                        source_date=None,
                        source_date_kind=None,
                        us_location=False,
                        sponsorship_status="offered",
                        sponsorship_evidence="Visa sponsorship is available for this position",
                        checked_at="2026-12-04T12:00:00Z",
                    ),
                ],
                {
                    "employer_slug": source.employer_slug,
                    "ats": source.ats,
                    "coverage_status": "reviewed",
                    "pages": 1,
                    "normalized": 2,
                    "skipped": 0,
                    "blocker": None,
                },
            )

        def fake_workday_fetcher(
            method: str,
            url: str,
            json_body: Optional[dict[str, Any]],
            headers: dict[str, str],
            timeout: float,
        ) -> HttpResponse:
            del headers, timeout
            if method == "POST" and url.endswith("/jobs"):
                offset = (json_body or {}).get("offset", 0)
                if offset == 0:
                    return HttpResponse(200, _load_fixture("listings_page_1.json"), {})
                if offset == 2:
                    return HttpResponse(200, _load_fixture("listings_page_2.json"), {})
                return HttpResponse(200, json.dumps({"total": 3, "jobPostings": []}), {})
            if "REQ-1001" in url:
                return HttpResponse(200, _load_fixture("detail_req_1001.json"), {})
            if "REQ-1002" in url:
                return HttpResponse(200, _load_fixture("detail_req_1002.json"), {})
            if "REQ-1003" in url:
                return HttpResponse(200, _load_fixture("detail_req_1003.json"), {})
            return HttpResponse(404, "Not found", {})

        sources = [
            {
                "employer_slug": "acme-gh",
                "name": "Acme GH",
                "ats": "greenhouse",
                "board": "acme",
            },
            {
                "employer_slug": "example-corp",
                "name": "Example Corp",
                "ats": "workday",
                "tenant_base_url": "https://examplecorp.wd5.myworkdayjobs.com",
                "tenant_id": "examplecorp",
                "site_id": "Careers",
                "page_size": 2,
            },
        ]

        # Dry run must not write anything
        dry_store = _FakeSyncStore()
        dry_report = sync_sources(
            sources,
            apply=False,
            store=dry_store,
            ats_discover=fake_discover,
            workday_fetcher=fake_workday_fetcher,
        )
        self.assertEqual(dry_report["mode"], "dry_run")
        self.assertEqual(len(dry_store.upserted_jobs), 0)
        self.assertEqual(len(dry_store.crawl_runs), 0)

        # Apply writes only US-verified jobs and closes stale ones on clean crawl
        live_store = _FakeSyncStore(
            initial_open_jobs=[
                {"id": "stale-1", "requisition_id": "OLD-999", "posted_date": "2026-09-01"}
            ]
        )
        live_report = sync_sources(
            sources,
            apply=True,
            store=live_store,
            ats_discover=fake_discover,
            workday_fetcher=fake_workday_fetcher,
        )
        self.assertEqual(live_report["mode"], "apply")
        self.assertEqual(len(live_store.employers_updated), 2)
        self.assertEqual(len(live_store.crawl_runs), 2)
        # 1 US job from GH + 2 US jobs from Workday fixture (REQ-1003 UK excluded)
        self.assertEqual(len(live_store.upserted_jobs), 3)
        self.assertEqual(
            [j["requisition_id"] for j in live_store.upserted_jobs],
            ["GH-100", "REQ-1001", "REQ-1002"],
        )
        # Both clean crawls closed stale-1
        self.assertIn("stale-1", live_store.closed_job_ids)


if __name__ == "__main__":
    unittest.main()
