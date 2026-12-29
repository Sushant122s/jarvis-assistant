"""Safe Windows Desktop Automation: window list/focus, allowlisted hotkeys, mouse/keyboard helpers.

Uses stdlib ctypes (zero PyAutoGUI bloat). Emergency-stop aware & no destructive shortcuts.
"""

from __future__ import annotations

import ctypes
import os
import threading
from ctypes import wintypes
from typing import Any

_ALLOWED_HOTKEYS: dict[str, tuple[int, ...]] = {
    "copy": (0x11, 0x43),        # Ctrl+C
    "paste": (0x11, 0x56),       # Ctrl+V
    "cut": (0x11, 0x58),         # Ctrl+X
    "undo": (0x11, 0x5A),        # Ctrl+Z
    "select_all": (0x11, 0x41),  # Ctrl+A
    "new_tab": (0x11, 0x54),     # Ctrl+T
    "close_tab": (0x11, 0x57),   # Ctrl+W
    "switch_window": (0x12, 0x09),  # Alt+Tab
    "desktop": (0x5B, 0x44),     # Win+D
    "enter": (0x0D,),
    "escape": (0x1B,),
    "tab": (0x09,),
}

_EMERGENCY_LOCK = threading.Lock()
_BLOCKED = False


def set_emergency_block(blocked: bool) -> None:
    global _BLOCKED
    with _EMERGENCY_LOCK:
        _BLOCKED = bool(blocked)


def is_blocked() -> bool:
    with _EMERGENCY_LOCK:
        return _BLOCKED


def list_open_windows(limit: int = 20) -> list[dict[str, Any]]:
    """List visible top-level Windows with non-empty titles."""
    if os.name != "nt":
        return []
    user32 = ctypes.windll.user32
    results: list[dict[str, Any]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _cb(hwnd: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if title and len(results) < limit:
                    results.append({"hwnd": int(hwnd), "title": title[:120]})
        return True

    user32.EnumWindows(_cb, 0)
    return results


def focus_window(title_query: str, *, dry_run: bool = False) -> dict[str, Any]:
    q = (title_query or "").strip().lower()
    if not q:
        return {"ok": False, "error": "Window title query required."}
    if dry_run or os.name != "nt":
        return {"ok": True, "focused": q, "dry_run": True}
    for w in list_open_windows(50):
        if q in w["title"].lower():
            user32 = ctypes.windll.user32
            user32.ShowWindow(w["hwnd"], 9)  # SW_RESTORE
            user32.SetForegroundWindow(w["hwnd"])
            return {"ok": True, "focused": w["title"]}
    return {"ok": False, "error": f"No visible window matching '{title_query}'."}


def press_hotkey(name: str, *, dry_run: bool = False) -> dict[str, Any]:
    if is_blocked():
        return {"ok": False, "error": "Automation blocked by Emergency Stop."}
    key = (name or "").strip().lower()
    combo = _ALLOWED_HOTKEYS.get(key)
    if not combo:
        return {"ok": False, "error": f"Hotkey '{name}' not in safe allowlist."}
    if not dry_run and os.name == "nt":
        user32 = ctypes.windll.user32
        for vk in combo:
            user32.keybd_event(vk, 0, 0, 0)
        for vk in reversed(combo):
            user32.keybd_event(vk, 0, 0x0002, 0)
    return {"ok": True, "hotkey": key}


def move_and_click(x: int, y: int, *, double: bool = False, dry_run: bool = False) -> dict[str, Any]:
    if is_blocked():
        return {"ok": False, "error": "Automation blocked by Emergency Stop."}
    if x < 0 or y < 0 or x > 7680 or y > 4320:
        return {"ok": False, "error": "Coordinates out of safe bounds."}
    if not dry_run and os.name == "nt":
        user32 = ctypes.windll.user32
        user32.SetCursorPos(int(x), int(y))
        clicks = 2 if double else 1
        for _ in range(clicks):
            user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
            user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
    return {"ok": True, "x": int(x), "y": int(y), "double": double}


def scroll(delta: int = -120, *, dry_run: bool = False) -> dict[str, Any]:
    if is_blocked():
        return {"ok": False, "error": "Automation blocked by Emergency Stop."}
    amt = max(-1200, min(1200, int(delta)))
    if not dry_run and os.name == "nt":
        ctypes.windll.user32.mouse_event(0x0800, 0, 0, amt, 0)  # MOUSEEVENTF_WHEEL
    return {"ok": True, "delta": amt}
