import unittest

from core_windows import persona, router


class TestRouter(unittest.TestCase):
    def setUp(self):
        self.p_boy = persona.build_persona("boy", mood="normal")
        self.p_girl = persona.build_persona("girl", mood="normal")

    def test_empty_input_handled_gracefully(self):
        res = router.route_input("   ", "normal", self.p_boy)
        self.assertTrue(res["empty"])
        self.assertFalse(res["needs_llm"])
        self.assertIsNone(res["action"])
        self.assertIn("Boss", res["local_reply"])

    def test_stop_and_mood_switches(self):
        stop = router.route_input("chup", "normal", self.p_boy)
        self.assertEqual(stop["action"]["name"], "stop_speaking")

        roast = router.route_input("roast mode on karo", "normal", self.p_boy)
        self.assertEqual(roast["mood"], "roast")
        self.assertTrue(roast["mood_changed"])

        serious = router.route_input("serious ho jao", "funny", self.p_girl)
        self.assertEqual(serious["mood"], "serious")
        self.assertIn("Ma'am", serious["local_reply"])

    def test_persona_switch_detected(self):
        sw = router.route_input("main ladki hoon", "normal", self.p_boy)
        self.assertEqual(sw["action"]["name"], "switch_persona")
        self.assertEqual(sw["action"]["args"]["user_gender"], "girl")

    def test_task_commands(self):
        vol = router.route_input("volume badhao", "normal", self.p_boy)
        self.assertEqual(vol["intent"], "task")
        self.assertEqual(vol["action"]["name"], "volume_change")
        self.assertGreater(vol["action"]["args"]["delta"], 0)

        app = router.route_input("chrome kholo", "normal", self.p_boy)
        self.assertEqual(app["action"]["name"], "open_app")
        self.assertEqual(app["action"]["args"]["app"], "chrome")

        shot = router.route_input("screenshot lo", "normal", self.p_boy)
        self.assertEqual(shot["action"]["name"], "screenshot")

        pwr = router.route_input("laptop shutdown karo", "normal", self.p_boy)
        self.assertEqual(pwr["action"]["name"], "power_action")
        self.assertEqual(pwr["action"]["args"]["action"], "shutdown")

        timer = router.route_input("5 minute timer lagao", "normal", self.p_boy)
        self.assertEqual(timer["action"]["name"], "set_timer")
        self.assertEqual(timer["action"]["args"]["seconds"], 300)

        stats = router.route_input("battery aur cpu batao", "normal", self.p_boy)
        self.assertEqual(stats["action"]["name"], "system_stats")

    def test_mix_intent_mood_and_task(self):
        res = router.route_input("yaar dimaag kharab hai, ek mast gaana baja de", "normal", self.p_boy)
        self.assertEqual(res["intent"], "mix")
        self.assertEqual(res["mood"], "serious")
        self.assertEqual(res["action"]["name"], "web_search")

    def test_chat_intent_and_mood_detection(self):
        sad = router.route_input("aaj bahut tension ho rahi hai", "normal", self.p_boy)
        self.assertEqual(sad["intent"], "chat")
        self.assertEqual(sad["mood"], "serious")
        self.assertTrue(sad["needs_llm"])

        roast = router.route_input("bhai mujhe roast kar", "normal", self.p_boy)
        self.assertEqual(roast["mood"], "roast")
        self.assertTrue(roast["needs_llm"])

        funny = router.route_input("bore ho raha hoon koi joke sunao", "normal", self.p_boy)
        self.assertEqual(funny["mood"], "funny")
        self.assertTrue(funny["needs_llm"])

    def test_format_task_reply_moods(self):
        roast_bat = router.format_task_reply(
            "CPU 80%, RAM 88%, Battery 18%.",
            "system_stats",
            "roast",
            "Boss",
            {"battery_percent": 18, "ram_percent": 88},
        )
        self.assertIn("charger", roast_bat.lower())

        funny = router.format_task_reply("Chrome khol diya.", "open_app", "funny", "Boss")
        self.assertIn("Haazir", funny)

        serious = router.format_task_reply("Chrome khol diya.", "open_app", "serious", "Ma'am")
        self.assertTrue(serious.startswith("Done, Ma'am."))

        normal = router.format_task_reply("Chrome khol diya.", "open_app", "normal", "Boss")
        self.assertEqual(normal, "Chrome khol diya. (Boss)")

    def test_rich_chat_engine_no_gemini_nag(self):
        for mood in ("normal", "funny", "roast", "serious"):
            r = router.route_input("hello", mood, self.p_boy)
            self.assertNotIn("gemini", r["local_reply"].lower())
        roast = router.route_input("mujhe roast kar", "normal", self.p_boy)
        self.assertEqual(roast["mood"], "roast")
        self.assertNotIn("gemini", roast["local_reply"].lower())
        joke = router.route_input("koi joke sunao", "funny", self.p_girl)
        self.assertIn("Ma'am", joke["local_reply"])
        self.assertNotIn("gemini", joke["local_reply"].lower())

    def test_v11_voice_triggers(self):
        cur = router.route_input("100 usd to inr", "normal", self.p_boy)
        self.assertEqual(cur["action"]["name"], "convert_currency")
        self.assertEqual(cur["action"]["args"]["amount"], 100.0)
        self.assertEqual(router.route_input("bitcoin price", "normal", self.p_boy)["action"]["name"], "crypto_price")
        self.assertEqual(router.route_input("translate hello to hindi", "normal", self.p_boy)["action"]["name"], "translate_text")
        self.assertEqual(router.route_input("who is Nikola Tesla", "normal", self.p_boy)["action"]["name"], "wiki_summary")
        self.assertEqual(router.route_input("spent 250 on chai", "normal", self.p_boy)["action"]["name"], "add_expense")
        self.assertEqual(router.route_input("diary mein likho mast din tha", "normal", self.p_boy)["action"]["name"], "add_diary")
        self.assertEqual(router.route_input("weekly report banao", "normal", self.p_boy)["action"]["name"], "weekly_report")
        self.assertEqual(router.route_input("research quantum computing", "normal", self.p_boy)["action"]["name"], "research_topic")


if __name__ == "__main__":
    unittest.main()
