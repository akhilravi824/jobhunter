import unittest
from backend.sponsorship import classify

class ClassifierTests(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(classify("Visa sponsorship is available for this position.").status,"offered")
    def test_negative(self):
        self.assertEqual(classify("Visa sponsorship is not available.").status,"denied")
    def test_conditional(self):
        self.assertEqual(classify("We will consider sponsoring a new qualified applicant.").status,"conditional")
    def test_transfer(self):
        self.assertEqual(classify("H-1B transfers only.").status,"transfer_only")
    def test_question(self):
        self.assertEqual(classify("Will you require visa sponsorship?").status,"unknown")
    def test_conflict(self):
        self.assertEqual(classify("Visa sponsorship is available for this position. No visa sponsorship.").status,"unknown")
    def test_exact_excerpt(self):
        self.assertEqual(classify("This position is eligible for Visa sponsorship.").excerpt,"This position is eligible for Visa sponsorship")

if __name__ == "__main__":
    unittest.main()
