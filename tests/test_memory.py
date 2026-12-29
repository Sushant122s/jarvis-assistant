import tempfile
import unittest
from pathlib import Path

from core_windows.memory import MemoryStore


class TestMemoryStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "jarvis_memory.db"
        self.store = MemoryStore(self.db_path)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_profile_and_facts_crud(self):
        self.assertFalse(self.store.recovered_from_corruption)
        p = self.store.update_profile(user_name="Rohit", user_gender="boy")
        self.assertEqual(p["user_name"], "Rohit")
        self.assertEqual(self.store.get_profile()["user_gender"], "boy")

        fact = self.store.add_fact("favorite_drink", "masala chai")
        self.assertEqual(fact["key"], "favorite_drink")
        facts = self.store.list_facts()
        self.assertEqual(len(facts), 1)
        self.assertTrue(self.store.delete_fact(fact["id"]))
        self.assertEqual(self.store.list_facts(), [])

    def test_notes_and_todos_crud(self):
        n = self.store.add_note("Kal presentation hai")
        self.assertEqual(len(self.store.list_notes()), 1)
        self.assertTrue(self.store.delete_note(n["id"]))
        self.assertEqual(self.store.list_notes(), [])

        t = self.store.add_todo("Build APK")
        self.assertFalse(t["done"])
        toggled = self.store.toggle_todo(t["id"])
        self.assertTrue(toggled["done"])
        self.assertTrue(self.store.delete_todo(t["id"]))

    def test_style_learning_caps_at_20_and_turns_cap_at_200(self):
        for i in range(30):
            self.store.learn_from_text(f"bro phrase{i} yaar mast hai")
        snap = self.store.get_style_snapshot()
        self.assertLessEqual(len(snap["top_tokens"]), 20)
        self.assertIn("bro", snap["top_tokens"])

        for i in range(215):
            self.store.add_turn("user", f"msg {i}", "normal", "chat")
        turns = self.store.recent_turns(limit=250)
        self.assertLessEqual(len(turns), 200)
        self.assertEqual(turns[-1]["text"], "msg 214")

    def test_paired_devices_verify_and_revoke(self):
        dev = self.store.register_device("Pixel 7", "hash_abc123")
        self.assertIsNotNone(self.store.verify_device_token_hash("hash_abc123"))
        self.assertIsNone(self.store.verify_device_token_hash("wrong"))
        self.assertTrue(self.store.revoke_device(dev["id"]))
        self.assertIsNone(self.store.verify_device_token_hash("hash_abc123"))

    def test_export_import_and_wipe(self):
        self.store.add_fact("city", "Lucknow")
        self.store.add_note("Remember milk")
        self.store.register_device("Phone", "tok_keep")
        exported = self.store.export_all()
        self.store.wipe_user_memory()
        self.assertEqual(self.store.list_facts(), [])
        self.assertEqual(self.store.list_notes(), [])
        # Paired devices stay intact on user memory wipe
        self.assertIsNotNone(self.store.verify_device_token_hash("tok_keep"))

        self.store.import_all(exported)
        self.assertEqual(len(self.store.list_facts()), 1)
        self.assertEqual(self.store.list_facts()[0]["value"], "Lucknow")

    def test_merge_sync_dedup_and_done_wins(self):
        self.store.add_note("Buy milk")
        self.store.add_todo("Ship v0.3")
        self.store.add_fact("fav", "chai")

        merged = self.store.merge_sync_payload({
            "notes": [{"text": "buy milk"}, {"text": "Call Rahul"}],
            "todos": [{"text": "ship v0.3", "done": True}, {"text": "Gym", "done": False}],
            "facts": [{"key": "city", "value": "Jaipur"}],
            "style": {"top_tokens": ["bro", "lit"]},
        })
        self.assertEqual(len(merged["notes"]), 2)
        todo_map = {t["text"].lower(): t["done"] for t in merged["todos"]}
        self.assertTrue(todo_map["ship v0.3"])
        self.assertFalse(todo_map["gym"])
        fact_map = {f["key"]: f["value"] for f in merged["facts"]}
        self.assertEqual(fact_map["fav"], "chai")
        self.assertEqual(fact_map["city"], "Jaipur")

    def test_corrupt_db_auto_backup_and_recovery(self):
        corrupt_path = Path(self.tmp.name) / "corrupt.db"
        corrupt_path.write_bytes(b"NOT A VALID SQLITE DATABASE AT ALL!!!")
        recovered = MemoryStore(corrupt_path)
        try:
            self.assertTrue(recovered.recovered_from_corruption)
            backups = list(Path(self.tmp.name).glob("corrupt.db.corrupt.*"))
            self.assertEqual(len(backups), 1)
            recovered.add_note("Still works!")
            self.assertEqual(len(recovered.list_notes()), 1)
        finally:
            recovered.close()


if __name__ == "__main__":
    unittest.main()
