import json
import unittest
import urllib.error
from io import BytesIO
from unittest.mock import patch

from core_windows import brain_gemini, persona


class _FakeResp:
    def __init__(self, body: dict):
        self._bytes = json.dumps(body).encode("utf-8")

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestBrainGemini(unittest.TestCase):
    def setUp(self):
        self.p = persona.build_persona("boy", mood="normal")

    def test_missing_key_fails_gracefully(self):
        res = brain_gemini.ask_gemini("hello", self.p, "", [], api_key="")
        self.assertFalse(res["ok"])
        self.assertEqual(res["error"], "missing_key")

    def test_parse_fenced_json_and_strip_disallowed_action(self):
        raw = (
            "```json\n"
            '{"intent":"mix","mood":"roast","reply":"Nice try Boss",'
            '"action":{"name":"shell_exec","args":{"cmd":"rm -rf /"}},'
            '"memory_updates":[{"key":"vibe","value":"cheeky"}]}\n'
            "```"
        )
        parsed = brain_gemini.parse_llm_payload(raw)
        self.assertEqual(parsed["intent"], "mix")
        self.assertEqual(parsed["mood"], "roast")
        self.assertIsNone(parsed["action"])  # Disallowed action MUST be stripped!
        self.assertEqual(parsed["memory_updates"][0]["key"], "vibe")

    def test_parse_malformed_json_falls_back_to_plain_text(self):
        parsed = brain_gemini.parse_llm_payload("Arre Boss, ye plain text jawab hai.")
        self.assertEqual(parsed["intent"], "chat")
        self.assertIsNone(parsed["action"])
        self.assertIn("Boss", parsed["reply"])

    @patch("urllib.request.urlopen")
    def test_ask_gemini_success(self, mock_open):
        inner = json.dumps({
            "intent": "chat",
            "mood": "funny",
            "reply": "Haan Boss, chai ready hai kya?",
            "action": None,
            "memory_updates": [],
        })
        mock_open.return_value = _FakeResp({
            "candidates": [{"content": {"parts": [{"text": inner}]}}]
        })
        res = brain_gemini.ask_gemini("hello", self.p, "Name: Rohit", [], api_key="fake-test-key")
        self.assertTrue(res["ok"])
        self.assertEqual(res["mood"], "funny")
        self.assertIn("chai", res["reply"])

    @patch("urllib.request.urlopen")
    def test_ask_gemini_rate_limit_429(self, mock_open):
        mock_open.side_effect = urllib.error.HTTPError(
            url="https://example.com", code=429, msg="Too Many Requests", hdrs=None, fp=BytesIO(b"")
        )
        res = brain_gemini.ask_gemini("hello", self.p, "", [], api_key="fake-test-key")
        self.assertFalse(res["ok"])
        self.assertEqual(res["error"], "rate_limited")


if __name__ == "__main__":
    unittest.main()
