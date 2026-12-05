"""Offline fixture tests for crawlers/workday/ enforcing DATA_CONTRACT.md."""

from __future__ import annotations

import datetime as dt
import json
import unittest
from pathlib import Path
from typing import Any, Optional

from backend.publish import row_for_publish
from backend.sponsorship import classify
from crawlers.workday import (
    HttpResponse,
    WorkdayAdapter,
    WorkdayTenantConfig,
    build_review_bundle,
    normalize_employment_type,
    parse_workday_posted_date,
    strip_html_to_text,
    verify_us_location,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "crawlers" / "workday" / "fixtures"


def _load_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


def _make_config(page_size: int = 2, max_pages: int = 10) -> WorkdayTenantConfig:
    return WorkdayTenantConfig(
        employer_slug="example-corp",
        tenant_base_url="https://examplecorp.wd5.myworkdayjobs.com",
        tenant_id="examplecorp",
        site_id="Careers",
        page_size=page_size,
        max_pages=max_pages,
    )


class WorkdayConfigTests(unittest.TestCase):
    def test_requires_https_and_explicit_tenant_fields(self) -> None:
        with self.assertRaises(ValueError):
            WorkdayTenantConfig(
                employer_slug="example-corp",
                tenant_base_url="http://examplecorp.wd5.myworkdayjobs.com",
                tenant_id="examplecorp",
                site_id="Careers",
            )
        with self.assertRaises(ValueError):
            WorkdayTenantConfig(
                employer_slug="example-corp",
                tenant_base_url="https://user:pass@examplecorp.wd5.myworkdayjobs.com",
                tenant_id="examplecorp",
                site_id="Careers",
            )
        with self.assertRaises(ValueError):
            WorkdayTenantConfig(
                employer_slug="Invalid Slug!",
                tenant_base_url="https://examplecorp.wd5.myworkdayjobs.com",
                tenant_id="examplecorp",
                site_id="Careers",
            )

    def test_builds_canonical_urls(self) -> None:
        cfg = _make_config()
        self.assertEqual(
            cfg.jobs_api_url,
            "https://examplecorp.wd5.myworkdayjobs.com/wday/cxs/examplecorp/Careers/jobs",
        )
        self.assertEqual(
            cfg.apply_url_for("/job/Austin-TX/Role_1"),
            "https://examplecorp.wd5.myworkdayjobs.com/Careers/job/Austin-TX/Role_1",
        )


class WorkdayNormalizerTests(unittest.TestCase):
    def test_employment_type_defaults_to_unknown_unless_confirmed(self) -> None:
        self.assertEqual(normalize_employment_type("Full time"), "full_time")
        self.assertEqual(normalize_employment_type("Regular Full-Time"), "full_time")
        self.assertEqual(normalize_employment_type("Part time"), "part_time")
        self.assertEqual(normalize_employment_type("Full time", "Intern"), "internship")
        self.assertEqual(normalize_employment_type("Contractor"), "contract")
        self.assertEqual(normalize_employment_type("Temporary"), "temporary")
        self.assertEqual(normalize_employment_type(""), "unknown")
        self.assertEqual(normalize_employment_type(None), "unknown")
        self.assertEqual(normalize_employment_type("Flexible Schedule"), "unknown")

    def test_posted_date_never_fabricated(self) -> None:
        self.assertEqual(parse_workday_posted_date("2026-11-28"), "2026-11-28")
        self.assertEqual(
            parse_workday_posted_date("2026-11-28T15:30:00Z"), "2026-11-28"
        )
        self.assertIsNone(
            parse_workday_posted_date(None, posted_on="Posted 30+ Days Ago")
        )
        self.assertIsNone(
            parse_workday_posted_date(None, posted_on="Posted Today")
        )
        self.assertIsNone(parse_workday_posted_date("2026-02-30"))
        self.assertIsNone(parse_workday_posted_date("Posted 3 Days Ago"))

    def test_us_location_verification(self) -> None:
        self.assertTrue(verify_us_location("Austin, TX")[0])
        self.assertTrue(verify_us_location("Remote - United States")[0])
        self.assertTrue(verify_us_location("Remote, US")[0])
        self.assertTrue(
            verify_us_location("Remote", additional_locations=["Seattle, WA"])[0]
        )
        self.assertTrue(verify_us_location("Anywhere", country_code="US")[0])

        self.assertFalse(verify_us_location("Remote")[0])
        self.assertFalse(verify_us_location("London, United Kingdom")[0])
        self.assertFalse(verify_us_location("Toronto, CA")[0])
        self.assertFalse(verify_us_location("Ontario, Canada")[0])
        self.assertFalse(verify_us_location("Bengaluru, India")[0])
        self.assertFalse(verify_us_location("Georgia")[0])

    def test_strip_html_to_text(self) -> None:
        text = strip_html_to_text(
            "<p>Hello &amp; welcome.</p><script>alert(1)</script><p>Visa sponsorship is available for this position.</p>"
        )
        self.assertEqual(
            text, "Hello & welcome.\nVisa sponsorship is available for this position."
        )


class WorkdayAdapterFixtureTests(unittest.TestCase):
    def _fixture_fetcher(
        self,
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

    def test_successful_multi_page_crawl_and_contract_fields(self) -> None:
        ticks = iter(
            [
                "2026-12-03T10:00:00Z",
                "2026-12-03T10:00:01Z",
                "2026-12-03T10:00:02Z",
                "2026-12-03T10:00:03Z",
                "2026-12-03T10:00:04Z",
            ]
        )
        adapter = WorkdayAdapter(
            _make_config(page_size=2, max_pages=10),
            fetcher=self._fixture_fetcher,
            clock=lambda: next(ticks),
        )
        result = adapter.crawl()

        self.assertEqual(result.outcome, "success")
        self.assertTrue(result.can_mark_missing_closed)
        self.assertEqual(result.pages_checked, 2)
        self.assertEqual(result.ads_checked, 3)
        self.assertEqual(result.records_count, 3)
        self.assertEqual(result.us_verified_count, 2)
        self.assertEqual(len(result.blockers), 0)

        req1, req2, req3 = result.records

        # Record 1: US, full_time, exact ISO posted_date, verified_at present,
        # transient description excluded from persisted dict, classifies as offered.
        self.assertEqual(req1.employer_slug, "example-corp")
        self.assertEqual(req1.requisition_id, "REQ-1001")
        self.assertEqual(req1.employment_type, "full_time")
        self.assertEqual(req1.posted_date, "2026-11-28")
        self.assertEqual(req1.verified_at, "2026-12-03T10:00:01Z")
        self.assertTrue(req1.is_us_location)
        self.assertNotIn("transient_source_text", req1.to_persisted_dict())
        self.assertIsNotNone(req1.transient_source_text)
        ev1 = classify(req1.transient_source_text or "")
        self.assertEqual(ev1.status, "offered")
        self.assertEqual(ev1.excerpt, "Visa sponsorship is available for this position")

        # Record 2: missing timeType -> unknown; relative postedOn -> None (not fabricated);
        # additionalLocations confirms US; visa question classifies as unknown.
        self.assertEqual(req2.employment_type, "unknown")
        self.assertIsNone(req2.posted_date)
        self.assertTrue(req2.is_us_location)
        ev2 = classify(req2.transient_source_text or "")
        self.assertEqual(ev2.status, "unknown")

        # Record 3: UK location rejected by US verifier; classifies as denied.
        self.assertFalse(req3.is_us_location)
        ev3 = classify(req3.transient_source_text or "")
        self.assertEqual(ev3.status, "denied")

    def test_blocked_crawl_stops_without_bypass_and_forbids_closure(self) -> None:
        def blocked_fetcher(
            method: str,
            url: str,
            json_body: Optional[dict[str, Any]],
            headers: dict[str, str],
            timeout: float,
        ) -> HttpResponse:
            del method, url, json_body, headers, timeout
            return HttpResponse(
                200,
                "<!doctype html><html><body>Please verify you are human (CAPTCHA)</body></html>",
                {},
            )

        adapter = WorkdayAdapter(_make_config(), fetcher=blocked_fetcher)
        result = adapter.crawl()

        self.assertEqual(result.outcome, "blocked")
        self.assertFalse(result.can_mark_missing_closed)
        self.assertEqual(result.pages_checked, 1)
        self.assertEqual(result.records_count, 0)
        self.assertEqual(result.blockers[0].code, "access_challenge")

    def test_partial_crawl_never_allows_marking_missing_jobs_closed(self) -> None:
        def partial_fetcher(
            method: str,
            url: str,
            json_body: Optional[dict[str, Any]],
            headers: dict[str, str],
            timeout: float,
        ) -> HttpResponse:
            if method == "POST" and (json_body or {}).get("offset", 0) == 2:
                return HttpResponse(429, "Too Many Requests", {})
            return self._fixture_fetcher(method, url, json_body, headers, timeout)

        adapter = WorkdayAdapter(_make_config(page_size=2), fetcher=partial_fetcher)
        result = adapter.crawl()

        self.assertEqual(result.outcome, "partial")
        self.assertFalse(result.can_mark_missing_closed)
        self.assertEqual(result.records_count, 2)
        self.assertEqual(result.blockers[0].code, "rate_limited")

    def test_max_pages_truncation_marks_partial_and_disables_closure(self) -> None:
        adapter = WorkdayAdapter(
            _make_config(page_size=2, max_pages=1),
            fetcher=self._fixture_fetcher,
        )
        result = adapter.crawl()

        self.assertEqual(result.outcome, "partial")
        self.assertFalse(result.can_mark_missing_closed)
        self.assertEqual(result.pages_checked, 1)
        self.assertEqual(result.blockers[0].code, "max_pages_reached")

    def test_detail_failure_leaves_crawl_partial_and_skips_unverified_record(self) -> None:
        def flaky_detail_fetcher(
            method: str,
            url: str,
            json_body: Optional[dict[str, Any]],
            headers: dict[str, str],
            timeout: float,
        ) -> HttpResponse:
            if method == "GET" and "REQ-1002" in url:
                return HttpResponse(503, "Service Unavailable", {})
            return self._fixture_fetcher(method, url, json_body, headers, timeout)

        adapter = WorkdayAdapter(_make_config(page_size=2), fetcher=flaky_detail_fetcher)
        result = adapter.crawl()

        self.assertEqual(result.outcome, "partial")
        self.assertFalse(result.can_mark_missing_closed)
        self.assertEqual(result.records_count, 2)
        self.assertEqual([r.requisition_id for r in result.records], ["REQ-1001", "REQ-1003"])
        self.assertEqual(result.blockers[0].code, "upstream_error")

    def test_review_export_compatible_with_backend_publish(self) -> None:
        fresh_ts = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
        adapter = WorkdayAdapter(
            _make_config(page_size=2, max_pages=10),
            fetcher=self._fixture_fetcher,
            clock=lambda: fresh_ts,
        )
        result = adapter.crawl()
        bundle = build_review_bundle([result])

        self.assertEqual(len(bundle["runs"]), 1)
        self.assertEqual(len(bundle["candidates"]), 3)

        first = bundle["candidates"][0]
        self.assertFalse(first["reviewed"])
        self.assertIsNone(first["reviewed_posted_date"])
        self.assertEqual(first["source_posted_date"], "2026-11-28")
        self.assertNotIn("transient_source_text", first)

        # Unreviewed candidate must be rejected by backend.publish.row_for_publish
        with self.assertRaises(ValueError):
            row_for_publish(first, "emp-uuid-1")

        # After explicit human review confirmation, row_for_publish accepts it
        reviewed_candidate = {
            **first,
            "reviewed": True,
            "review_note": "Confirmed active employer URL and sponsorship wording.",
            "reviewed_posted_date": first["source_posted_date"],
        }
        row = row_for_publish(reviewed_candidate, "emp-uuid-1")
        self.assertEqual(row["employer_id"], "emp-uuid-1")
        self.assertEqual(row["requisition_id"], "REQ-1001")
        self.assertEqual(row["employment_type"], "full_time")
        self.assertEqual(row["sponsorship_status"], "offered")
        self.assertEqual(row["posted_date"], "2026-11-28")


if __name__ == "__main__":
    unittest.main()
