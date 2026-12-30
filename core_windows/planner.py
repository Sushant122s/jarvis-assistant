"""Phase C modular multi-step Hinglish/English/Hindi task planner & clarification engine.

Converts compound or ambiguous natural-language requests into explicit, permission-aware
execution steps without executing anything directly or bypassing confirmation gates.
"""

from __future__ import annotations

import re
from typing import Any

from core_windows import router

SENSITIVE_ACTIONS = frozenset({
    "make_call",
    "open_whatsapp",
    "send_sms",
    "send_email",
    "power_action",
    "memory_wipe",
    "delete_file",
})

# Only split on clear sequential connectors (avoid breaking "open youtube and play song")
_SPLIT_PAT = re.compile(
    r"\s+(?:aur\s+uske\s+baad|uske\s+baad|and\s+then|and\s+after\s+that|phir|fir|then|उसके\s+बाद|फिर)\s+",
    re.I,
)

# WhatsApp message extraction: "WhatsApp par mummy ko message bhejo ki main aa raha hoon"
_WA_HI_PAT = re.compile(
    r"(?:whatsapp|wa)\s+(?:par|pe|mein|me|on)?\s*(.+?)\s+ko\s+(?:message|msg|sandesh)\s+(?:bhejo|send\s*karo|likho|karo)\s*(?:ki|that|:)?\s*(.*)$",
    re.I,
)
_WA_HI_ALT_PAT = re.compile(
    r"^(.+?)\s+ko\s+(?:whatsapp|wa)\s+(?:par|pe|mein|me)?\s*(?:message|msg|sandesh)\s+(?:bhejo|send\s*karo|likho|karo)\s*(?:ki|that|:)?\s*(.*)$",
    re.I,
)
_WA_EN_PAT = re.compile(
    r"(?:send|message)\s+(?:a\s+)?(?:whatsapp|wa)?\s*(?:message|msg)?\s*(?:to|on\s+whatsapp\s+to)\s+(.+?)\s+(?:saying|that|message|:)\s+(.+)$",
    re.I,
)

# Call contact extraction: "Papa ji ko phone lagao" / "call Rahul"
_CALL_HI_PAT = re.compile(
    r"^(.+?)\s+ko\s+(?:phone\s*lagao|call\s*lagao|call\s*karo|phone\s*karo|call|dial)$",
    re.I,
)
_CALL_EN_PAT = re.compile(r"^(?:call|dial|phone)\s+(.+)$", re.I)

# Brightness extraction: "phone ki brightness kam kar do" / "brightness 40"
_BRIGHT_LEVEL_PAT = re.compile(r"\bbrightness\s*(?:set|to|ko)?\s*(\d{1,3})\s*%?\b", re.I)
_BRIGHT_UP_PAT = re.compile(r"\bbrightness\b.*\b(up|badhao|badha|tez|increase|zyada|high)\b", re.I)
_BRIGHT_DOWN_PAT = re.compile(r"\bbrightness\b.*\b(down|kam|low|decrease|ghatao)\b", re.I)

_BARE_CALL_PAT = re.compile(r"^(?:phone\s*lagao|call\s*karo|call\s*lagao|dial\s*karo|call)$", re.I)
_BARE_WA_PAT = re.compile(r"^(?:whatsapp\s*(?:par|pe)?\s*)?(?:message|msg)\s*(?:bhejo|send\s*karo|likho)$", re.I)
_BARE_SONG_PAT = re.compile(r"^(?:koi\s+|ek\s+)?(?:gaana|song|music)\s*(?:chalao|chala|bajao|baja|play|sunao)$", re.I)
_BARE_ALARM_PAT = re.compile(r"^(?:ek\s+)?alarm\s*(?:lagao|set\s*karo|banao|set)$", re.I)


def is_sensitive_action(action_name: str | None) -> bool:
    return bool(action_name and action_name in SENSITIVE_ACTIONS)


def split_steps(text: str) -> list[str]:
    """Split a compound Hinglish/English/Hindi command into ordered step strings."""
    raw = (text or "").strip()
    if not raw:
        return []
    parts = [p.strip(" ,.;") for p in _SPLIT_PAT.split(raw) if p.strip(" ,.;")]
    return parts if parts else [raw]


def _clean_lead(text: str) -> str:
    return re.sub(r"^(?:hey\s+)?(?:jarvis|friday|bhai|yaar|please|bro|zara)[\s,]+", "", text.strip(), flags=re.I).strip()


def extract_whatsapp_message(text: str) -> dict[str, Any] | None:
    """Extract contact and message body from Hindi/Hinglish/English WhatsApp phrasing."""
    clean = _clean_lead(text)
    for pat in (_WA_HI_PAT, _WA_HI_ALT_PAT, _WA_EN_PAT):
        m = pat.search(clean)
        if m:
            contact = m.group(1).strip(" ,.")
            message = m.group(2).strip(" ,.")
            if contact:
                return {"contact": contact, "message": message}
    return None


