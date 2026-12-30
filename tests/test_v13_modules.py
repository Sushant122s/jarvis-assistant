import os
import tempfile
import time
import unittest
from pathlib import Path

from core_windows import dev_helper, media_research, system_extras
from core_windows.workflows import WorkflowStore


class TestV13Modules(unittest.TestCase):
    def test_youtube_id_and_caption_xml(self):
        self.assertEqual(media_research.extract_youtube_id("https://youtu.be/dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(media_research.extract_youtube_id("https://www.youtube.com/watch?v=abcDEF12345&t=10"), "abcDEF12345")
        self.assertEqual(media_research.extract_youtube_id("not-a-valid-url"), "")
        xml = '<transcript><text start="0">Hello &amp; welcome</text><text start="2">to Jarvis v1.3</text></transcript>'
        self.assertEqual(media_research.parse_caption_xml(xml), "Hello & welcome to Jarvis v1.3")
        bad = media_research.summarize_youtube("bad")
        self.assertFalse(bad["ok"])

    def test_ask_document_with_citation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "notes.txt"
            p.write_text(
                "Solar panels generate electricity from sunlight.\n\n"
                "Jarvis v1.3 uses SQLite for local workflow routines and memory storage.\n\n"
                "Rainy weather brings humidity and clouds.",
                encoding="utf-8",
            )
            res = media_research.ask_document(p, "SQLite workflow routines")
            self.assertTrue(res["ok"])
            self.assertIn("Jarvis v1.3", res["answer"])
            self.assertEqual(res["matches"][0]["citation"], "section 2")
            self.assertIn(res["confidence"], ("medium", "high"))

    def test_system_extras_dry_run_and_retention_cleanup(self):
        self.assertTrue(system_extras.send_desktop_notification("Jarvis", "Hi", dry_run=True)["ok"])
        self.assertTrue(system_extras.capture_screen_clip(frames=4, dry_run=True)["ok"])
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "tts_cache"
            cache.mkdir()
            old_f = cache / "old.mp3"
            new_f = cache / "new.mp3"
            old_f.write_bytes(b"old")
            new_f.write_bytes(b"new")
            past = time.time() - (45 * 86400)
            os.utime(old_f, (past, past))
            res = system_extras.cleanup_old_data(retention_days=30, data_dir=Path(tmp))
            self.assertTrue(res["ok"])
            self.assertEqual(res["removed_files"], 1)
            self.assertFalse(old_f.exists())
            self.assertTrue(new_f.exists())

    def test_dev_helper_git_logs_and_repo_validation(self):
        git_res = dev_helper.git_repo_summary(".")
        self.assertTrue(git_res["ok"])
        self.assertTrue(len(git_res["recent_commits"]) >= 1)

        log_res = dev_helper.analyze_log_text("INFO starting\nTraceback (most recent call last):\nModuleNotFoundError: No module named 'foo'")
        self.assertTrue(log_res["ok"])
        self.assertGreaterEqual(log_res["error_count"], 2)
        self.assertIn("dependency", log_res["hint"].lower())

        self.assertFalse(dev_helper.fetch_github_issues("invalid repo name")["ok"])

    def test_custom_workflow_store_allowlist_and_trigger(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = WorkflowStore(db_path=Path(tmp) / "wf.db")
            try:
                with self.assertRaises(ValueError):
                    ws.add_routine("Bad", "boom", [{"name": "shell_exec", "args": {}}])
                rt = ws.add_routine("Morning Check", "subah check", [{"name": "system_stats", "args": {}}])
                matched = ws.match_trigger("bhai subah check chalao")
                self.assertIsNotNone(matched)
                self.assertEqual(matched["id"], rt["id"])
                run = ws.execute_routine(matched, None, "Delhi", dry_run=True)
                self.assertTrue(run["ok"])
                self.assertIn("Morning Check", run["summary"])
                self.assertTrue(ws.delete_routine(rt["id"]))
                self.assertEqual(len(ws.list_routines()), 0)
            finally:
                ws.close()


if __name__ == "__main__":
    unittest.main()
