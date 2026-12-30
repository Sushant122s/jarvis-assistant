import unittest
from unittest.mock import patch

from core_windows import brain_router, persona


class TestBrainRouterP3(unittest.TestCase):
    def test_provider_status_never_leaks_secrets(self):
        cfg = {
            "ai_provider": "auto",
            "gemini_api_key": "dpapi:SUPER_SECRET_GEMINI_VALUE",
            "gemini_model": "gemini-3.5-flash-lite",
            "groq_api_key": "",
        }
        st = brain_router.get_provider_status(cfg)
        raw = str(st)
        self.assertNotIn("SUPER_SECRET_GEMINI_VALUE", raw)
        gem = next(p for p in st["providers"] if p["id"] == "gemini")
        groq = next(p for p in st["providers"] if p["id"] == "groq")
        self.assertTrue(gem["configured"])
        self.assertFalse(groq["configured"])
        self.assertEqual(gem["model"], "gemini-3.5-flash-lite")

    @patch("core_windows.brain_router._ask_openai_compat")
    @patch("core_windows.brain_gemini.ask_gemini")
    def test_fallback_records_attempt_trace(self, mock_gem, mock_groq):
        mock_gem.return_value = {"ok": False, "error": "model_not_found (404)"}
        mock_groq.return_value = {"ok": True, "reply": "Hi from Groq", "mood": "normal", "intent": "chat", "action": None, "memory_updates": []}
        p = persona.build_persona("unknown", user_name="Sushant")
        res = brain_router.ask_best_provider(
            "hello", p, "", [],
            preferred="auto", gemini_key="fake-g", groq_key="fake-q",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["provider"], "groq")
        self.assertTrue(res["fallback_used"])
        self.assertEqual(len(res["attempt_trace"]), 2)
        self.assertFalse(res["attempt_trace"][0]["ok"])
        self.assertIn("404", res["attempt_trace"][0]["error"])
        self.assertTrue(res["attempt_trace"][1]["ok"])

    @patch("core_windows.brain_gemini.ask_gemini")
    def test_all_fail_returns_offline_with_trace(self, mock_gem):
        mock_gem.return_value = {"ok": False, "error": "rate_limited (429)"}
        p = persona.build_persona("unknown")
        res = brain_router.ask_best_provider("hello", p, "", [], gemini_key="fake-g")
        self.assertFalse(res["ok"])
        self.assertEqual(res["provider"], "offline")
        self.assertEqual(res["attempt_trace"][0]["provider"], "gemini")


if __name__ == "__main__":
    unittest.main()
