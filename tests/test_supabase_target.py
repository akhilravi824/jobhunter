import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from backend.publish import Store

TARGET = "https://uyxwccvsmontecbuklau.supabase.co"


class SupabaseTargetTests(unittest.TestCase):
    def store(self, url=TARGET, key="test-placeholder"):
        with patch.dict("os.environ", {"SUPABASE_URL": url, "SUPABASE_SERVICE_ROLE_KEY": key}, clear=True):
            return Store()

    def test_restored_project(self):
        self.assertEqual(self.store().url, TARGET)
        self.assertEqual(self.store(TARGET + "/").url, TARGET)

    def test_other_targets_rejected_before_sending_credentials(self):
        urls = [
            "https://ugjvomfebvolcrwmoilc.supabase.co",  # retired target
            "https://unrelated.supabase.co",
            TARGET + ".example.com",
            TARGET + "/rest/v1",
            TARGET + "?redirect=example.com",
            "https://uyxwccvsmontecbuklau.supabase.co@example.com",
            TARGET.replace("https://", "http://"),
            "",
        ]
        with patch("backend.publish.build_opener") as opener:
            for url in urls:
                with self.subTest(url=url), self.assertRaises(RuntimeError):
                    self.store(url)
            opener.assert_not_called()

    def test_missing_server_key(self):
        with self.assertRaises(RuntimeError):
            self.store(key="")

    def test_request_uses_restored_project(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'[]'
        with patch("backend.publish.build_opener") as opener:
            opener.return_value.open.return_value = response
            self.assertEqual(self.store().request("jobs", {"select": "id"}), [])
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, TARGET + "/rest/v1/jobs?select=id")
            self.assertEqual(request.get_header("Apikey"), "test-placeholder")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-placeholder")

    def test_environment_template_matches_publisher(self):
        path = Path(__file__).resolve().parents[1] / ".env.example"
        env = dict(line.split("=", 1) for line in path.read_text().splitlines()
                   if line and not line.startswith("#"))
        self.assertEqual(env["SUPABASE_URL"], TARGET)
        self.assertEqual(env["VITE_SUPABASE_URL"], TARGET)
        self.assertEqual(env["SUPABASE_SERVICE_ROLE_KEY"], "")
        self.assertEqual(env["VITE_SUPABASE_PUBLISHABLE_KEY"], "")
