"""CLI: stage public ATS candidates for manual eligibility review."""
import argparse
import json
import os
from pathlib import Path
from backend.ats import Source, discover

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sources", required=True, help="JSON array of verified Source configurations")
    p.add_argument("--output", required=True, help="New local review JSON file; never commit it")
    p.add_argument("--max-pages", type=int, default=20)
    args = p.parse_args()
    configs = json.loads(Path(args.sources).read_text())
    if not isinstance(configs,list) or not 1 <= len(configs) <= 100:
        p.error("Supply 1–100 explicitly verified sources")
    all_rows, coverage = [], []
    for entry in configs:
        source = Source(**entry)
        rows, report = discover(source, max_pages=args.max_pages)
        all_rows.extend(c.review_record() for c in rows)
        coverage.append(report)
        print(json.dumps(report))
    fd = os.open(args.output, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump({"candidates":all_rows,"coverage":coverage},f,indent=2)
    print(f"Staged {len(all_rows)} candidates. No jobs published.")

if __name__ == "__main__":
    main()
