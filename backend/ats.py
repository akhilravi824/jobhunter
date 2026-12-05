"""Read-only adapters for explicitly configured employer-owned public boards."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from backend.sponsorship import classify

MAX_BYTES = 20 * 1024 * 1024

class BoardError(RuntimeError):
    pass

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, text):
        self.parts.append(text)
    def handle_starttag(self, tag, attrs):
        if tag in ("p", "div", "li", "br", "h1", "h2", "h3"):
            self.parts.append("\n")

def plain_html(value):
    p = TextParser()
    p.feed(str(value or ""))
    return " ".join("".join(p.parts).split())

def full_type(value):
    v = re.sub(r"[^a-z]", "", str(value or "").lower())
    return {"fulltime":"full_time","parttime":"part_time","contract":"contract",
            "temporary":"temporary","intern":"internship","internship":"internship"}.get(v,"unknown")

def https_url(value):
    p = urlsplit(str(value or ""))
    return bool(p.scheme == "https" and p.hostname and not p.username and not p.password)

def usa(country, location):
    # Prefer structured country. Ambiguous labels (e.g. Remote) stay unknown.
    if country:
        return str(country).strip().lower() in ("us","usa","united states","united states of america")
    return bool(re.search(r"\b(?:United States(?: of America)?|USA)\b|(?:^|[,\s(])U\.?S\.?(?:$|[,)\s])", location, re.I))

@dataclass(frozen=True)
class Source:
    employer_slug: str
    ats: str
    board: str
    # Must be explicitly reviewed as an employer-owned public board.
    def __post_init__(self):
        if self.ats not in ("greenhouse","ashby","lever","lever_eu"):
            raise ValueError("Unsupported ATS")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", self.board):
            raise ValueError("Invalid board token")
        if not re.fullmatch(r"[a-z0-9-]{1,120}", self.employer_slug):
            raise ValueError("Invalid employer slug")

@dataclass(frozen=True)
class Candidate:
    employer_slug: str
    ats: str
    requisition_id: str
    title: str
    location: str
    employment_type: str
    apply_url: str
    posted_date: str | None
    source_date: str | None
    source_date_kind: str | None
    us_location: bool
    sponsorship_status: str
    sponsorship_evidence: str | None
    checked_at: str
    # Feed is active, but application path and exact eligibility require review.
    def review_record(self):
        return {**asdict(self), "reviewed": False,
                "reviewed_posted_date": None, "review_note": ""}

def fetch_json(url):
    req = Request(url, headers={"Accept":"application/json",
                    "User-Agent":"JobHunter/0.1 (public job board reader)"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=30) as response:
                content = response.read(MAX_BYTES+1)
                if len(content) > MAX_BYTES:
                    raise BoardError("response exceeded configured size limit")
                return json.loads(content)
        except HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise BoardError(f"HTTP {e.code}; board not fully checked") from None
            delay = e.headers.get("Retry-After", "")
            # Stop rather than ignoring a long or unparseable server retry instruction.
            if delay and (not delay.isdigit() or int(delay) > 60):
                raise BoardError("server requested a later retry; board not fully checked") from None
            time.sleep(max(2**attempt, int(delay or 0)))
        except (OSError, ValueError):
            raise BoardError("network or JSON error; board not fully checked") from None
    raise BoardError("board fetch failed")

def _normalize(source, item, checked_at):
    if source.ats == "greenhouse":
        rid = item.get("id")
        title = item.get("title")
        location = (item.get("location") or {}).get("name") or ""
        text = plain_html(item.get("content"))
        url = item.get("absolute_url")
        typ = "unknown"
        for field in item.get("metadata") or []:
            if str(field.get("name","")).strip().lower() in ("employment type","employment_type","job type"):
                typ = full_type(field.get("value"))
        country = None
        date, kind = item.get("updated_at"), "updated_at"
    elif source.ats == "ashby":
        url = item.get("jobUrl")
        # Public board response may omit id; hosted path has stable posting UUID.
        rid = item.get("id") or (urlsplit(str(url)).path.rstrip("/").split("/")[-1] if url else None)
        title = item.get("title")
        location = item.get("location") or ""
        text = item.get("descriptionPlain") or plain_html(item.get("descriptionHtml"))
        typ = full_type(item.get("employmentType"))
        address = (item.get("address") or {})
        country = (address.get("postalAddress") or address).get("addressCountry")
        date, kind = item.get("publishedAt"), "last_published_at"
        if item.get("isListed") is False:
            return None
    else:
        rid, title = item.get("id"), item.get("text")
        categories = item.get("categories") or {}
        location = categories.get("location") or ""
        typ = full_type(categories.get("commitment"))
        url = item.get("hostedUrl")
        country = item.get("country")
        blocks = [item.get("descriptionPlain") or plain_html(item.get("description"))]
        for section in item.get("lists") or []:
            blocks.append(plain_html(section.get("content")))
        blocks.append(item.get("additionalPlain") or plain_html(item.get("additional")))
        text = "\n".join(blocks)
        date, kind = item.get("createdAt"), "created_at"
        if isinstance(date, (int,float)):
            try:
                date = datetime.fromtimestamp(date/1000, timezone.utc).isoformat()
            except (ValueError, OverflowError, OSError):
                date = None
    if not rid or not isinstance(title,str) or not title.strip() or not https_url(url):
        return None
    evidence = classify(text)
    return Candidate(source.employer_slug, source.ats, str(rid), title.strip(), str(location), typ,
                     url, None, str(date) if date else None, kind if date else None,
                     usa(country, str(location)), evidence.status, evidence.excerpt, checked_at)

def discover(source, get=fetch_json, max_pages=20):
    """Return candidates and explicit coverage. No closure inference."""
    if not 1 <= max_pages <= 100:
        raise ValueError("max_pages must be 1–100")
    rows, seen, pages, skipped, blocker = [], set(), 0, 0, None
    for page in range(max_pages):
        try:
            if source.ats == "greenhouse":
                data = get(f"https://boards-api.greenhouse.io/v1/boards/{source.board}/jobs?content=true")
                items = data["jobs"]
            elif source.ats == "ashby":
                data = get(f"https://api.ashbyhq.com/posting-api/job-board/{source.board}")
                items = data["jobs"]
            else:
                host = "api.eu.lever.co" if source.ats == "lever_eu" else "api.lever.co"
                items = get(f"https://{host}/v0/postings/{source.board}?mode=json&limit=100&skip={page*100}")
            if not isinstance(items,list):
                raise BoardError("unexpected board response")
            pages += 1
        except (BoardError, KeyError, TypeError, ValueError) as exc:
            blocker = str(exc) if isinstance(exc,BoardError) else "unexpected board response"
            break
        checked = datetime.now(timezone.utc).isoformat()
        new = 0
        for item in items:
            try:
                c = _normalize(source, item, checked)
            except (TypeError, AttributeError, ValueError):
                c = None
            if c is None:
                skipped += 1
                continue
            if c.requisition_id in seen:
                continue
            seen.add(c.requisition_id)
            rows.append(c)
            new += 1
        if source.ats in ("greenhouse","ashby") or len(items)<100:
            break
        if new == 0:
            blocker = "pagination repeated or no usable records"
            break
        if get is fetch_json:
            time.sleep(1)
    else:
        blocker = "configured page cap reached"
    status = "blocked" if not pages else "partial" if blocker or skipped else "reviewed"
    return rows, {"employer_slug":source.employer_slug,"ats":source.ats,
                  "coverage_status":status,"pages":pages,"normalized":len(rows),
                  "skipped":skipped,"blocker":blocker,
                  "scope":"public board feed only; individual application path not checked"}
