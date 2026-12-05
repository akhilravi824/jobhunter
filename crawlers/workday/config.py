"""Explicit tenant configuration for the Workday crawler adapter.

Per DATA_CONTRACT.md:
- Use explicit configured tenant URLs; never guess tenant/site paths.
- Never attempt access-control or authentication bypass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclass(frozen=True)
class WorkdayTenantConfig:
    """Explicit configuration for a single employer Workday careers site."""

    employer_slug: str
    tenant_base_url: str
    tenant_id: str
    site_id: str
    page_size: int = 20
    max_pages: int = 25
    timeout_seconds: float = 15.0
    user_agent: str = "JobHunterBot/0.1 (+https://github.com/akhilravi824/jobhunter)"

    def __post_init__(self) -> None:
        if not self.employer_slug or not _SLUG_RE.match(self.employer_slug):
            raise ValueError(
                "employer_slug must be a non-empty lowercase kebab-case slug"
            )

        parsed = urlparse(self.tenant_base_url)
        if parsed.scheme != "https":
            raise ValueError("tenant_base_url must use https://")
        if not parsed.netloc or parsed.username or parsed.password:
            raise ValueError(
                "tenant_base_url must specify a clean host without credentials"
            )
        if parsed.query or parsed.fragment:
            raise ValueError(
                "tenant_base_url must not contain query parameters or fragments"
            )

        if not self.tenant_id or not _SAFE_SEGMENT_RE.match(self.tenant_id):
            raise ValueError("tenant_id must be explicitly configured and URL-safe")
        if not self.site_id or not _SAFE_SEGMENT_RE.match(self.site_id):
            raise ValueError("site_id must be explicitly configured and URL-safe")

        if not (1 <= self.page_size <= 50):
            raise ValueError("page_size must be between 1 and 50")
        if not (1 <= self.max_pages <= 500):
            raise ValueError("max_pages must be between 1 and 500")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

    @property
    def normalized_base_url(self) -> str:
        return self.tenant_base_url.rstrip("/")

    @property
    def jobs_api_url(self) -> str:
        return (
            f"{self.normalized_base_url}/wday/cxs/"
            f"{self.tenant_id}/{self.site_id}/jobs"
        )

    def detail_api_url(self, external_path: str) -> str:
        clean_path = _validate_external_path(external_path)
        return (
            f"{self.normalized_base_url}/wday/cxs/"
            f"{self.tenant_id}/{self.site_id}{clean_path}"
        )

    def apply_url_for(self, external_path: str) -> str:
        clean_path = _validate_external_path(external_path)
        return f"{self.normalized_base_url}/{self.site_id}{clean_path}"


def _validate_external_path(external_path: str) -> str:
    if not external_path or not isinstance(external_path, str):
        raise ValueError("external_path must be a non-empty string")
    path = external_path.strip()
    if not path.startswith("/"):
        path = f"/{path}"
    if ".." in path or "://" in path:
        raise ValueError(f"Unsafe external_path rejected: {external_path!r}")
    return path
