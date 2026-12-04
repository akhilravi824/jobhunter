import unittest
from unittest.mock import patch
from orchestrator.coordinator import AgentError, codex_env, run_dialogue

class CoordinatorTests(unittest.TestCase):
    def test_peer_messages_are_forwarded(self):
        seen = []
        log = []
        def codex(prompt):
            seen.append(prompt)
            return "Backend proposal"
        def gemini(prompt):
            seen.append(prompt)
            return "Frontend feedback"
        result = run_dialogue("Implement search", "", 2,
                              {"Codex": codex, "Gemini": gemini}, log.append)
        self.assertEqual([r["agent"] for r in result], ["Codex", "Gemini", "Codex", "Gemini"])
        self.assertIn("Backend proposal", seen[1])
        self.assertIn("Frontend feedback", seen[2])
        self.assertEqual(log, result)

    def test_failure_stops_before_next_agent(self):
        def fail(prompt):
            raise AgentError("quota")
        def unexpected(prompt):
            self.fail("Gemini must not run")
        with self.assertRaises(AgentError):
            run_dialogue("test", "", 2, {"Codex": fail, "Gemini": unexpected}, lambda x: None)

    def test_bounds(self):
        with self.assertRaises(ValueError):
            run_dialogue("test", "", 5, {}, lambda x: None)

    def test_keys_not_passed_to_codex(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "secret", "GEMINI_API_KEY": "secret"}):
            self.assertNotIn("OPENAI_API_KEY", codex_env())
            self.assertNotIn("GEMINI_API_KEY", codex_env())

if __name__ == "__main__":
    unittest.main()
