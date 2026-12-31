import json
import os
import tempfile
import unittest
from pathlib import Path

from core_windows import config


class TestConfig(unittest.TestCase):
    def test_constants_and_mood_colors(self):
        self.assertEqual(config.APP_VERSION, "2.8.0")
        self.assertEqual(config.OTA_REPO, "Sushant122s/jarvis-assistant")
        self.assertEqual(config.MOODS["normal"]["color"], "#00E5FF")
        self.assertEqual(config.MOODS["funny"]["color"], "#B388FF")
        self.assertEqual(config.MOODS["roast"]["color"], "#FF3D00")
        self.assertEqual(config.MOODS["serious"]["color"], "#FFD54F")

    def test_load_save_roundtrip_and_corrupt_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("JARVIS_DATA_DIR")
            os.environ["JARVIS_DATA_DIR"] = tmp
            try:
                cfg = config.load_config()
                self.assertEqual(cfg["user_gender"], "unknown")
                self.assertEqual(cfg["gemini_model"], "gemini-3.5-flash-lite")
                self.assertFalse(cfg["lan_enabled"])
                self.assertEqual(cfg["gemini_api_key"], "")

                cfg["user_gender"] = "girl"
                cfg["user_name"] = "Ananya"
                cfg["sfx_volume"] = 0.7
                config.save_config(cfg)

                reloaded = config.load_config()
                self.assertEqual(reloaded["user_gender"], "girl")
                self.assertEqual(reloaded["user_name"], "Ananya")
                self.assertAlmostEqual(reloaded["sfx_volume"], 0.7)

                cfg_path = Path(tmp) / "config.json"
                cfg_path.write_text("{corrupt-json", encoding="utf-8")
                fallback = config.load_config()
                self.assertEqual(fallback["user_gender"], "unknown")
                self.assertEqual(fallback["mood"], "normal")
            finally:
                if old is None:
                    os.environ.pop("JARVIS_DATA_DIR", None)
                else:
                    os.environ["JARVIS_DATA_DIR"] = old


if __name__ == "__main__":
    unittest.main()
