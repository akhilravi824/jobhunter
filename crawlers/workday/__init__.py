"""Workday crawler adapter package for JobHunter."""

from crawlers.workday.adapter import HttpResponse, WorkdayAdapter, default_http_fetcher
from crawlers.workday.config import WorkdayTenantConfig
from crawlers.workday.models import WorkdayBlocker, WorkdayCrawlResult, WorkdayJobRecord
from crawlers.workday.normalizers import (
    detect_access_blocker,
    normalize_employment_type,
    parse_workday_posted_date,
    strip_html_to_text,
    verify_us_location,
)

__all__ = [
    "HttpResponse",
    "WorkdayAdapter",
    "WorkdayBlocker",
    "WorkdayCrawlResult",
    "WorkdayJobRecord",
    "WorkdayTenantConfig",
    "default_http_fetcher",
    "detect_access_blocker",
    "normalize_employment_type",
    "parse_workday_posted_date",
    "strip_html_to_text",
    "verify_us_location",
]
