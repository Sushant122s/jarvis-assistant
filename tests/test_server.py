import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from core_windows import config
from core_windows.server import JarvisServer


class TestJarvisServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_data_dir = os.environ.get("JARVIS_DATA_DIR")
        os.environ["JARVIS_DATA_DIR"] = self.tmp.name

        cfg = config.default_config()
        cfg["lan_enabled"] = True
        cfg["lan_pin_salt"] = "testsalt"
        from core_windows.server import hash_pin
        cfg["lan_pin_hash"] = hash_pin("123456", "testsalt")
        config.save_config(cfg)

        self.srv = JarvisServer(host="127.0.0.1", port=0, dry_run=True)
        self.port = self.srv.port
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.close_all()
        if self.old_data_dir is None:
            os.environ.pop("JARVIS_DATA_DIR", None)
        else:
            os.environ["JARVIS_DATA_DIR"] = self.old_data_dir
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None, headers: dict | None = None):
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        hdrs = {"Content-Type": "application/json"}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="ignore")
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = {"raw": raw}
            return e.code, parsed

    def test_health_state_and_chat(self):
        code, health = self._req("GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertEqual(health["version"], "2.3.0")
        self.assertEqual(health["assistant_name"], "J.A.R.V.I.S.")

        code, chat = self._req("POST", "/api/chat", {"text": "roast mode on"})
        self.assertEqual(code, 200)
        self.assertEqual(chat["mood"], "roast")
        self.assertEqual(chat["persona"]["accent_color"], "#FF3D00")

        code, bad_act = self._req("POST", "/api/action", {"name": "shell_exec", "args": {}})
        self.assertEqual(code, 200)
        self.assertFalse(bad_act["ok"])

    def test_remote_auth_pin_lockout_and_revoke(self):
        remote_hdr = {"X-Jarvis-Sim-Remote": "1"}  # only honored when server created with allow_test_sim_remote? No -> test helper!
        # Direct unit check of auth gate for a non-loopback IP
        self.assertFalse(self.srv.is_authorized_remote("192.168.1.45", ""))
        self.assertFalse(self.srv.is_authorized_remote("192.168.1.45", "Bearer badtok"))

        # 5 wrong PINs -> rate limit lockout
        for i in range(5):
            ok, status, _ = self.srv.attempt_pair("192.168.1.45", "000000", "Phone")
            self.assertFalse(ok)
            self.assertEqual(status, 401 if i < 4 else 429)

        # Locked out even with right PIN!
        ok, status, _ = self.srv.attempt_pair("192.168.1.45", "123456", "Phone")
        self.assertFalse(ok)
        self.assertEqual(status, 429)

        # Different IP pairs cleanly, token works, then revoke invalidates it
        ok, status, data = self.srv.attempt_pair("192.168.1.99", "123456", "My Android")
        self.assertTrue(ok)
        self.assertEqual(status, 200)
        token = data["token"]
        self.assertTrue(self.srv.is_authorized_remote("192.168.1.99", f"Bearer {token}"))
        self.assertTrue(self.srv.memory.revoke_device(data["device_id"]))
        self.assertFalse(self.srv.is_authorized_remote("192.168.1.99", f"Bearer {token}"))

    def test_sync_qr_and_ota_apply_security(self):
        code, synced = self._req("POST", "/api/sync", {
            "notes": [{"text": "Phone note"}],
            "todos": [{"text": "Buy cable", "done": True}],
            "facts": [{"key": "phone", "value": "Android"}],
        })
        self.assertEqual(code, 200)
        self.assertTrue(synced["ok"])
        self.assertEqual(synced["merged"]["notes"][0]["text"], "Phone note")

        code, qr = self._req("GET", "/api/pair/qr")
        self.assertEqual(code, 200)
        self.assertIn("jarvis://pair?host=", qr["uri"])
        self.assertIn("<svg", qr["svg"])

        code, bad_ota = self._req("POST", "/api/ota/apply", {"url": "http://evil.example/x.zip", "sha256": "a" * 64})
        self.assertEqual(code, 400)
        self.assertFalse(bad_ota["ok"])

    def test_path_traversal_blocked(self):
        url = f"http://127.0.0.1:{self.port}/hud/../../config.json"
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                self.assertIn(r.status, (403, 404))
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (403, 404))


if __name__ == "__main__":
    unittest.main()
