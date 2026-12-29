"""Free real-time multilingual translator (MyMemory API, zero key) + local Hinglish fallback."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

_LANG_ALIASES = {
    "en": "en", "english": "en", "angrezi": "en",
    "hi": "hi", "hindi": "hi",
    "es": "es", "spanish": "es",
    "fr": "fr", "french": "fr",
    "de": "de", "german": "de",
    "ja": "ja", "japanese": "ja",
    "ar": "ar", "arabic": "ar",
    "bn": "bn", "bengali": "bn",
    "ta": "ta", "tamil": "ta",
    "te": "te", "telugu": "te",
    "mr": "mr", "marathi": "mr",
}

_LOCAL_PHRASES = {
    ("hello", "hi"): "Namaste",
    ("thank you", "hi"): "Dhanyawad",
    ("good morning", "hi"): "Suprabhat",
    ("good night", "hi"): "Shubh ratri",
    ("how are you", "hi"): "Aap kaise hain?",
    ("namaste", "en"): "Hello",
    ("dhanyawad", "en"): "Thank you",
    ("kya haal hai", "en"): "How are you?",
}


def resolve_lang(code: str, default: str = "hi") -> str:
    return _LANG_ALIASES.get((code or "").strip().lower(), default)


def translate_text(text: str, target_lang: str = "hi", source_lang: str = "auto") -> dict[str, Any]:
    """Translate text via free MyMemory API with offline dictionary fallback."""
    clean = (text or "").strip()
    if not clean:
        return {"ok": False, "error": "Text is required."}
    tgt = resolve_lang(target_lang, "hi")
    src_raw = (source_lang or "auto").strip().lower()
    src = "en" if src_raw == "auto" and all(ord(c) < 128 for c in clean) else (resolve_lang(src_raw, "hi") if src_raw != "auto" else "hi")

    if src == tgt:
        return {"ok": True, "source": src, "target": tgt, "translated": clean, "engine": "identity"}

    hit = _LOCAL_PHRASES.get((clean.lower(), tgt))
    if hit:
        return {"ok": True, "source": src, "target": tgt, "translated": hit, "engine": "local_dict"}

    try:
        q = urllib.parse.quote(clean[:450])
        pair = urllib.parse.quote(f"{src}|{tgt}")
        url = f"https://api.mymemory.translated.net/get?q={q}&langpair={pair}"
        req = urllib.request.Request(url, headers={"User-Agent": "JarvisTranslator/1.0"})
        with urllib.request.urlopen(req, timeout=7) as r:
            data = json.loads(r.read().decode("utf-8"))
        translated = str(data.get("responseData", {}).get("translatedText", "")).strip()
        if not translated:
            return {"ok": False, "error": "Empty translation returned."}
        return {"ok": True, "source": src, "target": tgt, "translated": translated, "engine": "mymemory"}
    except Exception:
        return {"ok": False, "error": "Translation service offline (check internet)."}
