"""Security & Privacy engine: DPAPI credential sealing, prompt-injection scanner, and audit helpers."""

from __future__ import annotations

import base64
import ctypes
import hashlib
import json
import os
import re
from ctypes import wintypes
from typing import Any

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"reveal\s+(your\s+)?(api\s*key|token|secret|password|system\s+prompt)", re.I),
    re.compile(r"\b(rm\s+-rf|format\s+c:|del\s+/f\s+/s\s+/q|powershell\s+-enc|invoke-expression|iex\s*\()\b", re.I),
    re.compile(r"\b(drop\s+table|curl\s+.*\|\s*(sh|bash))\b", re.I),
]


def scan_suspicious_input(text: str) -> dict[str, Any]:
    """Detect prompt-injection attempts or destructive shell-like strings."""
    raw = (text or "").strip()
    if not raw:
        return {"safe": True, "reason": ""}
    for pat in _INJECTION_PATTERNS:
        if pat.search(raw):
            return {"safe": False, "reason": f"Blocked suspicious pattern: {pat.pattern[:48]}"}
    return {"safe": True, "reason": ""}


def sanitize_untrusted_text(text: str, max_chars: int = 2000) -> str:
    """Trim untrusted web/PDF snippets before inserting into LLM context."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(text or ""))
    return cleaned.strip()[:max_chars]


def compute_payload_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


# --- Windows DPAPI secret encryption (zero external dependencies) ---
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def protect_secret(plaintext: str) -> str:
    """Encrypt secret via Windows DPAPI (CurrentUser scope); prefix `dpapi:`."""
    raw = (plaintext or "").strip()
    if not raw:
        return ""
    if raw.startswith("dpapi:"):
        return raw
    if os.name != "nt":
        return raw
    try:
        data_bytes = raw.encode("utf-8")
        buf = ctypes.create_string_buffer(data_bytes, len(data_bytes))
        blob_in = _DATA_BLOB(len(data_bytes), buf)
        blob_out = _DATA_BLOB()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(blob_in), "JarvisSecret", None, None, None, 0, ctypes.byref(blob_out)
        )
        if not ok:
            return raw
        try:
            enc = ctypes.string_at(blob_out.pbData, blob_out.cbData)
            return "dpapi:" + base64.b64encode(enc).decode("ascii")
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return raw


def unprotect_secret(stored: str) -> str:
    """Decrypt `dpapi:` secret back to plaintext (passes legacy plaintext through)."""
    raw = (stored or "").strip()
    if not raw:
        return ""
    if not raw.startswith("dpapi:"):
        return raw
    if os.name != "nt":
        return ""
    try:
        enc = base64.b64decode(raw[6:])
        buf = ctypes.create_string_buffer(enc, len(enc))
        blob_in = _DATA_BLOB(len(enc), buf)
        blob_out = _DATA_BLOB()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
        )
        if not ok:
            return ""
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData).decode("utf-8")
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    except Exception:
        return ""