def extract_call_target(text: str) -> dict[str, Any] | None:
    """Extract target name/number from Hinglish or English call phrasing."""
    clean = _clean_lead(text)
    if _BARE_CALL_PAT.match(clean):
        return None
    m = _CALL_HI_PAT.match(clean)
    if m:
        who = m.group(1).strip(" ,.")
        if who and len(who) >= 2:
            return {"contact": who}
    m2 = _CALL_EN_PAT.match(clean)
    if m2:
        who = m2.group(1).strip(" ,.")
        if who and who.lower() not in ("karo", "lagao", "me", "back") and len(who) >= 2:
            return {"contact": who}
    return None


def extract_brightness_cmd(text: str) -> dict[str, Any] | None:
    lower = (text or "").lower()
    if "brightness" not in lower:
        return None
    m = _BRIGHT_LEVEL_PAT.search(lower)
    if m:
        return {"level": max(0, min(100, int(m.group(1))))}
    if _BRIGHT_UP_PAT.search(lower):
        return {"delta": 20}
    if _BRIGHT_DOWN_PAT.search(lower):
        return {"delta": -20}
    return None


def detect_clarification(text: str) -> str | None:
    """Return a concise Hinglish clarification question if critical slots are missing."""
    clean = _clean_lead(text).strip(" .?!,")
    if not clean:
        return None
    if _BARE_CALL_PAT.match(clean):
        return "Kisko call lagana hai — contact ka naam ya number batao."
    if _BARE_WA_PAT.match(clean):
        return "WhatsApp par kisko message bhejna hai aur kya likhna hai?"
    wa = extract_whatsapp_message(clean)
    if wa and not wa["message"]:
        return f"{wa['contact']} ko WhatsApp par kya message bhejna hai?"
    if _BARE_SONG_PAT.match(clean):
        return "Kaunsa gaana ya artist play karna hai?"
    if _BARE_ALARM_PAT.match(clean):
        return "Kitne baje ka alarm lagana hai?"
    return None


def build_plan(
    text: str,
    current_mood: str = "normal",
    persona: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a structured, permission-aware execution plan for single or multi-step requests."""
    raw = (text or "").strip()
    if not raw:
        return {
            "ok": True,
            "raw": "",
            "multi_step": False,
            "needs_clarification": True,
            "clarification": "Kuch bolo ya type karo — main ready hoon.",
            "requires_confirm": False,
            "steps": [],
        }

    chunks = split_steps(raw)
    steps: list[dict[str, Any]] = []
    any_confirm = False
    first_clarification: str | None = None

    for idx, chunk in enumerate(chunks, start=1):
        clar = detect_clarification(chunk)
        if clar:
            if first_clarification is None:
                first_clarification = clar
            steps.append({
                "index": idx,
                "text": chunk,
                "intent": "clarify",
                "action": None,
                "args": {},
                "requires_confirm": False,
                "status": "needs_clarification",
                "clarification": clar,
            })
            continue

        wa = extract_whatsapp_message(chunk)
        if wa:
            any_confirm = True
            steps.append({
                "index": idx,
                "text": chunk,
                "intent": "task",
                "action": "open_whatsapp",
                "args": wa,
                "requires_confirm": True,
                "status": "awaiting_confirmation",
                "clarification": None,
            })
            continue

        call_t = extract_call_target(chunk)
        if call_t:
            any_confirm = True
            steps.append({
                "index": idx,
                "text": chunk,
                "intent": "task",
                "action": "make_call",
                "args": call_t,
                "requires_confirm": True,
                "status": "awaiting_confirmation",
                "clarification": None,
            })
            continue

        br = extract_brightness_cmd(chunk)
        if br:
            steps.append({
                "index": idx,
                "text": chunk,
                "intent": "task",
                "action": "set_brightness",
                "args": br,
                "requires_confirm": False,
                "status": "planned",
                "clarification": None,
            })
            continue

        routed = router.route_input(chunk, current_mood=current_mood, persona=persona)
        act = routed.get("action") or {}
        act_name = act.get("name")
        act_args = act.get("args") or {}
        need_conf = is_sensitive_action(act_name)
        if need_conf:
            any_confirm = True
        steps.append({
            "index": idx,
            "text": chunk,
            "intent": routed.get("intent", "chat"),
            "action": act_name,
            "args": act_args,
            "requires_confirm": need_conf,
            "status": "awaiting_confirmation" if need_conf else "planned",
            "clarification": None,
        })

    return {
        "ok": True,
        "raw": raw,
        "multi_step": len(steps) > 1,
        "needs_clarification": first_clarification is not None,
        "clarification": first_clarification,
        "requires_confirm": any_confirm,
        "steps": steps,
    }
