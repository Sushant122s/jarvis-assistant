"""Offline Hinglish/English intent router (task / chat / mix) and mood detector."""

from __future__ import annotations

import re
from typing import Any

from core_windows.chat_engine import smart_chat_reply

_STOP_WORDS = {"stop", "chup", "ruko", "bas", "quiet", "silence", "shut up", "band karo bolna"}

_MOOD_EXPLICIT = [
    ("roast", re.compile(r"\b(roast mode|roast mode on|beizzati mode)\b", re.I)),
    ("funny", re.compile(r"\b(funny mode|majakiya mode|comedy mode|masti mode|joke mode)\b", re.I)),
    ("serious", re.compile(r"\b(serious mode|serious ho jao|serious bano|focus mode|calm mode)\b", re.I)),
    ("normal", re.compile(r"\b(normal mode|default mode|reset mood|normal ho jao)\b", re.I)),
]

_MOOD_CUES = [
    ("serious", re.compile(r"\b(tension|stress|sad|dukhi|dimaag kharab|dimag kharab|pareshan|thak gaya|thak gayi|depressed|bura lag|exam|urgent|important)\b", re.I)),
    ("roast", re.compile(r"\b(roast|aukad|aukaat|bakwas|beizzat|savage|troll)\b", re.I)),
    ("funny", re.compile(r"\b(bore|bored|joke|chutkula|hasao|hansao|funny|masti|bakchodi|haha|lol)\b", re.I)),
]

_APP_ALIASES = [
    "chrome", "edge", "notepad", "calculator", "calc", "explorer", "file explorer",
    "vscode", "vs code", "code", "terminal", "cmd", "powershell", "settings", "spotify", "paint",
]


def _honorific(persona: dict[str, Any] | None) -> str:
    return persona.get("honorific", "Boss") if persona else "Boss"


def _assistant_name(persona: dict[str, Any] | None) -> str:
    return persona.get("assistant_name", "F.R.I.D.A.Y.") if persona else "F.R.I.D.A.Y."


def _mood_switch_reply(mood: str, honorific: str) -> str:
    replies = {
        "normal": f"Normal mode active, {honorific}. Clean, sharp, ready.",
        "funny": f"Majakiya mode unlocked, {honorific}! Ab full masti chalegi.",
        "roast": f"Roast mode ON, {honorific}. Dil thaam lijiye — sach kadwa hone wala hai.",
        "serious": f"Serious mode active, {honorific}. Seedhi baat, full focus.",
    }
    return replies.get(mood, replies["normal"])


def _mood_ack_prefix(mood: str, honorific: str) -> str:
    if mood == "serious":
        return f"Samajh sakti hoon, {honorific} — tension kam karo. "
    if mood == "roast":
        return f"Chaliye {honorific}, ek free reality check ke saath — "
    if mood == "funny":
        return f"Full vibe mode, {honorific}! "
    return ""


def _offline_chat_reply(mood: str, honorific: str, name: str, text: str = "") -> str:
    return smart_chat_reply(text, mood, honorific, name)


def format_task_reply(
    summary: str,
    action_name: str,
    mood: str,
    honorific: str,
    action_data: dict[str, Any] | None = None,
) -> str:
    """Wrap factual task results in crisp mood-matched Iron Man Hinglish flavor."""
    data = action_data or {}
    clean = (summary or "Done.").strip()
    m = mood if mood in ("normal", "funny", "roast", "serious") else "normal"

    if m == "normal":
        return f"{clean} ({honorific})"

    if m == "serious":
        return f"Done, {honorific}. {clean}"

    if m == "funny":
        if action_name == "system_stats":
            return f"Le {honorific}, laptop ka X-ray: {clean} Abhi tak zinda hai, tension mat lo!"
        if action_name == "screenshot":
            return f"Click! Ekdum filmy pose pakda hai, {honorific}. {clean}"
        if action_name == "open_app":
            return f"Haazir hai {honorific}! {clean} Kaam bhi kar lena thoda."
        return f"Jadoo ho gaya, {honorific}! {clean}"

    # m == "roast"
    if action_name == "system_stats":
        bat = data.get("battery_percent")
        ram = data.get("ram_percent") or 0
        if bat is not None and bat <= 25:
            return f"{clean} — {honorific}, charger laga lo warna mera glow aur tumhara laptop dono so jayenge!"
        if ram >= 75:
            return f"{clean} — {honorific}, itne tabs/apps khol rakhe hain ki bechari RAM roti maang rahi hai!"
        return f"{clean} — {honorific}, laptop toh fit hai, bas kaam ki speed bhi match kar lo!"
    if action_name == "screenshot":
        return f"{clean} — {honorific}, saboot save ho gaya, ab bolna mat maine nahi kiya!"
    if action_name == "volume_change":
        return f"{clean} — {honorific}, padosiyon ko bhi DJ night mein invite kar lo!"
    if action_name == "open_app":
        return f"{clean} — {honorific}, ek aur tab? Phir bolna laptop slow kyun hai!"
    return f"{clean} — ho gaya {honorific}, ab khush?"


