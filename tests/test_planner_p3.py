import json
import os
import tempfile
import threading
import unittest
import urllib.request

from core_windows import config, persona, planner, router
from core_windows.server import JarvisServer


class TestTaskPlannerPhaseC(unittest.TestCase):
    def test_split_steps_hinglish_and_english(self):
        s1 = planner.split_steps(
            "Rahul ko WhatsApp par message bhejo hello aur uske baad YouTube par kesariya chalao"
        )
        self.assertEqual(len(s1), 2)
        self.assertIn("WhatsApp", s1[0])
        self.assertIn("YouTube", s1[1])

        s2 = planner.split_steps("open chrome and then check battery")
        self.assertEqual(s2, ["open chrome", "check battery"])

        # Do not break single phrase "open youtube and play kesariya"
        s3 = planner.split_steps("open youtube and play kesariya")
        self.assertEqual(len(s3), 1)

    def test_whatsapp_contact_and_message_extraction(self):
        wa = planner.extract_whatsapp_message(
            "WhatsApp par mummy ko message bhejo ki main aa raha hoon"
        )
        self.assertIsNotNone(wa)
        self.assertEqual(wa["contact"].lower(), "mummy")
        self.assertEqual(wa["message"].lower(), "main aa raha hoon")

        wa_alt = planner.extract_whatsapp_message("Rahul ko WhatsApp par message bhejo hi bro")
        self.assertIsNotNone(wa_alt)
        self.assertEqual(wa_alt["contact"], "Rahul")
        self.assertEqual(wa_alt["message"], "hi bro")

        wa_en = planner.extract_whatsapp_message("send whatsapp message to Aman saying meeting at 5")
        self.assertIsNotNone(wa_en)
        self.assertEqual(wa_en["contact"], "Aman")
        self.assertEqual(wa_en["message"], "meeting at 5")

    def test_call_target_and_brightness_extraction(self):
        c1 = planner.extract_call_target("Papa ji ko phone lagao")
        self.assertEqual(c1, {"contact": "Papa ji"})
        self.assertIsNone(planner.extract_call_target("phone lagao"))

        self.assertEqual(planner.extract_brightness_cmd("phone ki brightness kam kar do"), {"delta": -20})
        self.assertEqual(planner.extract_brightness_cmd("brightness badhao"), {"delta": 20})
        self.assertEqual(planner.extract_brightness_cmd("brightness 40"), {"level": 40})

    def test_clarifications_for_ambiguous_commands(self):
        self.assertIsNotNone(planner.detect_clarification("phone lagao"))
        self.assertIsNotNone(planner.detect_clarification("whatsapp par message bhejo"))
        self.assertIsNotNone(planner.detect_clarification("mummy ko whatsapp par message bhejo"))
        self.assertIsNotNone(planner.detect_clarification("gaana chalao"))
        self.assertIsNotNone(planner.detect_clarification("alarm lagao"))
        self.assertIsNone(planner.detect_clarification("Papa ji ko phone lagao"))

    def test_multi_step_plan_and_confirmation_gate(self):
        p = persona.build_persona("unknown", "normal")
        plan = planner.build_plan(
            "Rahul ko WhatsApp par message bhejo hello aur uske baad YouTube par kesariya chalao",
            current_mood="normal",
            persona=p,
        )
        self.assertTrue(plan["ok"])
        self.assertTrue(plan["multi_step"])
        self.assertTrue(plan["requires_confirm"])
        self.assertFalse(plan["needs_clarification"])
        self.assertEqual(len(plan["steps"]), 2)
        self.assertEqual(plan["steps"][0]["action"], "open_whatsapp")
        self.assertTrue(plan["steps"][0]["requires_confirm"])
        self.assertEqual(plan["steps"][0]["status"], "awaiting_confirmation")
        self.assertEqual(plan["steps"][1]["action"], "web_search")
        self.assertFalse(plan["steps"][1]["requires_confirm"])

    def test_neutral_empty_route_is_gender_neutral(self):
        p_neutral = persona.build_persona("unknown", "normal")
        r = router.route_input("", current_mood="normal", persona=p_neutral)
        self.assertNotIn("sun rahi", r["local_reply"])
        self.assertNotIn("sun raha", r["local_reply"])
        self.assertIn("ready", r["local_reply"].lower())

        p_boy = persona.build_persona("boy", "normal")
        r_boy = router.route_input("", current_mood="normal", persona=p_boy)
        self.assertIn("sun rahi", r_boy["local_reply"])

        p_girl = persona.build_persona("girl", "normal")
        r_girl = router.route_input("", current_mood="normal", persona=p_girl)
        self.assertIn("sun raha", r_girl["local_reply"])

    def test_plan_api_endpoint(self):
        tmp = tempfile.TemporaryDirectory()
        old = os.environ.get("JARVIS_DATA_DIR")
        os.environ["JARVIS_DATA_DIR"] = tmp.name
        config.save_config(config.default_config())
        srv = JarvisServer(host="127.0.0.1", port=0, dry_run=True)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            url = f"http://127.0.0.1:{srv.port}/api/plan"
            data = json.dumps({"text": "Papa ji ko phone lagao"}).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(body["ok"])
                self.assertTrue(body["requires_confirm"])
                self.assertEqual(body["steps"][0]["action"], "make_call")
                self.assertEqual(body["steps"][0]["args"]["contact"], "Papa ji")
        finally:
            srv.shutdown()
            srv.close_all()
            if old is None:
                os.environ.pop("JARVIS_DATA_DIR", None)
            else:
                os.environ["JARVIS_DATA_DIR"] = old
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
