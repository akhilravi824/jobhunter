import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from backend.registry import read_registry
from backend.matching import rank_jobs

class RegistryTests(unittest.TestCase):
    def test_import_no_coverage_overwrite(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"registry.csv"
            p.write_text("Rank,Company,Sector\n1,Example Bank,Financials\n",encoding="utf-8")
            rows=read_registry(p,2024)
            self.assertEqual(rows[0]["slug"],"example-bank")
            self.assertEqual(rows[0]["fortune_year"],2024)
            self.assertNotIn("coverage_status",rows[0])
    def test_duplicate(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"registry.csv"
            p.write_text("Rank,Company,Sector\n1,Example Bank,Financials\n2,Example Bank,Financials\n",encoding="utf-8")
            with self.assertRaises(ValueError):read_registry(p,2024)

class MatchingTests(unittest.TestCase):
    def test_actual_dates_and_visa(self):
        base={"title":"Senior Business Systems Analyst","location":"Nashville, US",
              "status":"open","employment_type":"full_time","verified_at":"2026-12-03",
              "sponsorship_status":"offered"}
        jobs=[{**base,"id":"unknown","posted_date":None,"first_seen_at":"2026-12-03"},
              {**base,"id":"old","posted_date":"2026-11-01"},
              {**base,"id":"recent","posted_date":"2026-12-02"},
              {**base,"id":"denied","sponsorship_status":"denied","posted_date":"2026-12-03"}]
        r=rank_jobs(jobs,{"target_roles":["Business Systems Analyst"],"preferred_locations":["Nashville"]},date(2026,12,3))
        self.assertEqual([x["job"]["id"] for x in r],["recent","old","unknown"])
        self.assertFalse(r[-1]["recent"])

if __name__=="__main__":
    unittest.main()
