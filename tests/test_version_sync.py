import re
import unittest
from pathlib import Path

from core_windows import config

ROOT = Path(__file__).resolve().parent.parent


class TestVersionSync(unittest.TestCase):
    def test_single_authoritative_version_across_repo(self):
        auth = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(auth, r"^\d+\.\d+\.\d+$")
        self.assertEqual(config.APP_VERSION, auth)

        cfg_java = (ROOT / "android_app/app/src/main/java/com/jarvis/assistant/Config.java").read_text(encoding="utf-8")
        m_java = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', cfg_java)
        self.assertIsNotNone(m_java)
        self.assertEqual(m_java.group(1), auth)

        gradle = (ROOT / "android_app/app/build.gradle").read_text(encoding="utf-8")
        self.assertIn("../VERSION", gradle)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Jarvis-Android-v{auth}.apk", readme)


if __name__ == "__main__":
    unittest.main()
