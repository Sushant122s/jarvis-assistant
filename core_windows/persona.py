"""Persona mapping (Neutral default, Boy->F.R.I.D.A.Y., Girl->J.A.R.V.I.S.), honorifics, and system prompt."""

from __future__ import annotations

import itertools
from typing import Any

from core_windows.config import MOODS

_BOY_HONORIFIC_CYCLE = itertools.cycle(["Boss", "Sir"])


def normalize_gender(raw: str | None) -> str:
    g = str(raw or "").strip().lower()
    if g in ("girl", "female", "f", "woman", "ladki"):
        return "girl"
    if g in ("boy", "male", "m", "man", "ladka"):
        return "boy"
    return "unknown"


def build_persona(
    user_gender: str,
    custom_name: str = "",
    mood: str = "normal",
    *,
    rotate_honorific: bool = False,
    user_name: str = "",
) -> dict[str, Any]:
    """Build active assistant persona metadata without assuming Sir/Ma'am when gender is unknown."""
    gender_key = normalize_gender(user_gender)
    mood_key = mood if mood in MOODS else "normal"
    mood_meta = MOODS[mood_key]
    clean_custom = (custom_name or "").strip()[:32]
    clean_user = (user_name or "").strip()[:32]

    if gender_key == "boy":
        assistant_name = clean_custom or "F.R.I.D.A.Y."
        persona_gender = "female"
        honorific_options = ["Boss", "Sir"]
        honorific = next(_BOY_HONORIFIC_CYCLE) if rotate_honorific else "Boss"
        voice_hi = "hi-IN-SwaraNeural"
        voice_en = "en-IN-NeerjaNeural"
    elif gender_key == "girl":
        assistant_name = clean_custom or "J.A.R.V.I.S."
        persona_gender = "male"
        honorific_options = ["Ma'am"]
        honorific = "Ma'am"
        voice_hi = "hi-IN-MadhurNeural"
        voice_en = "en-IN-PrabhatNeural"
    else:
        assistant_name = clean_custom or "J.A.R.V.I.S."
        persona_gender = "neutral"
        honorific_options = [clean_user or "dost"]
        honorific = clean_user or "dost"
        voice_hi = "hi-IN-MadhurNeural"
        voice_en = "en-IN-PrabhatNeural"

    return {
        "user_gender": gender_key,
        "assistant_name": assistant_name,
        "persona_gender": persona_gender,
        "honorific": honorific,
        "honorific_options": honorific_options,
        "voice_hi": voice_hi,
        "voice_en": voice_en,
        "voice_rate": mood_meta["rate"],
        "voice_pitch": mood_meta["pitch"],
        "mood": mood_key,
        "mood_label": mood_meta["label"],
        "mood_style": mood_meta["style"],
        "accent_color": mood_meta["color"],
    }


def build_system_prompt(persona: dict[str, Any], memory_summary: str) -> str:
    """Build compact system prompt for Gemini structured JSON output."""
    name = persona["assistant_name"]
    p_gender = persona["persona_gender"]
    honorific = persona["honorific"]
    mood = persona["mood"]
    mood_style = persona["mood_style"]

    if p_gender == "neutral":
        addr_rule = (
            f"The user's gender is NOT confirmed yet. NEVER call them 'Sir', 'Boss', or 'Ma'am'. "
            f"Address them naturally as '{honorific}' (or without honorific) and use gender-neutral Hindi verbs. "
            f"If they explicitly reveal being a boy/girl, return action switch_persona."
        )
    elif p_gender == "female":
        addr_rule = f"Use female self-grammar in Hindi ('kar deti hoon', 'sun rahi hoon') and call user '{honorific}'."
    else:
        addr_rule = f"Use male self-grammar in Hindi ('kar deta hoon', 'sun raha hoon') and call user '{honorific}'."

    return (
        f"You are {name}, an ultra-sharp, warm, human-like Iron Man-style personal AI assistant "
        f"with a {p_gender} persona. {addr_rule} "
        f"Understand Hindi, English, and Hinglish naturally — reply in the SAME language/style the user uses. "
        f"Automatically detect the user's emotional tone/mood and switch smoothly: "
        f"normal (crisp & helpful), funny (mood-fresh, witty banter), roast (clever friendly roast, never abusive), "
        f"serious (calm, supportive advice when user is stressed or sharing a problem). "
        f"Keep task confirmations crisp (1-2 lines). For open conversation or advice, be genuinely thoughtful and human.\n\n"
        f"USER MEMORY:\n{memory_summary or 'No saved memory yet.'}\n\n"
        f"ALLOWED ACTIONS: open_app, close_app, volume_change, volume_mute, media_control, "
        f"screenshot, system_stats, open_folder, search_files, clipboard_get, clipboard_set, "
        f"set_timer, add_note, list_notes, add_todo, list_todos, web_search, open_url, "
        f"get_weather, get_news, power_action, stop_speaking, switch_persona, set_mood, memory_wipe.\n"
        f"NEVER invent shell/command execution actions.\n\n"
        f"Respond ONLY with valid JSON matching this schema:\n"
        f'{{"intent":"task|chat|mix","mood":"normal|funny|roast|serious",'
        f'"reply":"natural reply","action":null | {{"name":"<allowed>","args":{{}}}},'
        f'"memory_updates":[{{"key":"short_key","value":"short_fact"}}]}}'
    )
