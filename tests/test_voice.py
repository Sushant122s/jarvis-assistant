import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core_windows import persona, voice


class TestVoice(unittest.TestCase):
    def test_select_voice_hindi_hinglish_vs_english(self):
        boy_p = persona.build_persona("boy", mood="normal")
        girl_p = persona.build_persona("girl", mood="normal")

        self.assertEqual(voice.select_voice(boy_p, "Arre Boss kya haal hai?"), "hi-IN-SwaraNeural")
        self.assertEqual(voice.select_voice(girl_p, "Ma'am aaj mausam badhiya hai"), "hi-IN-MadhurNeural")
        self.assertEqual(voice.select_voice(boy_p, "CPU utilization is steady at 24 percent."), "en-IN-NeerjaNeural")
        self.assertEqual(voice.select_voice(girl_p, "System diagnostics completed successfully."), "en-IN-PrabhatNeural")

    def test_empty_text_returns_false(self):
        boy_p = persona.build_persona("boy")
        res = voice.synthesize_neural_mp3("   ", boy_p)
        self.assertFalse(res["ok"])

    @patch("core_windows.voice._run_edge_tts", side_effect=RuntimeError("offline"))
    def test_fallback_when_edge_tts_fails(self, _mock):
        boy_p = persona.build_persona("boy")
        res = voice.synthesize_neural_mp3("Hello Boss", boy_p)
        self.assertFalse(res["ok"])
        self.assertEqual(res["engine"], "fallback")
        self.assertIsNone(res["audio_path"])

    def test_cleanup_old_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for i in range(5):
                f = d / f"clip_{i}.mp3"
                f.write_bytes(b"mp3")
                # Ensure distinct mtimes
                import os
                os.utime(f, (1000 + i, 1000 + i))
            removed = voice.cleanup_old_cache(cache_dir=d, max_files=2)
            self.assertEqual(removed, 3)
            self.assertEqual(len(list(d.glob("*.mp3"))), 2)

    def test_clean_for_speech(self):
        out = voice.clean_for_speech("F.R.I.D.A.Y. ⚡ Temp 32°C · ₹500 · 85% — ready!")
        self.assertIn("Friday", out)
        self.assertIn("degree celsius", out)
        self.assertIn("rupaye", out)
        self.assertIn("percent", out)
        self.assertNotIn("⚡", out)
        self.assertNotIn("°C", out)
        self.assertNotIn("₹", out)

        hi = voice.clean_for_speech("नमस्ते भाई $100 · 98°F 🚀")
        self.assertIn("नमस्ते", hi)
        self.assertIn("dollars", hi)
        self.assertIn("degree fahrenheit", hi)
        self.assertNotIn("🚀", hi)


if __name__ == "__main__":
    unittest.main()
