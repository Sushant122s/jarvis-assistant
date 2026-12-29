import tempfile
import unittest
from pathlib import Path

from core_windows import actions_win
from core_windows.memory import MemoryStore


class TestActionsWin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "mem.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_unknown_action_rejected(self):
        for bad in ("shell_exec", "rm_rf", "eval", "powershell_raw"):
            self.assertFalse(actions_win.is_action_allowed(bad))
            res = actions_win.execute_action(bad, {"cmd": "whoami"}, dry_run=True)
            self.assertFalse(res["ok"])
            self.assertIn("not allowed", res["summary"].lower())

    def test_open_url_blocks_non_http_schemes(self):
        for bad_url in ("file:///C:/Windows/win.ini", "javascript:alert(1)", "ftp://example.com"):
            res = actions_win.execute_action("open_url", {"url": bad_url}, dry_run=True)
            self.assertFalse(res["ok"])
        ok_res = actions_win.execute_action("open_url", {"url": "https://example.com"}, dry_run=True)
        self.assertTrue(ok_res["ok"])

    def test_destructive_power_actions_require_confirmation(self):
        for act in ("shutdown", "restart", "sleep"):
            res = actions_win.execute_action("power_action", {"action": act}, confirmed=False, dry_run=True)
            self.assertFalse(res["ok"])
            self.assertTrue(res["requires_confirm"])
            self.assertTrue(res["confirm_prompt"])

            ok_res = actions_win.execute_action("power_action", {"action": act}, confirmed=True, dry_run=True)
            self.assertTrue(ok_res["ok"])
            self.assertFalse(ok_res["requires_confirm"])

    def test_memory_wipe_requires_confirmation(self):
        self.store.add_note("keep me")
        res = actions_win.execute_action("memory_wipe", {}, confirmed=False, memory=self.store)
        self.assertTrue(res["requires_confirm"])
        self.assertEqual(len(self.store.list_notes()), 1)

        ok_res = actions_win.execute_action("memory_wipe", {}, confirmed=True, memory=self.store)
        self.assertTrue(ok_res["ok"])
        self.assertEqual(self.store.list_notes(), [])

    def test_system_stats_and_notes_todos(self):
        stats = actions_win.execute_action("system_stats", {}, dry_run=True)
        self.assertTrue(stats["ok"])
        for key in ("cpu_percent", "ram_percent", "disk_percent", "battery_percent"):
            self.assertIn(key, stats["data"])

        added = actions_win.execute_action("add_note", {"text": "Buy charger"}, memory=self.store)
        self.assertTrue(added["ok"])
        listed = actions_win.execute_action("list_notes", {}, memory=self.store)
        self.assertEqual(len(listed["data"]["notes"]), 1)

        t = actions_win.execute_action("add_todo", {"text": "Ship v0.1"}, memory=self.store)
        self.assertTrue(t["ok"])

    def test_dry_run_apps_media_volume_screenshot(self):
        self.assertTrue(actions_win.execute_action("open_app", {"app": "chrome"}, dry_run=True)["ok"])
        self.assertTrue(actions_win.execute_action("volume_change", {"delta": 10}, dry_run=True)["ok"])
        self.assertTrue(actions_win.execute_action("media_control", {"action": "play_pause"}, dry_run=True)["ok"])
        self.assertTrue(actions_win.execute_action("screenshot", {}, dry_run=True)["ok"])


if __name__ == "__main__":
    unittest.main()