def _parse_timer_seconds(lower: str) -> int | None:
    m = re.search(r"(\d+)\s*(second|sec|seconds|minute|min|minutes|hour|hr|hours|ghanta|ghante)\b", lower)
    if not m:
        return None
    val = int(m.group(1))
    unit = m.group(2)
    if unit.startswith(("hour", "hr", "ghant")):
        return val * 3600
    if unit.startswith(("min",)):
        return val * 60
    return val


def _extract_task(text: str, lower: str) -> dict[str, Any] | None:
    # Stop / interrupt
    if lower in _STOP_WORDS:
        return {"name": "stop_speaking", "args": {}}

    # Persona switch
    if re.search(r"\b(main ladki hoon|i am a girl|switch to jarvis|male mode|jarvis ban jao)\b", lower):
        return {"name": "switch_persona", "args": {"user_gender": "girl"}}
    if re.search(r"\b(main ladka hoon|i am a boy|switch to friday|female mode|friday ban jao)\b", lower):
        return {"name": "switch_persona", "args": {"user_gender": "boy"}}

    # Power actions
    if re.search(r"\b(shutdown|shut down|band karo laptop|laptop band)\b", lower):
        return {"name": "power_action", "args": {"action": "shutdown"}}
    if re.search(r"\b(restart|reboot)\b", lower):
        return {"name": "power_action", "args": {"action": "restart"}}
    if re.search(r"\b(sleep|so jao laptop)\b", lower):
        return {"name": "power_action", "args": {"action": "sleep"}}
    if re.search(r"\b(lock laptop|screen lock|lock screen|lock kar|lock pc)\b", lower):
        return {"name": "power_action", "args": {"action": "lock"}}

    # Voice-triggered v1.1.0 tools: currency, crypto, translate, wiki, expense, diary, weekly report, research
    m_cur = re.search(r"(\d+(?:\.\d+)?)\s*(usd|dollar|dollars|eur|euro|gbp|pound|inr|rupee|rupees)\s*(?:to|in|mein|kitne)?\s*(inr|rupee|rupees|usd|dollar|eur|gbp)?", lower)
    if m_cur and ("to " in lower or "in " in lower or "kitne" in lower or "convert" in lower or "mein" in lower):
        cur_map = {"dollar": "USD", "dollars": "USD", "usd": "USD", "euro": "EUR", "eur": "EUR", "pound": "GBP", "gbp": "GBP", "rupee": "INR", "rupees": "INR", "inr": "INR"}
        fc = cur_map.get(m_cur.group(2), "USD")
        tc = cur_map.get(m_cur.group(3) or ("INR" if fc != "INR" else "USD"), "INR")
        return {"name": "convert_currency", "args": {"amount": float(m_cur.group(1)), "from": fc, "to": tc}}

    if re.search(r"\b(bitcoin|btc|ethereum|eth|crypto)\b.*\b(price|rate|kitna|value)?\b", lower):
        coin = "ethereum" if ("ethereum" in lower or re.search(r"\beth\b", lower)) else "bitcoin"
        return {"name": "crypto_price", "args": {"coin": coin, "vs": "inr"}}

    m_tr = re.match(r"^translate\s+(.+?)\s+(?:to|in|mein)\s+(hindi|english|spanish|french|german|japanese|arabic|bengali|tamil|telugu|marathi)$", text.strip(), re.I)
    if m_tr:
        return {"name": "translate_text", "args": {"text": m_tr.group(1).strip(), "target": m_tr.group(2).strip().lower()}}

    m_wiki = re.match(r"^(?:who is|what is|wiki|wikipedia)\s+(.+)$", text.strip(), re.I)
    if m_wiki and len(m_wiki.group(1).strip()) >= 2:
        return {"name": "wiki_summary", "args": {"topic": m_wiki.group(1).strip(" ?.!")}}

    m_exp = re.search(r"\b(?:spent|kharch(?:\s+kiye)?)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s*(?:on|par|for|pe)?\s*(.*)$", text.strip(), re.I)
    if m_exp:
        note = (m_exp.group(2) or "general").strip(" .!")
        return {"name": "add_expense", "args": {"amount": float(m_exp.group(1)), "category": note.split()[0].lower() if note else "general", "note": note}}

    m_diary = re.search(r"(?:diary\s*(?:mein|me)?\s*(?:likho|likh|add|save)?\s*[:\-]?\s*)(.+)", text, re.I)
    if "diary" in lower and m_diary and len(m_diary.group(1).strip()) >= 2:
        return {"name": "add_diary", "args": {"text": m_diary.group(1).strip()}}

    if re.search(r"\b(weekly report|productivity report)\b", lower):
        return {"name": "weekly_report", "args": {}}

    m_res = re.match(r"^(?:research|report on)\s+(.+)$", text.strip(), re.I)
    if m_res and len(m_res.group(1).strip()) >= 2:
        return {"name": "research_topic", "args": {"topic": m_res.group(1).strip(" ?.!")}}

    # Screenshot
    if re.search(r"\b(screenshot|screen shot|capture screen)\b", lower):
        return {"name": "screenshot", "args": {}}

    # Volume & media
    if re.search(r"\b(mute|unmute|awaaz band|sound off)\b", lower):
        return {"name": "volume_mute", "args": {}}
    m_vol = re.search(r"volume\s*(?:set\s*|to\s*|ko\s*)?(\d{1,3})\s*%?", lower)
    if m_vol:
        return {"name": "volume_change", "args": {"set_level": max(0, min(100, int(m_vol.group(1))))}}
    if re.search(r"\b(volume|awaaz|sound)\b.*\b(up|badhao|badha|tez|increase|zyada)\b|\b(vol\+)\b", lower):
        return {"name": "volume_change", "args": {"delta": 10}}
    if re.search(r"\b(volume|awaaz|sound)\b.*\b(down|kam|dhire|decrease|low)\b|\b(vol-)\b", lower):
        return {"name": "volume_change", "args": {"delta": -10}}
    if re.search(r"\b(next song|next track|agla gaana|skip song)\b", lower):
        return {"name": "media_control", "args": {"action": "next"}}
    if re.search(r"\b(previous song|prev track|pichla gaana)\b", lower):
        return {"name": "media_control", "args": {"action": "prev"}}
    if re.search(r"\b(play pause|pause music|pause song|resume music)\b", lower):
        return {"name": "media_control", "args": {"action": "play_pause"}}

    # Timer
    if "timer" in lower or "alarm" in lower:
        secs = _parse_timer_seconds(lower) or 60
        return {"name": "set_timer", "args": {"seconds": secs, "label": "Jarvis Timer"}}

    # System stats
    if re.search(r"\b(battery|cpu|ram|disk|system stats|system status|status batao|health)\b", lower):
        return {"name": "system_stats", "args": {}}

    # Music / YouTube / Google search
    if re.search(r"\b(gaana|song|music)\b.*\b(baja|chala|play|laga)\b|\bplay\s+", lower):
        query = re.sub(r"\b(yaar|bhai|please|ek|mast|koi|gaana|song|music|baja|chala|play|laga|de|do|dimaag|kharab|hai|aur)\b", " ", text, flags=re.I)
        query = re.sub(r"\s+", " ", query).strip(" ,.!") or "trending hindi songs"
        return {"name": "web_search", "args": {"engine": "youtube", "query": query}}

    m_yt = re.search(r"(?:youtube\s*(?:par|pe|search|mein)?\s*)(.+)", lower)
    if m_yt and ("search" in lower or "chala" in lower or "baja" in lower or "kholo" in lower or "play" in lower):
        q = re.sub(r"\b(search|chala|chalao|baja|bajao|kholo|play|karo|kar|de|do)\b", "", m_yt.group(1)).strip(" ,.!")
        return {"name": "web_search", "args": {"engine": "youtube", "query": q or "music"}}

    m_g = re.search(r"(?:google\s*(?:par|pe|search|mein)?\s*)(.+)", lower)
    if m_g:
        q = re.sub(r"\b(search|karo|kar|de|do)\b", "", m_g.group(1)).strip(" ,.!")
        if q:
            return {"name": "web_search", "args": {"engine": "google", "query": q}}

    # Weather / News
    if re.search(r"\b(weather|mausam|temperature|barish)\b", lower):
        return {"name": "get_weather", "args": {}}
    if re.search(r"\b(news|khabar|headlines|taaza khabar)\b", lower):
        return {"name": "get_news", "args": {}}

    # Notes & Todos
    if re.search(r"\b(notes dikhao|list notes|show notes|mere notes)\b", lower):
        return {"name": "list_notes", "args": {}}
    m_note = re.search(r"(?:note\s*(?:save|add|likh|likho|bana|banao)?\s*[:\-]?\s*)(.+)", text, re.I)
    if re.search(r"\b(note)\b", lower) and m_note and len(m_note.group(1).strip()) >= 2:
        cleaned = re.sub(r"^(save|add|likh|likho|karo|kar|ye|yeh)\s+", "", m_note.group(1).strip(), flags=re.I)
        if cleaned:
            return {"name": "add_note", "args": {"text": cleaned}}

    if re.search(r"\b(todo dikhao|list todo|show todos|tasks dikhao)\b", lower):
        return {"name": "list_todos", "args": {}}
    m_todo = re.search(r"(?:todo|to-do|task)\s*(?:add|bana|banao|likh|likho)?\s*[:\-]?\s*(.+)", text, re.I)
    if re.search(r"\b(todo|to-do)\b", lower) and m_todo and len(m_todo.group(1).strip()) >= 2:
        return {"name": "add_todo", "args": {"text": m_todo.group(1).strip()}}

    # Clipboard
    if re.search(r"\b(clipboard|kya copy)\b", lower):
        return {"name": "clipboard_get", "args": {}}

    # Folders
    for folder in ("downloads", "desktop", "documents", "pictures"):
        if folder in lower and re.search(r"\b(open|kholo|khol|dikhao)\b", lower):
            return {"name": "open_folder", "args": {"folder": folder}}

    # Apps open / close
    is_close = bool(re.search(r"\b(close|band|kill|exit)\b", lower))
    is_open = bool(re.search(r"\b(open|kholo|khol|launch|start|chala|chalao)\b", lower))
    if is_open or is_close:
        for app in _APP_ALIASES:
            if re.search(rf"\b{re.escape(app)}\b", lower):
                canonical = "vscode" if app in ("vs code", "code") else ("calculator" if app == "calc" else ("explorer" if app == "file explorer" else app))
                return {"name": "close_app" if is_close else "open_app", "args": {"app": canonical}}

    # Explicit URL open
    m_url = re.search(r"(https?://\S+)", text)
    if m_url:
        return {"name": "open_url", "args": {"url": m_url.group(1)}}

    return None


