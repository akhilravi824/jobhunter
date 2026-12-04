"""Publish explicitly reviewed positive candidates through server-only Supabase REST."""
import argparse
from datetime import date, datetime, timezone, timedelta
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from backend.ats import https_url

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

POSITIVE = {"offered","conditional","transfer_only"}

def row_for_publish(c, employer_id):
    if c.get("reviewed") is not True:
        raise ValueError("human review required")
    if c.get("us_location") is not True or c.get("employment_type") != "full_time":
        raise ValueError("US full-time eligibility not established")
    if c.get("sponsorship_status") not in POSITIVE or not str(c.get("sponsorship_evidence") or "").strip():
        raise ValueError("positive sponsorship evidence required")
    if not str(c.get("review_note") or "").strip():
        raise ValueError("review note required: active source/apply path and evidence")
    if not https_url(c.get("apply_url")):
        raise ValueError("valid direct HTTPS URL required")
    checked = datetime.fromisoformat(c["checked_at"].replace("Z","+00:00"))
    now = datetime.now(timezone.utc)
    if checked.tzinfo is None or not now-timedelta(days=2) <= checked <= now+timedelta(minutes=5):
        raise ValueError("stale or invalid verification timestamp; recrawl")
    posted = c.get("reviewed_posted_date")
    if posted is not None and (date.fromisoformat(posted) > now.date()):
        raise ValueError("future posting date")
    return {"employer_id":employer_id,"requisition_id":str(c["requisition_id"]),
            "title":c["title"],"location":c["location"],"employment_type":"full_time",
            "apply_url":c["apply_url"],"posted_date":posted,
            "sponsorship_status":c["sponsorship_status"],
            "sponsorship_evidence":c["sponsorship_evidence"],"status":"open",
            "verified_at":checked.isoformat()}

class Store:
    def __init__(self):
        self.url = os.environ.get("SUPABASE_URL","").rstrip("/")
        self.key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
        # Prevent sending the service credential to an arbitrary configured host.
        if self.url != "https://uyxwccvsmontecbuklau.supabase.co" or not self.key:
            raise RuntimeError("Expected JobHunter project URL and server-only service role key")
    def request(self, table, query, payload=None):
        headers = {"apikey":self.key,"Authorization":"Bearer "+self.key,
                   "Content-Type":"application/json"}
        if payload is not None:
            headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
        req = Request(self.url+"/rest/v1/"+table+"?"+urlencode(query),
                      data=json.dumps(payload).encode() if payload is not None else None,
                      headers=headers, method="POST" if payload is not None else "GET")
        try:
            with build_opener(NoRedirect()).open(req,timeout=30) as res:
                raw = res.read()
                return json.loads(raw) if raw else None
        except HTTPError as e:
            raise RuntimeError(f"Supabase {table} HTTP {e.code}; stopped") from None
    def employer_id(self, slug):
        rows = self.request("employers",{"select":"id","slug":"eq."+slug})
        if not isinstance(rows,list) or len(rows)!=1:
            raise ValueError("employer slug missing or ambiguous: "+slug)
        return rows[0]["id"]
    def upsert(self, row):
        # A single controlled publisher is assumed. Preserve an existing verified
        # date if this review cannot confirm one. Do not alter first_seen_at.
        lookup = {"select":"posted_date,title,sponsorship_status,verified_at",
                  "employer_id":"eq."+row["employer_id"],
                  "requisition_id":"eq."+row["requisition_id"]}
        old = self.request("jobs",lookup)
        if old and row["posted_date"] is None:
            row = {**row,"posted_date":old[0]["posted_date"]}
        self.request("jobs",{"on_conflict":"employer_id,requisition_id"},row)
        saved = self.request("jobs",lookup)
        if len(saved or []) != 1 or any(saved[0].get(k) != row[k]
               for k in ("posted_date","title","sponsorship_status")):
            raise RuntimeError("Upsert readback did not match; inspect database")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("review_file")
    p.add_argument("--apply",action="store_true",help="Actually publish; default validates only")
    args = p.parse_args()
    candidates = json.loads(Path(args.review_file).read_text())["candidates"]
    approved = [c for c in candidates if c.get("reviewed") is True]
    # Validate entire batch before any writes. No secret required for dry run.
    for c in approved:
        row_for_publish(c,"dry-run")
    print(f"{len(approved)} reviewed eligible candidates; {len(candidates)-len(approved)} not approved")
    if not args.apply:
        print("Dry run only. No writes.")
        return
    store = Store()
    ids = {slug:store.employer_id(slug) for slug in sorted({c["employer_slug"] for c in approved})}
    count = 0
    try:
        for c in approved:
            store.upsert(row_for_publish(c,ids[c["employer_slug"]]))
            count += 1
    finally:
        print(f"Verified upserts: {count}/{len(approved)}; verify rows in database")

if __name__ == "__main__":
    main()
