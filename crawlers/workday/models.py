"""Data models for normalized Workday crawler output.

Per DATA_CONTRACT.md:
- Normalized records carry employer_slug, requisition_id, title, location,
  employment_type, apply_url, posted_date (ISO YYYY-MM-DD or None),
  verified_at (only for successful source reads), and transient_source_text.
- Full employer description text is kept transient for classification and is
  NOT persisted by default (excluded from to_persisted_dict()).
- Blockers, pages checked, and counts are captured on WorkdayCrawlResult, and
  can_mark_missing_closed is strictly False after any partial/blocked/error run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

VALID_EMPLOYMENT_TYPES = frozenset(
    {"full_time", "part_time", "contract", "temporary", "internship", "unknown"}
)
VALID_OUTCOMES = frozenset({"success", "partial", "blocked", "error"})


@dataclass(frozen=True)
class WorkdayBlocker:
    """Sanitized blocker or failure captured during a Workday crawl."""

    code: str
    message: str
    url: str
    page: Optional[int] = None
    http_status: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "url": self.url,
            "page": self.page,
            "http_status": self.http_status,
        }


@dataclass(frozen=True)
class WorkdayJobRecord:
    """Normalized Workday job record returned to the backend ingestion pipeline."""

    employer_slug: str
    requisition_id: str
    title: str
    location: str
    employment_type: str
    apply_url: str
    posted_date: Optional[str]
    verified_at: Optional[str]
    is_us_location: bool
    us_location_evidence: Optional[str] = None
    transient_source_text: Optional[str] = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.employment_type not in VALID_EMPLOYMENT_TYPES:
            raise ValueError(f"Invalid employment_type: {self.employment_type!r}")
        if not self.apply_url.startswith("https://"):
            raise ValueError("apply_url must use https://")

    def to_persisted_dict(self) -> dict[str, Any]:
        """Return safe contract fields for persistence (excludes full description)."""
        return {
            "employer_slug": self.employer_slug,
            "requisition_id": self.requisition_id,
            "title": self.title,
            "location": self.location,
            "employment_type": self.employment_type,
            "apply_url": self.apply_url,
            "posted_date": self.posted_date,
            "verified_at": self.verified_at,
            "is_us_location": self.is_us_location,
            "us_location_evidence": self.us_location_evidence,
        }

    def to_classification_payload(self) -> dict[str, Any]:
        """Return persisted metadata plus transient original ad text for backend classify()."""
        payload = self.to_persisted_dict()
        payload["transient_source_text"] = self.transient_source_text
        return payload


@dataclass(frozen=True)
class WorkdayCrawlResult:
    """Aggregate result of crawling a single configured Workday tenant."""

    employer_slug: str
    outcome: str
    pages_checked: int
    ads_checked: int
    records: tuple[WorkdayJobRecord, ...]
    blockers: tuple[WorkdayBlocker, ...]
    can_mark_missing_closed: bool
    started_at: str
    finished_at: str
    total_reported: Optional[int] = None

    def __post_init__(self) -> None:
        if self.outcome not in VALID_OUTCOMES:
            raise ValueError(f"Invalid crawl outcome: {self.outcome!r}")
        if self.can_mark_missing_closed and (
            self.outcome != "success" or len(self.blockers) > 0
        ):
            raise ValueError(
                "can_mark_missing_closed must be False unless crawl succeeded with zero blockers"
            )

    @property
    def records_count(self) -> int:
        return len(self.records)

    @property
    def us_verified_count(self) -> int:
        return sum(1 for r in self.records if r.is_us_location)

    def to_summary_dict(self) -> dict[str, Any]:
        """Return sanitized run summary (never includes full descriptions or secrets)."""
        return {
            "employer_slug": self.employer_slug,
            "outcome": self.outcome,
            "pages_checked": self.pages_checked,
            "ads_checked": self.ads_checked,
            "records_count": self.records_count,
            "us_verified_count": self.us_verified_count,
            "total_reported": self.total_reported,
            "can_mark_missing_closed": self.can_mark_missing_closed,
            "blockers": [b.to_dict() for b in self.blockers],
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }
