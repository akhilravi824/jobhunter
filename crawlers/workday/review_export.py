"""Export WorkdayCrawlResult into the local review.json format for backend/publish.py.

Follows docs/DATA_CONTRACT.md and docs/BACKEND_RUNBOOK.md:
- Classifies each record's transient_source_text via backend.sponsorship.classify().
- Never writes full employer descriptions into review.json.
- Always marks reviewed=False and reviewed_posted_date=None so a human reviewer
  must confirm eligibility, active apply URL, and posting date before publish.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any, Iterable

from backend.sponsorship import classify
from crawlers.workday.adapter import WorkdayAdapter
from crawlers.workday.config import WorkdayTenantConfig
from crawlers.workday.models import WorkdayCrawlResult, WorkdayJobRecord


def build_review_candidate(record: WorkdayJobRecord) -> dict[str, Any]:
    """Build a single review.json candidate compatible with backend.publish.row_for_publish."""
    evidence = classify(record.transient_source_text or "")
    return {
        "employer_slug": record.employer_slug,
        "ats": "workday",
        "requisition_id": record.requisition_id,
        "title": record.title,
        "location": record.location,
        "us_location": record.is_us_location,
        "us_location_evidence": record.us_location_evidence,
        "employment_type": record.employment_type,
        "apply_url": record.apply_url,
        "source_posted_date": record.posted_date,
        "reviewed_posted_date": None,
        "sponsorship_status": evidence.status,
        "sponsorship_evidence": evidence.excerpt,
        "checked_at": record.verified_at,
        "reviewed": False,
        "review_note": "",
    }


def build_review_bundle(results: Iterable[WorkdayCrawlResult]) -> dict[str, Any]:
    """Convert one or more WorkdayCrawlResult runs into a review.json bundle."""
    runs: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []

    for result in results:
        runs.append(result.to_summary_dict())
        for record in result.records:
            candidates.append(build_review_candidate(record))

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
        "note": (
            "Local review artifact only; do not commit. Confirm US location, "
            "full-time regular status, active apply URL, exact sponsorship "
            "excerpt, and posting date before setting reviewed=true."
        ),
        "runs": runs,
        "candidates": candidates,
    }


def load_tenant_configs(sources_path: Path) -> list[WorkdayTenantConfig]:
    """Load explicit Workday tenant configs from a local JSON file."""
    raw = json.loads(sources_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Workday sources file must contain a JSON array")
    configs: list[WorkdayTenantConfig] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each Workday source entry must be a JSON object")
        configs.append(
            WorkdayTenantConfig(
                employer_slug=str(item["employer_slug"]),
                tenant_base_url=str(item["tenant_base_url"]),
                tenant_id=str(item["tenant_id"]),
                site_id=str(item["site_id"]),
                page_size=int(item.get("page_size", 20)),
                max_pages=int(item.get("max_pages", 25)),
                timeout_seconds=float(item.get("timeout_seconds", 15.0)),
            )
        )
    return configs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sources",
        required=True,
        help="Path to local JSON array of explicit WorkdayTenantConfig objects",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Destination path for local review.json (do not commit)",
    )
    args = parser.parse_args(argv)

    configs = load_tenant_configs(Path(args.sources))
    results = [WorkdayAdapter(cfg).crawl() for cfg in configs]
    bundle = build_review_bundle(results)

    out_path = Path(args.output)
    out_path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {len(bundle['candidates'])} Workday candidates across "
        f"{len(bundle['runs'])} tenant(s) to {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
