import os
import tempfile
import unittest
from pathlib import Path

from core_windows import desktop_auto, email_client, office_docs, research, telegram_bot, translator, vision
from core_windows.life import LifeStore
from core_windows.scheduler import TaskScheduler


class TestV1Modules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("JARVIS_DATA_DIR")
        os.environ["JARVIS_DATA_DIR"] = self.tmp.name

    def tearDown(self):
        if self.old is None:
            os.environ.pop("JARVIS_DATA_DIR", None)
        else:
            os.environ["JARVIS_DATA_DIR"] = self.old
        self.tmp.cleanup()

    def test_translator_local_and_identity(self):
        r = translator.translate_text("hello", target_lang="hi")
        self.assertTrue(r["ok"])
        self.assertEqual(r["translated"], "Namaste")
        same = translator.translate_text("hello", target_lang="en", source_lang="en")
        self.assertTrue(same["ok"])

    def test_vision_local_pillow_metadata(self):
        from PIL import Image
        img_path = Path(self.tmp.name) / "sample.png"
        Image.new("RGB", (64, 32), (0, 229, 255)).save(str(img_path))
        res = vision.analyze_image_vision(img_path)
        self.assertTrue(res["ok"])
        self.assertEqual(res["width"], 64)
        self.assertEqual(res["height"], 32)
        self.assertEqual(res["dominant_hex"], "#00e5ff")

    def test_office_docs_docx_xlsx_pptx_roundtrip(self):
        d = office_docs.create_docx("Test Doc", "Hello Jarvis DOCX line")
        self.assertTrue(d["ok"])
        rd = office_docs.read_docx(Path(d["path"]))
        self.assertTrue(rd["ok"])
        self.assertIn("Jarvis DOCX", rd["preview"])

        x = office_docs.create_xlsx("Data", [["Item", "Price"], ["Chai", "20"]])
        self.assertTrue(x["ok"])
        rx = office_docs.read_xlsx(Path(x["path"]))
        self.assertTrue(rx["ok"])
        self.assertEqual(rx["row_count"], 2)

        p = office_docs.create_pptx("Deck", ["Point 1", "Point 2"])
        self.assertTrue(p["ok"])
        rp = office_docs.read_pptx(Path(p["path"]))
        self.assertTrue(rp["ok"])
        self.assertEqual(rp["slide_count"], 2)

    def test_desktop_auto_allowlist_and_emergency_stop(self):
        desktop_auto.set_emergency_block(False)
        self.assertTrue(desktop_auto.press_hotkey("copy", dry_run=True)["ok"])
        self.assertFalse(desktop_auto.press_hotkey("format_disk", dry_run=True)["ok"])
        self.assertFalse(desktop_auto.move_and_click(-10, 5, dry_run=True)["ok"])

        desktop_auto.set_emergency_block(True)
        try:
            self.assertFalse(desktop_auto.press_hotkey("copy", dry_run=True)["ok"])
        finally:
            desktop_auto.set_emergency_block(False)

    def test_email_telegram_dormant_and_confirm_gate(self):
        self.assertEqual(email_client.fetch_recent_inbox("", "")["status"], "not_configured")
        conf = email_client.send_email_tls("a@b.com", "pw", "c@d.com", "Hi", "Body", confirmed=False)
        self.assertTrue(conf["requires_confirm"])

        bot = telegram_bot.TelegramBotBridge(lambda m: m)
        self.assertFalse(bot.start("", "")["ok"])

    def test_scheduler_and_diary_weekly_conflicts(self):
        sched = TaskScheduler(Path(self.tmp.name) / "sched.db")
        try:
            s = sched.add("reminder", "Drink water", "", interval_minutes=60)
            self.assertTrue(s["enabled"])
            fired = sched.tick_once()
            self.assertEqual(len(fired), 1)
            self.assertTrue(sched.delete(s["id"]))
        finally:
            sched.close()

        life = LifeStore(Path(self.tmp.name) / "life.db")
        try:
            life.add_diary("Built Jarvis v1.0.0!", "normal")
            self.assertEqual(len(life.list_diary()), 1)
            life.add_goal("Goal A", "2027-01-10")
            life.add_goal("Goal B", "2027-01-10")
            self.assertEqual(len(life.detect_schedule_conflicts()), 1)
            wr = life.generate_weekly_report(monthly_budget=5000)
            self.assertTrue(wr["ok"])
            self.assertTrue(Path(wr["path"]).exists())
        finally:
            life.close()

    def test_research_ping_rejects_bad_scheme(self):
        self.assertFalse(research.ping_website("file:///C:/Windows/win.ini")["ok"])


if __name__ == "__main__":
    unittest.main()
