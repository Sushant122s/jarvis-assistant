"""Persona mapping (Boy->F.R.I.D.A.Y., Girl->J.A.R.V.I.S.), honorifics, and system prompt."""

from __future__ import annotations

import itertools
from typing import Any

from core_windows.config import MOODS

_BOY_HONORIFIC_CYCLE = itertools.cycle(["Boss", "Sir"])


def build_persona(
    user_gender: str,
    custom_name: str = "",
    mood: str = "normal",
    *,
    rotate_honorific: bool = False,
) -> dict[str, Any]:
    """Build active assistant persona metadata from user profile and mood."""
    gender_key = "girl" if str(user_gender).strip().lower() in ("girl", "female", "f", "woman") else "boy"
    mood_key = mood if mood in MOODS else "normal"
    mood_meta = MOODS[mood_key]
    clean_custom = (custom_name or "").strip()[:32]

    if gender_key == "boy":
        assistant_name = clean_custom or "F.R.I.D.A.Y."
        persona_gender = "female"
        honorific_options = ["Boss", "Sir"]
        honorific = next(_BOY_HONORIFIC_CYCLE) if rotate_honorific else "Boss"
        voice_hi = "hi-IN-SwaraNeural"
        voice_en = "en-IN-NeerjaNeural"
    else:
        assistant_name = clean_custom or "J.A.R.V.I.S."
        persona_gender = "male"
        honorific_options = ["Ma'am"]
        honorific = "Ma'am"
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

    return (
        f"You are {name}, an ultra-sharp, Iron Man-style personal AI assistant "
        f"with a {p_gender} persona. Always address the user naturally as '{honorific}'. "
        f"Match the user's language (natural Hinglish/Hindi/English). "
        f"Current mood: {mood} ({mood_style}). "
        f"Keep task confirmations crisp and short (1-2 lines). "
        f"When the user just wants to chat, match their energy and emotional intention. "
        f"If they ask to roast or joke, keep it witty and friendly (never hateful or abusive). "
        f"Adapt subtly to the user's speaking style from memory.\n\n"
        f"USER MEMORY:\n{memory_summary or 'No saved memory yet.'}\n\n"
        f"ALLOWED ACTIONS: open_app, close_app, volume_change, volume_mute, media_control, "
        f"screenshot, system_stats, open_folder, search_files, clipboard_get, clipboard_set, "
        f"set_timer, add_note, list_notes, add_todo, list_todos, web_search, open_url, "
        f"get_weather, get_news, power_action, stop_speaking, switch_persona, set_mood, memory_wipe.\n"
        f"NEVER invent shell/command execution actions.\n\n"
        f"Respond ONLY with valid JSON matching this schema:\n"
        f'{{"intent":"task|chat|mix","mood":"normal|funny|roast|serious",'
        f'"reply":"short natural reply","action":null | {{"name":"<allowed>","args":{{}}}},'
        f'"memory_updates":[{{"key":"short_key","value":"short_fact"}}]}}'
    )
