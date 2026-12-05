"""Automated daily job sync runner for JobHunter (Greenhouse, Ashby, Lever, Workday).

Implements DATA_CONTRACT.md safety rules:
- Uses explicit configured sources only (no blind guessing or access-control bypass).
- Runs conservative backend.sponsorship.classify() transiently; never persists full
  employer job descriptions.
- Only upserts U.S.-verified jobs with valid https:// apply URLs.
- Preserves existing posted_date if a subsequent crawl returns None; never fabricates
  posted_date or substitutes first_seen_at.
- Marks disappeared open jobs as 'closed' ONLY when a crawl finished cleanly
  (coverage_status == 'reviewed', zero blockers, ads_checked > 0). Partial,
  blocked, or failed crawls NEVER close live jobs.
- Defaults to dry-run (no database writes). Pass --apply with SUPABASE_URL and
  SUPABASE_SERVICE_ROLE_KEY set privately in your shell or GitHub Secrets.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from backend.ats import Source, discover, https_url
from backend.sponsorship import classify
from crawlers.workday import WorkdayAdapter, WorkdayTenantConfig

EXPECTED_SUPABASE_URL = "https://uyxwccvsmontecbuklau.supabase.co"
ELIGIBLE_SPONSORSHIP = frozenset({"offered", "conditional", "transfer_only"})
VALID_EMPLOYMENT_TYPES = frozenset(
    {"full_time", "part_time", "contract", "temporary", "internship", "unknown"}
)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


@dataclass(frozen=True)
class NormalizedJob:
    employer_slug: str
    requisition_id: str
    title: str
    location: str
    employment_type: str
    apply_url: str
    posted_date: Optional[str]
    sponsorship_status: str
    sponsorship_evidence: Optional[str]
    verified_at: str
    is_us_location: bool


@dataclass(frozen=True)
class CrawlBatch:
    employer_slug: str
    employer_name: str
    ats: str
    sector: Optional[str]
    career_url: Optional[str]
    coverage_status: str  # reviewed | partial | blocked | not_checked
    crawl_outcome: str  # success | partial | blocked | error
    can_mark_missing_closed: bool
    ads_checked: int
    jobs: tuple[NormalizedJob, ...]
    coverage_note: str
    started_at: str
    finished_at: str


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _sanitize_sponsorship(
    status: str, evidence: Optional[str]
) -> tuple[str, Optional[str]]:
    """Enforce DB CHECK: sponsorship_status = 'unknown' OR non-empty evidence."""
    cleaned = (evidence or "").strip() or None
    if status in {"offered", "conditional", "transfer_only", "denied"} and cleaned:
        return status, cleaned[:500]
    return "unknown", None


def _valid_iso_date_or_none(value: Optional[str]) -> Optional[str]:
    if not value or not isinstance(value, str):
        return None
    cleaned = value.strip()
    if len(cleaned) < 10:
        return None
    candidate = cleaned[:10]
    try:
        parsed = dt.date.fromisoformat(candidate)
    except ValueError:
        return None
    if parsed > dt.datetime.now(dt.timezone.utc).date():
        return None
    return parsed.isoformat()


def _default_name_from_slug(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-") if part)


def crawl_source_entry(
    entry: dict[str, Any],
    *,
    ats_discover: Callable[..., Any] = discover,
    workday_fetcher: Optional[Any] = None,
) -> CrawlBatch:
    """Crawl a single configured source entry (public ATS or explicit Workday)."""
    ats = str(entry.get("ats", "")).strip().lower()
    slug = str(entry.get("employer_slug", "")).strip()
    name = str(entry.get("name") or _default_name_from_slug(slug)).strip()
    sector = str(entry["sector"]).strip() if entry.get("sector") else None
    career_url = (
        str(entry["career_url"]).strip()
        if entry.get("career_url") and https_url(entry.get("career_url"))
        else None
    )

    started_at = _utc_now_iso()

    if ats == "workday":
        cfg = WorkdayTenantConfig(
            employer_slug=slug,
            tenant_base_url=str(entry["tenant_base_url"]),
            tenant_id=str(entry["tenant_id"]),
            site_id=str(entry["site_id"]),
            page_size=int(entry.get("page_size", 20)),
            max_pages=int(entry.get("max_pages", 25)),
            timeout_seconds=float(entry.get("timeout_seconds", 15.0)),
        )
        result = WorkdayAdapter(cfg, fetcher=workday_fetcher).crawl()
        jobs: list[NormalizedJob] = []
        for rec in result.records:
            if not rec.is_us_location or not rec.verified_at or not https_url(rec.apply_url):
                continue
            ev = classify(rec.transient_source_text or "")
            sp_status, sp_evidence = _sanitize_sponsorship(ev.status, ev.excerpt)
            emp_type = (
                rec.employment_type
                if rec.employment_type in VALID_EMPLOYMENT_TYPES
                else "unknown"
            )
            jobs.append(
                NormalizedJob(
                    employer_slug=slug,
                    requisition_id=rec.requisition_id,
                    title=rec.title,
                    location=rec.location,
                    employment_type=emp_type,
                    apply_url=rec.apply_url,
                    posted_date=_valid_iso_date_or_none(rec.posted_date),
                    sponsorship_status=sp_status,
                    sponsorship_evidence=sp_evidence,
                    verified_at=rec.verified_at,
                    is_us_location=True,
                )
            )

        coverage_map = {
            "success": "reviewed",
            "partial": "partial",
            "blocked": "blocked",
            "error": "partial",
        }
        coverage_status = coverage_map.get(result.outcome, "partial")
        if result.blockers:
            note = f"Workday {result.outcome}: {result.blockers[0].code}"
        else:
            note = (
                f"Workday sync checked {result.ads_checked} ads across "
                f"{result.pages_checked} page(s)."
            )
        can_close = bool(
            result.can_mark_missing_closed
            and result.outcome == "success"
            and result.ads_checked > 0
            and len(result.blockers) == 0
        )
        return CrawlBatch(
            employer_slug=slug,
            employer_name=name,
            ats="workday",
            sector=sector,
            career_url=career_url or cfg.normalized_base_url,
            coverage_status=coverage_status,
            crawl_outcome=result.outcome,
            can_mark_missing_closed=can_close,
            ads_checked=result.ads_checked,
            jobs=tuple(jobs),
            coverage_note=note,
            started_at=result.started_at,
            finished_at=result.finished_at,
        )

    # Greenhouse / Ashby / Lever / Lever EU via backend.ats.discover
    src = Source(employer_slug=slug, ats=ats, board=str(entry["board"]))
    candidates, coverage = ats_discover(src)
    finished_at = _utc_now_iso()

    jobs = []
    for cand in candidates:
        if not cand.us_location or not https_url(cand.apply_url):
            continue
        sp_status, sp_evidence = _sanitize_sponsorship(
            cand.sponsorship_status, cand.sponsorship_evidence
        )
        emp_type = (
            cand.employment_type
            if cand.employment_type in VALID_EMPLOYMENT_TYPES
            else "unknown"
        )
        jobs.append(
            NormalizedJob(
                employer_slug=slug,
                requisition_id=str(cand.requisition_id),
                title=cand.title,
                location=cand.location or "United States",
                employment_type=emp_type,
                apply_url=cand.apply_url,
                posted_date=_valid_iso_date_or_none(cand.posted_date),
                sponsorship_status=sp_status,
                sponsorship_evidence=sp_evidence,
                verified_at=cand.checked_at,
                is_us_location=True,
            )
        )

    cov_status = str(coverage.get("coverage_status", "partial"))
    if cov_status not in {"reviewed", "partial", "blocked", "not_checked"}:
        cov_status = "partial"
    blocker = coverage.get("blocker")
    ads_checked = int(coverage.get("normalized", len(candidates))) + int(
        coverage.get("skipped", 0)
    )

    outcome = (
        "success"
        if cov_status == "reviewed" and not blocker
        else "blocked"
        if cov_status == "blocked"
        else "partial"
    )
    can_close = bool(
        cov_status == "reviewed"
        and not blocker
        and int(coverage.get("skipped", 0)) == 0
        and ads_checked > 0
    )
    note = (
        f"{ats} {cov_status}: {blocker}"
        if blocker
        else f"{ats} public board checked ({len(candidates)} normalized ads)."
    )

    return CrawlBatch(
        employer_slug=slug,
        employer_name=name,
        ats=ats,
        sector=sector,
        career_url=career_url,
        coverage_status=cov_status,
        crawl_outcome=outcome,
        can_mark_missing_closed=can_close,
        ads_checked=ads_checked,
        jobs=tuple(jobs),
        coverage_note=note,
        started_at=started_at,
        finished_at=finished_at,
    )


def compute_sync_plan(
    batch: CrawlBatch,
    existing_open_jobs: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Compute upsert payloads (preserving known posted_date) and IDs to close.

    Guarantees:
    - Existing posted_date is preserved when incoming posted_date is None.
    - Missing open jobs are closed ONLY when batch.can_mark_missing_closed is True.
    """
    existing_by_req = {
        str(row["requisition_id"]): row for row in existing_open_jobs
    }
    seen_reqs: set[str] = set()
    upserts: list[dict[str, Any]] = []

    for job in batch.jobs:
        if job.requisition_id in seen_reqs:
            continue
        seen_reqs.add(job.requisition_id)
        prior = existing_by_req.get(job.requisition_id)
        posted_date = job.posted_date
        if posted_date is None and prior and prior.get("posted_date"):
            posted_date = str(prior["posted_date"])
        upserts.append(
            {
                "requisition_id": job.requisition_id,
                "title": job.title,
                "location": job.location,
                "employment_type": job.employment_type,
                "apply_url": job.apply_url,
                "posted_date": posted_date,
                "sponsorship_status": job.sponsorship_status,
                "sponsorship_evidence": job.sponsorship_evidence,
                "status": "open",
                "verified_at": job.verified_at,
            }
        )

    to_close_ids: list[str] = []
    if batch.can_mark_missing_closed:
        for req_id, row in existing_by_req.items():
            if req_id not in seen_reqs and row.get("id"):
                to_close_ids.append(str(row["id"]))

    return upserts, to_close_ids


