import os
import tempfile
import unittest
from pathlib import Path

from core_windows import docs_intel, system_extras


class TestPhase6Windows(unittest.TestCase):
    def test_list_top_processes_sorted_and_bounded(self):
        res = system_extras.list_top_processes(limit=5)
        self.assertTrue(res["ok"])
        procs = res["processes"]
        self.assertLessEqual(len(procs), 5)
        self.assertGreaterEqual(len(procs), 1)
        mems = [p["memory_mb"] for p in procs]
        self.assertEqual(mems, sorted(mems, reverse=True))
        self.assertIn("pid", procs[0])
        self.assertIn("name", procs[0])

    def test_organize_and_undo_roundtrip_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("JARVIS_DATA_DIR")
            os.environ["JARVIS_DATA_DIR"] = tmp
            try:
                folder = Path(tmp) / "messy"
                folder.mkdir()
                f1 = folder / "photo.png"
                f2 = folder / "notes.txt"
                f1.write_bytes(b"img")
                f2.write_text("hello", encoding="utf-8")

                # Unconfirmed must NOT move files
                unconf = docs_intel.apply_organize_folder(folder, confirmed=False)
                self.assertFalse(unconf["ok"])
                self.assertTrue(unconf["requires_confirm"])
                self.assertTrue(f1.exists())

                # Confirmed moves files and enables undo
                applied = docs_intel.apply_organize_folder(folder, confirmed=True)
                self.assertTrue(applied["ok"])
                self.assertEqual(applied["moved"], 2)
                self.assertTrue(applied["undo_available"])
                self.assertFalse(f1.exists())
                self.assertTrue((folder / "Images" / "photo.png").exists())

                # Undo restores original paths
                undone = docs_intel.undo_last_organize()
                self.assertTrue(undone["ok"])
                self.assertEqual(undone["restored"], 2)
                self.assertTrue(f1.exists())
                self.assertTrue(f2.exists())

                # Second undo fails cleanly
                again = docs_intel.undo_last_organize()
                self.assertFalse(again["ok"])
            finally:
                if old is None:
                    os.environ.pop("JARVIS_DATA_DIR", None)
                else:
                    os.environ["JARVIS_DATA_DIR"] = old


if __name__ == "__main__":
    unittest.main()
