import unittest
from unittest.mock import patch
from backend.publish import Store

class SupabaseTargetTests(unittest.TestCase):
    def test_new_project(self):
        with patch.dict("os.environ", {"SUPABASE_URL": "https://ugjvomfebvolcrwmoilc.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "test-placeholder"}):
            self.assertEqual(Store().url, "https://ugjvomfebvolcrwmoilc.supabase.co")
    def test_previous_project_rejected(self):
        with patch.dict("os.environ", {"SUPABASE_URL": "https://uyxwccvsmontecbuklau.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "test-placeholder"}):
            with self.assertRaises(RuntimeError):
                Store()
    def test_missing_server_key(self):
        with patch.dict("os.environ", {"SUPABASE_URL": "https://ugjvomfebvolcrwmoilc.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": ""}):
            with self.assertRaises(RuntimeError):
                Store()
