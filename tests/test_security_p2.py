import os
import tempfile
import unittest
from unittest.mock import patch

from core_windows import config, ota, security
from core_windows.server import JarvisServer, hash_pin


class TestSecurityP2(unittest.TestCase):
    def test_replay_guard_accepts_fresh_rejects_duplicate_and_stale(self):
        rg = security.ReplayGuard(window_seconds=300)
        ok, err = rg.check_and_record("1000", "nonce-123456", now=1050)
        self.assertTrue(ok, err)
        ok_dup, err_dup = rg.check_and_record("1000", "nonce-123456", now=1060)
        self.assertFalse(ok_dup)
        self.assertEqual(err_dup, "replayed_nonce")
        ok_stale, err_stale = rg.check_and_record("1000", "nonce-abcdef", now=2000)
        self.assertFalse(ok_stale)
        self.assertEqual(err_stale, "stale_timestamp")
        ok_short, err_short = rg.check_and_record("1000", "short", now=1001)
        self.assertFalse(ok_short)
        self.assertEqual(err_short, "invalid_nonce_length")

    def test_protect_secret_fails_closed_on_dpapi_failure(self):
        if os.name == "nt":
            with patch("ctypes.windll.crypt32.CryptProtectData", return_value=0):
                with self.assertRaises(RuntimeError):
                    security.protect_secret("my-secret-key")
        else:
            with self.assertRaises(RuntimeError):
                security.protect_secret("my-secret-key")

    def test_ota_manifest_integrity_and_anti_rollback(self):
        good = {
            "source_commit": "456982b",
            "windows": {
                "version": "2.2.0",
                "url": "https://github.com/u/r/releases/download/v2.2.0/x.zip",
                "sha256": "a" * 64,
            },
        }
        ok, err = ota.verify_manifest_integrity(good, "2.1.0", "windows")
        self.assertTrue(ok, err)

        rollback = dict(good, windows=dict(good["windows"], version="1.9.0"))
        ok_r, err_r = ota.verify_manifest_integrity(rollback, "2.1.0", "windows")
        self.assertFalse(ok_r)
        self.assertEqual(err_r, "rollback_rejected")

        http_bad = dict(good, windows=dict(good["windows"], url="http://evil.example/x.zip"))
        self.assertFalse(ota.verify_manifest_integrity(http_bad, "2.1.0", "windows")[0])

        sha_bad = dict(good, windows=dict(good["windows"], sha256="not-a-hash"))
        self.assertFalse(ota.verify_manifest_integrity(sha_bad, "2.1.0", "windows")[0])

    def test_app_pin_unlock_brute_force_lockout(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("JARVIS_DATA_DIR")
            os.environ["JARVIS_DATA_DIR"] = tmp
            srv = None
            try:
                cfg = config.default_config()
                cfg["app_pin_salt"] = "testsalt"
                cfg["app_pin_hash"] = hash_pin("4321", "testsalt")
                config.save_config(cfg)
                srv = JarvisServer(host="127.0.0.1", port=0, dry_run=True)

                for i in range(5):
                    ok, code, _ = srv.attempt_unlock("127.0.0.1", "0000")
                    self.assertFalse(ok)
                    self.assertEqual(code, 401 if i < 4 else 429)

                # Even correct PIN stays locked out for 60s
                ok_locked, code_locked, _ = srv.attempt_unlock("127.0.0.1", "4321")
                self.assertFalse(ok_locked)
                self.assertEqual(code_locked, 429)
            finally:
                if srv is not None:
                    srv.close_all()
                if old is None:
                    os.environ.pop("JARVIS_DATA_DIR", None)
                else:
                    os.environ["JARVIS_DATA_DIR"] = old

    def test_device_token_expiry_and_rotation(self):
        import json
        import sqlite3
        import threading
        import urllib.request
        from pathlib import Path
        from core_windows import memory as mem_mod

        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("JARVIS_DATA_DIR")
            os.environ["JARVIS_DATA_DIR"] = tmp
            srv = None
            try:
                # 1. Verify legacy pre-Phase-H DB migration adds expires_at safely
                db_path = Path(tmp) / "jarvis_memory.db"
                legacy = sqlite3.connect(str(db_path))
                legacy.execute(
                    "CREATE TABLE paired_devices (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, token_hash TEXT UNIQUE NOT NULL, created_at REAL NOT NULL)"
                )
                legacy.execute(
                    "INSERT INTO paired_devices(name, token_hash, created_at) VALUES('OldPhone', 'legacyhash', 1000.0)"
                )
                legacy.commit()
                legacy.close()

                store = mem_mod.MemoryStore(db_path=db_path)
                self.assertIsNotNone(store.verify_device_token_hash("legacyhash"))

                # 2. Verify TTL expiry rejects expired tokens
                dev = store.register_device("FreshPhone", "freshhash", ttl_seconds=60.0)
                self.assertIsNotNone(dev["expires_at"])
                self.assertIsNotNone(store.verify_device_token_hash("freshhash", now=dev["expires_at"] - 1))
                self.assertIsNone(store.verify_device_token_hash("freshhash", now=dev["expires_at"] + 1))

                # 3. Verify rotation invalidates old token immediately
                rotated = store.rotate_device_token(dev["id"], "rotatedhash", ttl_seconds=120.0)
                self.assertIsNotNone(rotated)
                self.assertIsNone(store.verify_device_token_hash("freshhash"))
                self.assertIsNotNone(store.verify_device_token_hash("rotatedhash"))
                store.close()

                # 4. Verify POST /api/devices/rotate endpoint works over HTTP
                cfg = config.default_config()
                cfg["lan_enabled"] = True
                cfg["lan_pin_salt"] = "testsalt"
                cfg["lan_pin_hash"] = hash_pin("123456", "testsalt")
                config.save_config(cfg)
                srv = JarvisServer(host="127.0.0.1", port=0, dry_run=True)
                th = threading.Thread(target=srv.serve_forever, daemon=True)
                th.start()
                ok, code, paired = srv.attempt_pair("192.168.1.50", "123456", "Vivo")
                self.assertTrue(ok)
                self.assertEqual(code, 200)
                self.assertIsNotNone(paired.get("expires_at"))
                old_tok = paired["token"]

                req = urllib.request.Request(
                    f"http://127.0.0.1:{srv.port}/api/devices/rotate",
                    data=json.dumps({"device_id": paired["device_id"]}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    rot = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(rot["ok"])
                self.assertNotEqual(rot["token"], old_tok)
                self.assertFalse(srv.is_authorized_remote("192.168.1.50", f"Bearer {old_tok}"))
                self.assertTrue(srv.is_authorized_remote("192.168.1.50", f"Bearer {rot['token']}"))
            finally:
                if srv is not None:
                    srv.shutdown()
                    srv.close_all()
                if old is None:
                    os.environ.pop("JARVIS_DATA_DIR", None)
                else:
                    os.environ["JARVIS_DATA_DIR"] = old


if __name__ == "__main__":
    unittest.main()
