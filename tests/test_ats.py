import unittest
from datetime import datetime, timezone
from backend.ats import Source, discover, BoardError
from backend.publish import row_for_publish

class ATSTests(unittest.TestCase):
    def test_ashby(self):
        src = Source("example","ashby","example")
        def get(url):
            self.assertIn("api.ashbyhq.com",url)
            return {"jobs":[{"id":"abc","title":"Analyst","location":"US",
               "address":{"postalAddress":{"addressCountry":"US"}},
               "employmentType":"FullTime","jobUrl":"https://jobs.ashbyhq.com/example/abc",
               "descriptionPlain":"Visa sponsorship is available for this position.",
               "publishedAt":"2026-12-02T00:00:00Z"}]}
        jobs, report = discover(src,get)
        self.assertEqual(report["coverage_status"],"reviewed")
        j=jobs[0]
        self.assertEqual(j.sponsorship_status,"offered")
        self.assertTrue(j.us_location)
        self.assertIsNone(j.posted_date)
        self.assertEqual(j.source_date_kind,"last_published_at")
        self.assertFalse(j.review_record()["reviewed"])
    def test_greenhouse_unknown_type_and_date(self):
        src=Source("example","greenhouse","example")
        jobs,_=discover(src,lambda u:{"jobs":[{"id":123,"title":"Analyst",
             "location":{"name":"Remote"},"absolute_url":"https://job-boards.greenhouse.io/example/jobs/123",
             "updated_at":"2026-12-03T01:00:00Z","content":"<p>No visa sponsorship.</p>"}]})
        self.assertEqual(jobs[0].employment_type,"unknown")
        self.assertEqual(jobs[0].sponsorship_status,"denied")
        self.assertFalse(jobs[0].us_location)
        self.assertIsNone(jobs[0].posted_date)
    def test_lever_pages_partial(self):
        src=Source("example","lever","example")
        page=[{"id":str(i+1),"text":"Engineer","categories":{"commitment":"Full-time","location":"US"},
               "country":"US","hostedUrl":"https://jobs.lever.co/example/"+str(i+1)} for i in range(100)]
        def get(url):
            if "skip=0" in url:return page
            raise BoardError("HTTP 429")
        rows,report=discover(src,get)
        self.assertEqual(len(rows),100)
        self.assertEqual(report["coverage_status"],"partial")
    def test_blocked_not_empty_success(self):
        def fail(url):raise BoardError("HTTP 403")
        _,report=discover(Source("example","ashby","example"),fail)
        self.assertEqual(report["coverage_status"],"blocked")
    def test_publish_requires_review_and_freshness(self):
        c={"reviewed":False,"us_location":True,"employment_type":"full_time",
           "sponsorship_status":"offered","sponsorship_evidence":"Visa sponsorship is available for this position",
           "review_note":"Source checked; application active","apply_url":"https://example.com/jobs/1",
           "checked_at":datetime.now(timezone.utc).isoformat(),
           "requisition_id":"1","title":"Analyst","location":"US"}
        with self.assertRaises(ValueError):row_for_publish(c,"id")
        c["reviewed"]=True
        r=row_for_publish(c,"id")
        self.assertIsNone(r["posted_date"])
        self.assertNotIn("first_seen_at",r)
        c["checked_at"]="2020-01-01T00:00:00+00:00"
        with self.assertRaises(ValueError):row_for_publish(c,"id")
    def test_board_token_validation(self):
        with self.assertRaises(ValueError):Source("example","ashby","../../etc")

if __name__=="__main__":
    unittest.main()
