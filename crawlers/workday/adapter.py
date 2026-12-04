"""Workday CXS crawler adapter.

Implements the Workday adapter contract in docs/DATA_CONTRACT.md:
- Uses explicit configured tenant URLs (WorkdayTenantConfig); no blind guessing.
- Never bypasses access controls, auth walls, CAPTCHAs, or rate limits.
- Returns normalized WorkdayJobRecord items with transient original ad text for
  downstream backend classification; never persists full descriptions by default
  and never writes directly to Supabase.
- Sets verified_at only when the employer source detail read actually succeeds.
- Tracks pages_checked, ads_checked, counts, and blockers.
- Sets can_mark_missing_closed=False on any partial, blocked, truncated, or
  failed crawl so stale/partial crawls never close live jobs.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Optional

from crawlers.workday.config import WorkdayTenantConfig
from crawlers.workday.models import (
    WorkdayBlocker,
    WorkdayCrawlResult,
    WorkdayJobRecord,
)
from crawlers.workday.normalizers import (
    detect_access_blocker,
    normalize_employment_type,
    parse_workday_posted_date,
    strip_html_to_text,
    verify_us_location,
)


@dataclass(frozen=True)
class HttpResponse:
    """Minimal HTTP response abstraction for offline fixture testing."""

    status: int
    body: str
    headers: dict[str, str]


HttpFetcher = Callable[
    [str, str, Optional[dict[str, Any]], dict[str, str], float],
    HttpResponse,
]


def default_http_fetcher(
    method: str,
    url: str,
    json_body: Optional[dict[str, Any]],
    headers: dict[str, str],
    timeout_seconds: float,
) -> HttpResponse:
    """Standard-library HTTP fetcher for server-side execution."""
    data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
    req = urllib.request.Request(url=url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return HttpResponse(
                status=int(resp.status),
                body=raw,
                headers={k.lower(): v for k, v in resp.headers.items()},
            )
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return HttpResponse(
            status=int(exc.code),
            body=body,
            headers={k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])},
        )


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


class WorkdayAdapter:
    """Stateless adapter for a single explicitly configured Workday tenant."""

    def __init__(
        self,
        config: WorkdayTenantConfig,
        fetcher: Optional[HttpFetcher] = None,
        clock: Optional[Callable[[], str]] = None,
    ) -> None:
        self.config = config
        self._fetcher = fetcher or default_http_fetcher
        self._clock = clock or _utc_now_iso

    def _headers(self, accept_json: bool = True) -> dict[str, str]:
        headers = {
            "User-Agent": self.config.user_agent,
            "Accept": "application/json" if accept_json else "*/*",
        }
        if accept_json:
            headers["Content-Type"] = "application/json"
        return headers

    def crawl(self, search_text: str = "") -> WorkdayCrawlResult:
        """Crawl configured Workday listing and detail endpoints."""
        started_at = self._clock()
        blockers: list[WorkdayBlocker] = []
        records: list[WorkdayJobRecord] = []
        seen_keys: set[tuple[str, str]] = set()

        pages_checked = 0
        ads_checked = 0
        total_reported: Optional[int] = None
        reached_end = False
        had_blocking_access_issue = False
        had_non_blocking_error = False

        for page_index in range(self.config.max_pages):
            offset = page_index * self.config.page_size
            payload = {
                "appliedFacets": {},
                "limit": self.config.page_size,
                "offset": offset,
                "searchText": search_text,
            }
            list_url = self.config.jobs_api_url

            try:
                list_resp = self._fetcher(
                    "POST",
                    list_url,
                    payload,
                    self._headers(accept_json=True),
                    self.config.timeout_seconds,
                )
            except Exception as exc:  # noqa: BLE001
                blockers.append(
                    WorkdayBlocker(
                        code="network_error",
                        message=f"Network error requesting Workday listings: {exc}",
                        url=list_url,
                        page=page_index + 1,
                    )
                )
                had_non_blocking_error = True
                break

            pages_checked += 1
            blocker = detect_access_blocker(
                list_resp.status, list_resp.body, url=list_url, page=page_index + 1
            )
            if blocker is not None:
                blockers.append(blocker)
                if blocker.code in {
                    "auth_required",
                    "forbidden",
                    "rate_limited",
                    "access_challenge",
                }:
                    had_blocking_access_issue = True
                else:
                    had_non_blocking_error = True
                break

            try:
                list_data = json.loads(list_resp.body)
            except json.JSONDecodeError as exc:
                blockers.append(
                    WorkdayBlocker(
                        code="invalid_json",
                        message=f"Invalid JSON in Workday listing response: {exc}",
                        url=list_url,
                        page=page_index + 1,
                        http_status=list_resp.status,
                    )
                )
                had_non_blocking_error = True
                break

            if not isinstance(list_data, dict):
                blockers.append(
                    WorkdayBlocker(
                        code="invalid_payload",
                        message="Workday listing response was not a JSON object.",
                        url=list_url,
                        page=page_index + 1,
                        http_status=list_resp.status,
                    )
                )
                had_non_blocking_error = True
                break

            if total_reported is None and isinstance(list_data.get("total"), int):
                total_reported = list_data["total"]

            postings = list_data.get("jobPostings")
            if not isinstance(postings, list):
                blockers.append(
                    WorkdayBlocker(
                        code="missing_job_postings",
                        message="Workday listing payload missing jobPostings list.",
                        url=list_url,
                        page=page_index + 1,
                        http_status=list_resp.status,
                    )
                )
                had_non_blocking_error = True
                break

            if not postings:
                reached_end = True
                break

            stop_crawl = False
            for posting in postings:
                if not isinstance(posting, dict):
                    continue
                ads_checked += 1
                record, detail_blocker, is_access_block = self._fetch_and_normalize_detail(
                    posting, page_number=page_index + 1
                )
                if detail_blocker is not None:
                    blockers.append(detail_blocker)
                    if is_access_block:
                        had_blocking_access_issue = True
                        stop_crawl = True
                        break
                    had_non_blocking_error = True
                    continue

                if record is not None:
                    dedupe_key = (record.requisition_id, record.apply_url)
                    if dedupe_key not in seen_keys:
                        seen_keys.add(dedupe_key)
                        records.append(record)

            if stop_crawl:
                break

            if total_reported is not None and (offset + len(postings)) >= total_reported:
                reached_end = True
                break
            if len(postings) < self.config.page_size:
                reached_end = True
                break

        finished_at = self._clock()

        if not reached_end and not blockers:
            blockers.append(
                WorkdayBlocker(
                    code="max_pages_reached",
                    message=(
                        f"Reached configured max_pages ({self.config.max_pages}) "
                        "before exhausting listings; treating crawl as partial."
                    ),
                    url=self.config.jobs_api_url,
                    page=pages_checked,
                )
            )

        if had_blocking_access_issue:
            outcome = "blocked" if not records else "partial"
        elif blockers:
            outcome = "partial" if records else "error"
        else:
            outcome = "success"

        can_mark_missing_closed = (
            outcome == "success"
            and reached_end
            and len(blockers) == 0
            and not had_blocking_access_issue
            and not had_non_blocking_error
        )

        return WorkdayCrawlResult(
            employer_slug=self.config.employer_slug,
            outcome=outcome,
            pages_checked=pages_checked,
            ads_checked=ads_checked,
            records=tuple(records),
            blockers=tuple(blockers),
            can_mark_missing_closed=can_mark_missing_closed,
            started_at=started_at,
            finished_at=finished_at,
            total_reported=total_reported,
        )

    def _fetch_and_normalize_detail(
        self,
        posting: dict[str, Any],
        page_number: int,
    ) -> tuple[Optional[WorkdayJobRecord], Optional[WorkdayBlocker], bool]:
        external_path = posting.get("externalPath")
        if not isinstance(external_path, str) or not external_path.strip():
            return (
                None,
                WorkdayBlocker(
                    code="missing_external_path",
                    message="Skipping Workday posting missing externalPath.",
                    url=self.config.jobs_api_url,
                    page=page_number,
                ),
                False,
            )

        try:
            detail_url = self.config.detail_api_url(external_path)
            apply_url = self.config.apply_url_for(external_path)
        except ValueError as exc:
            return (
                None,
                WorkdayBlocker(
                    code="unsafe_external_path",
                    message=str(exc),
                    url=self.config.jobs_api_url,
                    page=page_number,
                ),
                False,
            )

        try:
            detail_resp = self._fetcher(
                "GET",
                detail_url,
                None,
                self._headers(accept_json=True),
                self.config.timeout_seconds,
            )
        except Exception as exc:  # noqa: BLE001
            return (
                None,
                WorkdayBlocker(
                    code="detail_network_error",
                    message=f"Network error reading Workday job detail: {exc}",
                    url=detail_url,
                    page=page_number,
                ),
                False,
            )

        blocker = detect_access_blocker(
            detail_resp.status, detail_resp.body, url=detail_url, page=page_number
        )
        if blocker is not None:
            is_access_block = blocker.code in {
                "auth_required",
                "forbidden",
                "rate_limited",
                "access_challenge",
            }
            return None, blocker, is_access_block

        try:
            detail_data = json.loads(detail_resp.body)
        except json.JSONDecodeError as exc:
            return (
                None,
                WorkdayBlocker(
                    code="detail_invalid_json",
                    message=f"Invalid JSON in Workday detail response: {exc}",
                    url=detail_url,
                    page=page_number,
                    http_status=detail_resp.status,
                ),
                False,
            )

        info = detail_data.get("jobPostingInfo") if isinstance(detail_data, dict) else None
        if not isinstance(info, dict):
            return (
                None,
                WorkdayBlocker(
                    code="missing_job_posting_info",
                    message="Workday detail payload missing jobPostingInfo object.",
                    url=detail_url,
                    page=page_number,
                    http_status=detail_resp.status,
                ),
                False,
            )

        # Only record verified_at after the employer source detail read succeeded.
        verified_at = self._clock()

        requisition_id = _extract_requisition_id(info, posting)
        title = _first_non_empty(info.get("title"), posting.get("title"))
        primary_location = _first_non_empty(
            info.get("location"), posting.get("locationsText"), "Location not listed"
        )
        if not requisition_id or not title:
            return (
                None,
                WorkdayBlocker(
                    code="incomplete_record",
                    message="Workday detail missing required requisition_id or title.",
                    url=detail_url,
                    page=page_number,
                ),
                False,
            )

        additional_locations = info.get("additionalLocations")
        if not isinstance(additional_locations, list):
            additional_locations = []
        additional_location_strs = [
            str(item) for item in additional_locations if isinstance(item, str)
        ]

        country_obj = info.get("country")
        country_code = None
        if isinstance(country_obj, dict):
            country_code = _first_non_empty(
                country_obj.get("alpha2Code"),
                country_obj.get("alpha3Code"),
                country_obj.get("descriptor"),
            )
        elif isinstance(country_obj, str):
            country_code = country_obj

        is_us_location, us_evidence = verify_us_location(
            primary_location=primary_location,
            additional_locations=additional_location_strs,
            country_code=country_code,
        )

        employment_type = normalize_employment_type(
            raw_time_type=info.get("timeType"),
            raw_worker_type=info.get("workerSubType"),
        )

        # Never fabricate a posted_date from relative strings like 'Posted 30+ Days Ago'.
        raw_date = _first_non_empty(info.get("startDate"), info.get("postedDate"))
        posted_date = parse_workday_posted_date(
            raw_iso_date=raw_date,
            posted_on=_first_non_empty(info.get("postedOn"), posting.get("postedOn")),
        )

        # Canonical externalUrl if https://, else constructed tenant apply_url.
        external_url = info.get("externalUrl")
        final_apply_url = (
            external_url.strip()
            if isinstance(external_url, str) and external_url.strip().startswith("https://")
            else apply_url
        )

        # Keep full employer description text strictly transient for backend classify().
        description_text = strip_html_to_text(info.get("jobDescription"))

        record = WorkdayJobRecord(
            employer_slug=self.config.employer_slug,
            requisition_id=requisition_id,
            title=title,
            location=primary_location,
            employment_type=employment_type,
            apply_url=final_apply_url,
            posted_date=posted_date,
            verified_at=verified_at,
            is_us_location=is_us_location,
            us_location_evidence=us_evidence,
            transient_source_text=description_text,
        )
        return record, None, False


def _first_non_empty(*values: Any) -> Optional[str]:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _extract_requisition_id(
    info: dict[str, Any], posting: dict[str, Any]
) -> Optional[str]:
    direct = _first_non_empty(info.get("jobReqId"), info.get("id"))
    if direct:
        return direct
    bullet_fields = posting.get("bulletFields")
    if isinstance(bullet_fields, list):
        for item in bullet_fields:
            if isinstance(item, str) and item.strip():
                return item.strip()
    return None
