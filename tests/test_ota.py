import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core_windows import ota


class _FakeResp:
    def __init__(self, raw: bytes):
        self._raw = raw

    def read(self, n: int = -1):
        if n == -1:
            data = self._raw
            self._raw = b""
            return data
        data = self._raw[:n]
        self._raw = self._raw[n:]
        return data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestOta(unittest.TestCase):
    def test_dev_mode_when_repo_empty(self):
        res = ota.check_for_update("0.1.0", ota_repo="")
        self.assertEqual(res["status"], "dev_mode")

    def test_compare_semver(self):
        self.assertEqual(ota.compare_semver("0.1.0", "0.2.0"), 1)
        self.assertEqual(ota.compare_semver("0.2.0", "0.10.0"), 1)
        self.assertEqual(ota.compare_semver("1.0.0", "v1.0.0"), 0)
        self.assertEqual(ota.compare_semver("2.0.0", "1.9.9"), -1)

    def test_verify_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "pkg.zip"
            data = b"jarvis-release-bytes"
            p.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.assertTrue(ota.verify_sha256(p, digest))
            self.assertFalse(ota.verify_sha256(p, "0" * 64))

    def test_download_rejects_non_https_and_tampered_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "update.zip"
            bad_scheme = ota.download_and_verify("http://example.com/u.zip", "a" * 64, dest)
            self.assertFalse(bad_scheme["ok"])
            self.assertFalse(dest.exists())

            with patch("urllib.request.urlopen", return_value=_FakeResp(b"tampered-content")):
                bad_hash = ota.download_and_verify("https://example.com/u.zip", "b" * 64, dest)
                self.assertFalse(bad_hash["ok"])
                self.assertEqual(bad_hash["error"], "sha256_mismatch")
                self.assertFalse(dest.exists())  # Temp file MUST be deleted!

    @patch("urllib.request.urlopen")
    def test_check_for_update_manifest(self, mock_open):
        manifest = {
            "windows": {
                "version": "0.2.0",
                "url": "https://github.com/u/r/releases/download/v0.2.0/Jarvis-Windows-v0.2.0.zip",
                "sha256": "a" * 64,
            },
            "changelog": "Added Phase 2 Android link!",
        }
        mock_open.return_value = _FakeResp(json.dumps(manifest).encode("utf-8"))
        res = ota.check_for_update("0.1.0", ota_repo="u/r", platform="windows")
        self.assertEqual(res["status"], "update_available")
        self.assertEqual(res["latest_version"], "0.2.0")

    def test_generate_swapper_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "Sushant's Dir"
            d.mkdir()
            z = d / "u.zip"
            z.write_bytes(b"zip")
            script = ota.generate_swapper_script(z, d / "app", "Jarvis.exe")
            self.assertTrue(script.exists())
            content = script.read_text(encoding="utf-8")
            self.assertIn("Expand-Archive", content)
            self.assertIn("Jarvis.exe", content)
            self.assertIn("backup_", content)
            self.assertIn("catch", content)
            self.assertIn("Sushant''s Dir", content)

    @patch("urllib.request.urlopen")
    def test_check_for_update_rejects_downgrade(self, mock_open):
        manifest = {
            "windows": {"version": "1.0.0", "url": "https://github.com/u/r/releases/download/v1.0.0/x.zip", "sha256": "a" * 64},
            "changelog": "Old",
        }
        mock_open.return_value = _FakeResp(json.dumps(manifest).encode("utf-8"))
        res = ota.check_for_update("2.1.0", ota_repo="u/r", platform="windows")
        self.assertEqual(res["status"], "up_to_date")


if __name__ == "__main__":
    unittest.main()
