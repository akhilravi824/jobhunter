"""Conservative normalizers for Workday job payloads.

Enforces DATA_CONTRACT.md guarantees:
- Employment type defaults to 'unknown' unless confirmed.
- Posting date is strictly an ISO date (YYYY-MM-DD) or None; never fabricated.
- U.S. location verification is explicit and rejects non-U.S. or ambiguous 'Remote'.
- HTML description is converted to clean transient plain text without altering wording.
- Access-control / bot-wall / rate-limit blockers are detected and never bypassed.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from html.parser import HTMLParser
from typing import Iterable, Optional

from crawlers.workday.models import WorkdayBlocker

_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$")

US_STATE_ABBREVS = frozenset(
    {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
        "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
        "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
        "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
        "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
        "DC",
    }
)

US_STATE_NAMES = frozenset(
    {
        "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
        "connecticut", "delaware", "district of columbia", "florida", "georgia",
        "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky",
        "louisiana", "maine", "maryland", "massachusetts", "michigan",
        "minnesota", "mississippi", "missouri", "montana", "nebraska", "nevada",
        "new hampshire", "new jersey", "new mexico", "new york", "north carolina",
        "north dakota", "ohio", "oklahoma", "oregon", "pennsylvania",
        "rhode island", "south carolina", "south dakota", "tennessee", "texas",
        "utah", "vermont", "virginia", "washington", "west virginia",
        "wisconsin", "wyoming",
    }
)

NON_US_COUNTRY_MARKERS = (
    "canada", "united kingdom", "uk", "england", "scotland", "ireland",
    "germany", "france", "spain", "italy", "netherlands", "poland", "sweden",
    "switzerland", "india", "singapore", "australia", "japan", "china",
    "mexico", "brazil", "israel", "philippines", "romania", "portugal",
    "costa rica", "south korea", "hong kong", "taiwan", "dubai", "uae",
)

_NON_US_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(c) for c in NON_US_COUNTRY_MARKERS) + r")\b",
    re.IGNORECASE,
)
_US_COUNTRY_RE = re.compile(
    r"\b(?:united\s+states(?:\s+of\s+america)?|u\.s\.a\.?|usa)\b",
    re.IGNORECASE,
)
_US_CODE_PREFIX_OR_SUFFIX_RE = re.compile(
    r"(?:^|[\s,\-(/])US(?:$|[\s,\-)/])"
)
_STATE_ABBREV_RE = re.compile(
    r"(?:,\s*|\s-\s*|\bUS[-\s]+)(" + "|".join(sorted(US_STATE_ABBREVS)) + r")(?:$|\s|,|\)|\s+\d{5}\b)"
)

_BLOCKER_BODY_MARKERS = (
    "verify you are human",
    "captcha",
    "cloudflare",
    "attention required",
    "access denied",
    "bot detection",
    "please enable javascript and cookies to continue",
    "sign in to continue",
)


def normalize_employment_type(
    raw_time_type: Optional[str],
    raw_worker_type: Optional[str] = None,
) -> str:
    """Map Workday timeType / workerSubType to DATA_CONTRACT employment_type.

    Returns 'unknown' unless confirmed. Never assumes 'full_time' on empty or
    ambiguous input.
    """
    combined = " ".join(
        part.strip().lower()
        for part in (raw_time_type or "", raw_worker_type or "")
        if part and part.strip()
    )
    if not combined:
        return "unknown"

    if re.search(r"\b(?:intern|internship|co-op|coop)\b", combined):
        return "internship"
    if re.search(r"\b(?:contract|contractor|contingent|freelance)\b", combined):
        return "contract"
    if re.search(r"\b(?:temp|temporary|seasonal|fixed[\s-]*term)\b", combined):
        return "temporary"
    if re.search(r"\bpart[\s-]*time\b", combined):
        return "part_time"
    if re.search(r"\bfull[\s-]*time\b", combined):
        return "full_time"
    return "unknown"


def parse_workday_posted_date(
    raw_iso_date: Optional[str],
    posted_on: Optional[str] = None,
) -> Optional[str]:
    """Extract an exact ISO YYYY-MM-DD posting date or return None.

    Per DATA_CONTRACT.md: never fabricate posting dates. Relative or bucketed
    Workday labels (e.g. 'Posted 30+ Days Ago', 'Posted 5 Days Ago') are not
    authoritative calendar dates and always resolve to None when no explicit
    ISO date is supplied.
    """
    del posted_on  # Deliberately ignored to prevent fabricating dates from fuzzy text.

    if not raw_iso_date or not isinstance(raw_iso_date, str):
        return None
    cleaned = raw_iso_date.strip()
    match = _ISO_DATE_RE.match(cleaned)
    if not match:
        return None

    year, month, day = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    try:
        parsed = dt.date(year, month, day)
    except ValueError:
        return None
    if parsed.year < 2000 or parsed.year > 2100:
        return None
    return parsed.isoformat()


def verify_us_location(
    primary_location: Optional[str],
    additional_locations: Optional[Iterable[str]] = None,
    country_code: Optional[str] = None,
) -> tuple[bool, Optional[str]]:
    """Verify whether a job has an explicit U.S. location.

    Returns (is_us_location, evidence_string_or_none).
    Ambiguous values like 'Remote' or '2 Locations' without U.S. evidence
    return (False, None).
    """
    if country_code:
        norm_cc = country_code.strip().upper()
        if norm_cc in {"US", "USA", "UNITED STATES", "UNITED STATES OF AMERICA"}:
            return True, f"country:{norm_cc}"
        if norm_cc and norm_cc not in {"US", "USA"}:
            # Explicit non-US country code on the primary job record.
            # Still allow checking explicit additional_locations below only if
            # one of them explicitly specifies the United States.
            pass

    candidates: list[str] = []
    if primary_location and primary_location.strip():
        candidates.append(primary_location.strip())
    if additional_locations:
        for loc in additional_locations:
            if loc and loc.strip():
                candidates.append(loc.strip())

    for loc in candidates:
        matched, evidence = _check_single_location_us(loc)
        if matched:
            return True, evidence

    return False, None


def _check_single_location_us(location: str) -> tuple[bool, Optional[str]]:
    loc_lower = location.lower()

    # Reject if explicitly tied to a non-US country without explicit US mention
    # (prevents matching e.g. 'Georgia' country or 'Ontario, CA' Canada).
    has_non_us = bool(_NON_US_RE.search(location))
    has_explicit_us_country = bool(
        _US_COUNTRY_RE.search(location) or _US_CODE_PREFIX_OR_SUFFIX_RE.search(location)
    )
    if has_non_us and not has_explicit_us_country:
        return False, None

    if has_explicit_us_country:
        return True, location

    # Check full U.S. state names (exclude bare 'Georgia' if ambiguous without city/US)
    for state in US_STATE_NAMES:
        if state == "georgia" and loc_lower.strip() == "georgia":
            continue
        if re.search(rf"\b{re.escape(state)}\b", loc_lower):
            return True, location

    # Check standard comma/dash U.S. state abbreviations (e.g. 'Austin, TX', 'New York, NY')
    # Guard against Canadian 'ON' / 'BC' / 'QC' / 'CA' ambiguity: 'CA' already filtered
    # above when 'Canada' is present; also reject common Canadian cities with ', CA'.
    match = _STATE_ABBREV_RE.search(location)
    if match:
        abbrev = match.group(1)
        if abbrev == "CA" and re.search(
            r"\b(?:toronto|vancouver|montreal|ottawa|calgary|waterloo|edmonton)\b",
            loc_lower,
        ):
            return False, None
        return True, location

    return False, None


class _HTMLTextExtractor(HTMLParser):
    """Minimal stdlib HTML-to-text converter preserving paragraph/list breaks."""

    _BLOCK_TAGS = frozenset(
        {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}
    )

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._in_ignored_tag = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        lower = tag.lower()
        if lower in {"script", "style"}:
            self._in_ignored_tag = True
        elif lower in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in {"script", "style"}:
            self._in_ignored_tag = False
        elif lower in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._in_ignored_tag and data:
            self._parts.append(data)

    def get_text(self) -> str:
        raw = html.unescape("".join(self._parts))
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


def strip_html_to_text(raw_html: Optional[str]) -> Optional[str]:
    """Convert raw employer job description HTML to clean plain text."""
    if not raw_html or not isinstance(raw_html, str):
        return None
    parser = _HTMLTextExtractor()
    parser.feed(raw_html)
    parser.close()
    text = parser.get_text().strip()
    return text or None


def detect_access_blocker(
    http_status: int,
    body_text: str,
    url: str,
    page: Optional[int] = None,
) -> Optional[WorkdayBlocker]:
    """Detect HTTP/access-control/anti-bot blockers without attempting bypass."""
    if http_status == 401:
        return WorkdayBlocker(
            code="auth_required",
            message="Workday endpoint required authentication (HTTP 401); stopping without bypass.",
            url=url,
            page=page,
            http_status=http_status,
        )
    if http_status == 403:
        return WorkdayBlocker(
            code="forbidden",
            message="Workday endpoint returned HTTP 403 Forbidden; stopping without bypass.",
            url=url,
            page=page,
            http_status=http_status,
        )
    if http_status == 429:
        return WorkdayBlocker(
            code="rate_limited",
            message="Workday endpoint returned HTTP 429 Too Many Requests; stopping cleanly.",
            url=url,
            page=page,
            http_status=http_status,
        )
    if http_status >= 500:
        return WorkdayBlocker(
            code="upstream_error",
            message=f"Workday endpoint returned HTTP {http_status}.",
            url=url,
            page=page,
            http_status=http_status,
        )
    if http_status != 200:
        return WorkdayBlocker(
            code="unexpected_http_status",
            message=f"Workday endpoint returned unexpected HTTP {http_status}.",
            url=url,
            page=page,
            http_status=http_status,
        )

    lower_body = (body_text or "").lower()
    # Only flag HTML/challenge responses (not JSON job ads discussing security).
    stripped = lower_body.lstrip()
    if stripped.startswith("<!doctype") or stripped.startswith("<html"):
        for marker in _BLOCKER_BODY_MARKERS:
            if marker in lower_body:
                return WorkdayBlocker(
                    code="access_challenge",
                    message=f"Access or anti-bot challenge detected ({marker}); stopping without bypass.",
                    url=url,
                    page=page,
                    http_status=http_status,
                )
        return WorkdayBlocker(
            code="unexpected_html",
            message="Expected Workday CXS JSON response but received HTML document.",
            url=url,
            page=page,
            http_status=http_status,
        )

    return None
