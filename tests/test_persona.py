import unittest

from core_windows import persona


class TestPersona(unittest.TestCase):
    def test_boy_gets_friday_female_boss_sir(self):
        p = persona.build_persona("boy", mood="normal")
        self.assertEqual(p["assistant_name"], "F.R.I.D.A.Y.")
        self.assertEqual(p["persona_gender"], "female")
        self.assertIn("Boss", p["honorific_options"])
        self.assertIn("Sir", p["honorific_options"])
        self.assertEqual(p["voice_hi"], "hi-IN-SwaraNeural")
        self.assertEqual(p["voice_en"], "en-IN-NeerjaNeural")
        self.assertEqual(p["accent_color"], "#00E5FF")

    def test_girl_gets_jarvis_male_maam(self):
        p = persona.build_persona("girl", mood="serious")
        self.assertEqual(p["assistant_name"], "J.A.R.V.I.S.")
        self.assertEqual(p["persona_gender"], "male")
        self.assertEqual(p["honorific"], "Ma'am")
        self.assertEqual(p["voice_hi"], "hi-IN-MadhurNeural")
        self.assertEqual(p["voice_en"], "en-IN-PrabhatNeural")
        self.assertEqual(p["accent_color"], "#FFD54F")

    def test_custom_name_and_invalid_mood_fallback(self):
        p = persona.build_persona("girl", custom_name="Nova", mood="unknown_mood")
        self.assertEqual(p["assistant_name"], "Nova")
        self.assertEqual(p["persona_gender"], "male")
        self.assertEqual(p["honorific"], "Ma'am")
        self.assertEqual(p["mood"], "normal")

    def test_mood_tuning_differs(self):
        normal = persona.build_persona("boy", mood="normal")
        funny = persona.build_persona("boy", mood="funny")
        roast = persona.build_persona("boy", mood="roast")
        serious = persona.build_persona("boy", mood="serious")
        self.assertEqual(funny["accent_color"], "#B388FF")
        self.assertEqual(roast["accent_color"], "#FF3D00")
        self.assertNotEqual(funny["voice_rate"], serious["voice_rate"])
        self.assertNotEqual(normal["voice_pitch"], roast["voice_pitch"])

    def test_system_prompt_contains_persona_and_memory(self):
        p = persona.build_persona("boy", mood="roast")
        prompt = persona.build_system_prompt(p, "User loves cricket and chai.")
        self.assertIn("F.R.I.D.A.Y.", prompt)
        self.assertIn("Boss", prompt)
        self.assertIn("cricket", prompt)
        self.assertIn("roast", prompt.lower())

    def test_unknown_gender_never_assumes_sir_or_maam(self):
        p = persona.build_persona("unknown", mood="normal", user_name="Sushant")
        self.assertEqual(p["persona_gender"], "neutral")
        self.assertEqual(p["honorific"], "Sushant")
        prompt = persona.build_system_prompt(p, "")
        self.assertIn("NEVER call them 'Sir', 'Boss', or 'Ma'am'", prompt)


if __name__ == "__main__":
    unittest.main()