class SupabaseSyncStore:
    """Server-only PostgREST client using SUPABASE_SERVICE_ROLE_KEY."""

    def __init__(
        self,
        url: Optional[str] = None,
        service_role_key: Optional[str] = None,
    ) -> None:
        self.url = (url or os.environ.get("SUPABASE_URL", "")).rstrip("/")
        self.key = (
            service_role_key or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        ).strip()
        if self.url != EXPECTED_SUPABASE_URL or not self.key:
            raise RuntimeError(
                "Expected JobHunter SUPABASE_URL and server-only SUPABASE_SERVICE_ROLE_KEY"
            )

    def _request(
        self,
        method: str,
        table: str,
        query: dict[str, str],
        payload: Any = None,
        prefer: Optional[str] = None,
    ) -> Any:
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        qs = f"?{urlencode(query)}" if query else ""
        req = Request(
            f"{self.url}/rest/v1/{table}{qs}",
            data=json.dumps(payload).encode("utf-8") if payload is not None else None,
            headers=headers,
            method=method,
        )
        try:
            with build_opener(_NoRedirect()).open(req, timeout=30) as res:
                raw = res.read()
                return json.loads(raw) if raw else None
        except HTTPError as exc:
            raise RuntimeError(f"Supabase {table} HTTP {exc.code}; stopped") from None

    def ensure_employer(self, batch: CrawlBatch) -> str:
        existing = self._request(
            "GET",
            "employers",
            {"select": "id", "slug": f"eq.{batch.employer_slug}"},
        )
        if isinstance(existing, list) and len(existing) == 1:
            emp_id = str(existing[0]["id"])
            self._request(
                "PATCH",
                "employers",
                {"id": f"eq.{emp_id}"},
                payload={
                    "coverage_status": batch.coverage_status,
                    "last_checked_at": batch.finished_at,
                    "coverage_note": batch.coverage_note[:500],
                    "ats": batch.ats,
                },
                prefer="return=minimal",
            )
            return emp_id

        created = self._request(
            "POST",
            "employers",
            {"on_conflict": "slug"},
            payload={
                "name": batch.employer_name,
                "slug": batch.employer_slug,
                "sector": batch.sector,
                "career_url": batch.career_url,
                "ats": batch.ats,
                "coverage_status": batch.coverage_status,
                "last_checked_at": batch.finished_at,
                "coverage_note": batch.coverage_note[:500],
            },
            prefer="resolution=merge-duplicates,return=representation",
        )
        if not isinstance(created, list) or not created:
            raise RuntimeError(f"Failed to upsert employer {batch.employer_slug}")
        return str(created[0]["id"])

    def list_open_jobs(self, employer_id: str) -> list[dict[str, Any]]:
        rows = self._request(
            "GET",
            "jobs",
            {
                "select": "id,requisition_id,posted_date",
                "employer_id": f"eq.{employer_id}",
                "status": "eq.open",
            },
        )
        return rows if isinstance(rows, list) else []

    def upsert_jobs(self, employer_id: str, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        payload = [{**row, "employer_id": employer_id} for row in rows]
        self._request(
            "POST",
            "jobs",
            {"on_conflict": "employer_id,requisition_id"},
            payload=payload,
            prefer="resolution=merge-duplicates,return=minimal",
        )
        return len(payload)

    def close_jobs(self, job_ids: list[str]) -> int:
        closed = 0
        for job_id in job_ids:
            self._request(
                "PATCH",
                "jobs",
                {"id": f"eq.{job_id}"},
                payload={"status": "closed"},
                prefer="return=minimal",
            )
            closed += 1
        return closed

    def record_crawl_run(
        self, employer_id: str, batch: CrawlBatch, eligible_count: int
    ) -> None:
        self._request(
            "POST",
            "crawl_runs",
            {},
            payload={
                "employer_id": employer_id,
                "started_at": batch.started_at,
                "finished_at": batch.finished_at,
                "outcome": batch.crawl_outcome,
                "ads_checked": batch.ads_checked,
                "eligible_count": eligible_count,
                "detail": batch.coverage_note[:500],
            },
            prefer="return=minimal",
        )


def sync_sources(
    sources: list[dict[str, Any]],
    *,
    apply: bool = False,
    store: Optional[Any] = None,
    ats_discover: Callable[..., Any] = discover,
    workday_fetcher: Optional[Any] = None,
) -> dict[str, Any]:
    """Run crawl + optional Supabase sync across all configured sources."""
    if apply and store is None:
        store = SupabaseSyncStore()

    summaries: list[dict[str, Any]] = []
    for entry in sources:
        batch = crawl_source_entry(
            entry, ats_discover=ats_discover, workday_fetcher=workday_fetcher
        )
        eligible_count = sum(
            1
            for job in batch.jobs
            if job.employment_type == "full_time"
            and job.sponsorship_status in ELIGIBLE_SPONSORSHIP
        )

        if apply and store is not None:
            employer_id = store.ensure_employer(batch)
            existing_open = store.list_open_jobs(employer_id)
            upserts, to_close = compute_sync_plan(batch, existing_open)
            upserted_count = store.upsert_jobs(employer_id, upserts)
            closed_count = store.close_jobs(to_close)
            store.record_crawl_run(employer_id, batch, eligible_count)
        else:
            upserts, to_close = compute_sync_plan(batch, [])
            upserted_count = len(upserts)
            closed_count = len(to_close)

        summaries.append(
            {
                "employer_slug": batch.employer_slug,
                "ats": batch.ats,
                "coverage_status": batch.coverage_status,
                "crawl_outcome": batch.crawl_outcome,
                "ads_checked": batch.ads_checked,
                "us_jobs_normalized": len(batch.jobs),
                "verified_eligible_count": eligible_count,
                "jobs_upserted": upserted_count if apply else 0,
                "jobs_would_upsert": upserted_count,
                "jobs_closed": closed_count if apply else 0,
                "can_mark_missing_closed": batch.can_mark_missing_closed,
                "note": batch.coverage_note,
            }
        )

    return {
        "mode": "apply" if apply else "dry_run",
        "completed_at": _utc_now_iso(),
        "sources_processed": len(summaries),
        "results": summaries,
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sources",
        required=True,
        help="Path to JSON array of configured ATS/Workday sources",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write synced jobs, employer coverage, and crawl_runs to Supabase (default is dry-run)",
    )
    parser.add_argument(
        "--summary-out",
        default="",
        help="Optional path to write sanitized JSON run summary",
    )
    args = parser.parse_args(argv)

    raw_sources = json.loads(Path(args.sources).read_text(encoding="utf-8"))
    if not isinstance(raw_sources, list):
        raise ValueError("sources file must contain a JSON array")

    report = sync_sources(raw_sources, apply=args.apply)
    if args.summary_out:
        Path(args.summary_out).write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