def route_input(
    text: str,
    current_mood: str = "normal",
    persona: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify user text into TASK / CHAT / MIX and detect mood & local action."""
    raw = (text or "").strip()
    honorific = _honorific(persona)
    name = _assistant_name(persona)
    mood = current_mood if current_mood in ("normal", "funny", "roast", "serious") else "normal"

    if not raw:
        p_gender = (persona or {}).get("persona_gender", "neutral")
        if p_gender == "female":
            empty_msg = f"Boliye {honorific}, main sun rahi hoon."
        elif p_gender == "male":
            empty_msg = f"Boliye {honorific}, main sun raha hoon."
        else:
            empty_msg = f"Boliye {honorific}, main ready hoon."
        return {
            "empty": True,
            "intent": "chat",
            "mood": mood,
            "mood_changed": False,
            "action": None,
            "local_reply": empty_msg,
            "needs_llm": False,
        }

    lower = raw.lower().strip(" .,!?;:")
    mood_changed = False

    # 1. Explicit mood switch
    for target_mood, pat in _MOOD_EXPLICIT:
        if pat.search(lower):
            mood = target_mood
            mood_changed = True
            return {
                "empty": False,
                "intent": "task",
                "mood": mood,
                "mood_changed": mood_changed,
                "action": {"name": "set_mood", "args": {"mood": target_mood}},
                "local_reply": _mood_switch_reply(target_mood, honorific),
                "needs_llm": False,
            }

    # 2. Implicit mood cue detection
    detected_mood = mood
    cue_hit = False
    for cue_mood, pat in _MOOD_CUES:
        if pat.search(lower):
            detected_mood = cue_mood
            cue_hit = True
            break

    # 3. Extract task action
    action = _extract_task(raw, lower)

    if action is not None:
        if cue_hit:
            # MIX: mood/emotional cue + executable task
            return {
                "empty": False,
                "intent": "mix",
                "mood": detected_mood,
                "mood_changed": detected_mood != mood,
                "action": action,
                "local_reply": _mood_ack_prefix(detected_mood, honorific),
                "needs_llm": False,
            }
        # Pure TASK
        return {
            "empty": False,
            "intent": "task",
            "mood": detected_mood,
            "mood_changed": False,
            "action": action,
            "local_reply": None,
            "needs_llm": False,
        }

    # 4. Pure CHAT
    return {
        "empty": False,
        "intent": "chat",
        "mood": detected_mood,
        "mood_changed": detected_mood != mood,
        "action": None,
        "local_reply": _offline_chat_reply(detected_mood, honorific, name, raw),
        "needs_llm": True,
    }
