"""Typed allowlist of safe Windows actions with confirmation gates for destructive operations."""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir
from core_windows.memory import MemoryStore

ALLOWED_ACTIONS: set[str] = {
    "open_app",
    "close_app",
    "volume_change",
    "volume_mute",
    "media_control",
    "screenshot",
    "system_stats",
    "open_folder",
    "search_files",
    "clipboard_get",
    "clipboard_set",
    "set_timer",
    "add_note",
    "list_notes",
    "add_todo",
    "list_todos",
    "web_search",
    "open_url",
    "get_weather",
    "get_news",
    "power_action",
    "stop_speaking",
    "switch_persona",
    "set_mood",
    "memory_wipe",
    "convert_currency",
    "crypto_price",
    "translate_text",
    "wiki_summary",
    "add_expense",
    "add_diary",
    "weekly_report",
    "research_topic",
}

CONFIRM_REQUIRED_POWER_ACTIONS: set[str] = {"sleep", "restart", "shutdown"}

_APP_COMMANDS: dict[str, list[str]] = {
    "chrome": ["cmd", "/c", "start", "", "chrome"],
    "edge": ["cmd", "/c", "start", "", "msedge"],
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "vscode": ["cmd", "/c", "start", "", "code"],
    "terminal": ["cmd", "/c", "start", "", "wt"],
    "cmd": ["cmd", "/c", "start", "", "cmd"],
    "powershell": ["cmd", "/c", "start", "", "powershell"],
    "settings": ["cmd", "/c", "start", "", "ms-settings:"],
    "spotify": ["cmd", "/c", "start", "", "spotify:"],
    "paint": ["mspaint.exe"],
}

_PROCESS_NAMES: dict[str, str] = {
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",
    "vscode": "Code.exe",
    "spotify": "Spotify.exe",
    "paint": "mspaint.exe",
}

_VK_VOLUME_MUTE = 0xAD
_VK_VOLUME_DOWN = 0xAE
_VK_VOLUME_UP = 0xAF
_VK_MEDIA_NEXT = 0xB0
_VK_MEDIA_PREV = 0xB1
_VK_MEDIA_PLAY_PAUSE = 0xB3

_ACTIVE_TIMERS: list[dict[str, Any]] = []
_TIMERS_LOCK = threading.Lock()
_FIRED_TIMERS: list[dict[str, Any]] = []


def is_action_allowed(name: str) -> bool:
    return isinstance(name, str) and name in ALLOWED_ACTIONS


def _result(
    ok: bool,
    summary: str,
    data: dict[str, Any] | None = None,
    requires_confirm: bool = False,
    confirm_prompt: str = "",
) -> dict[str, Any]:
    return {
        "ok": ok,
        "summary": summary,
        "data": data or {},
        "requires_confirm": requires_confirm,
        "confirm_prompt": confirm_prompt,
    }


def _send_virtual_key(vk_code: int, presses: int = 1) -> None:
    if os.name != "nt":
        return
    user32 = ctypes.windll.user32
    keyeventf_keyup = 0x0002
    for _ in range(max(1, min(presses, 25))):
        user32.keybd_event(vk_code, 0, 0, 0)
        user32.keybd_event(vk_code, 0, keyeventf_keyup, 0)


def _get_system_stats() -> dict[str, Any]:
    cpu_pct = 0.0
    ram_pct = 0.0
    disk_pct = 0.0
    battery_pct: int | None = None
    battery_plugged: bool | None = None
    try:
        import psutil  # type: ignore

        cpu_pct = round(float(psutil.cpu_percent(interval=0.1)), 1)
        ram_pct = round(float(psutil.virtual_memory().percent), 1)
        disk_pct = round(float(psutil.disk_usage(str(Path.home().anchor or "C:\\")).percent), 1)
        bat = psutil.sensors_battery()
        if bat is not None:
            battery_pct = int(round(bat.percent))
            battery_plugged = bool(bat.power_plugged)
    except Exception:
        usage = shutil.disk_usage(str(Path.home().anchor or "C:\\"))
        disk_pct = round((usage.used / usage.total) * 100, 1) if usage.total else 0.0
    return {
        "cpu_percent": cpu_pct,
        "ram_percent": ram_pct,
        "disk_percent": disk_pct,
        "battery_percent": battery_pct,
        "battery_plugged": battery_plugged,
    }


def pop_fired_timers() -> list[dict[str, Any]]:
    with _TIMERS_LOCK:
        fired = list(_FIRED_TIMERS)
        _FIRED_TIMERS.clear()
        return fired


def list_active_timers() -> list[dict[str, Any]]:
    now = time.time()
    with _TIMERS_LOCK:
        alive = [t for t in _ACTIVE_TIMERS if t["ends_at"] > now]
        _ACTIVE_TIMERS[:] = alive
        return [
            {
                "id": t["id"],
                "label": t["label"],
                "remaining_seconds": max(0, int(round(t["ends_at"] - now))),
            }
            for t in alive
        ]


def _get_clipboard_text() -> str:
    if os.name != "nt":
        return ""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return (res.stdout or "").strip()[:1000]


def _set_clipboard_text(text: str) -> None:
    if os.name != "nt":
        return
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $input"],
        input=text[:2000],
        text=True,
        timeout=5,
        check=False,
    )


def _fetch_weather(city: str = "Delhi") -> dict[str, Any]:
    q = urllib.parse.quote((city or "Delhi").strip()[:60])
    geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1&format=json"
    with urllib.request.urlopen(geo_url, timeout=6) as r:
        geo = json.loads(r.read().decode("utf-8"))
    results = geo.get("results") or []
    if not results:
        raise ValueError(f"City '{city}' nahi mili")
    loc = results[0]
    lat, lon, resolved_name = loc["latitude"], loc["longitude"], loc.get("name", city)
    w_url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code"
    )
    with urllib.request.urlopen(w_url, timeout=6) as r:
        w = json.loads(r.read().decode("utf-8")).get("current", {})
    return {
        "city": resolved_name,
        "temp_c": w.get("temperature_2m"),
        "humidity": w.get("relative_humidity_2m"),
        "wind_kmh": w.get("wind_speed_10m"),
    }


def _fetch_news_headlines(limit: int = 5) -> list[dict[str, str]]:
    url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
    req = urllib.request.Request(url, headers={"User-Agent": "JarvisHUD/0.1"})
    with urllib.request.urlopen(req, timeout=6) as r:
        raw = r.read()
    root = ET.fromstring(raw)
    items = []
    for item in root.findall("./channel/item")[:limit]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title:
            items.append({"title": title, "link": link})
    return items


def execute_action(
    name: str,
    args: dict[str, Any] | None = None,
    *,
    confirmed: bool = False,
    memory: MemoryStore | None = None,
    dry_run: bool = False,
    default_city: str = "Delhi",
) -> dict[str, Any]:
    """Execute one strictly allowlisted Windows action."""
    if not is_action_allowed(name):
        return _result(False, f"Action '{name}' is not allowed.")

    a = args if isinstance(args, dict) else {}

    # 1. Power actions (confirm gate for sleep/restart/shutdown)
    if name == "power_action":
        act = str(a.get("action", "")).lower().strip()
        if act not in ("lock", "sleep", "restart", "shutdown"):
            return _result(False, f"Unknown power action: {act}")
        if act in CONFIRM_REQUIRED_POWER_ACTIONS and not confirmed:
            return _result(
                False,
                f"Confirm required before {act}.",
                data={"pending_action": {"name": name, "args": {"action": act}}},
                requires_confirm=True,
                confirm_prompt=f"Are you sure you want to {act.upper()} this laptop?",
            )
        if not dry_run and os.name == "nt":
            if act == "lock":
                ctypes.windll.user32.LockWorkStation()
            elif act == "sleep":
                subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
            elif act == "restart":
                subprocess.Popen(["shutdown", "/r", "/t", "5"])
            elif act == "shutdown":
                subprocess.Popen(["shutdown", "/s", "/t", "5"])
        return _result(True, f"Power action '{act}' executed.", {"action": act})

    # 2. Memory wipe (confirm gate ALWAYS)
    if name == "memory_wipe":
        if not confirmed:
            return _result(
                False,
                "Confirm required before wiping memory.",
                data={"pending_action": {"name": name, "args": {}}},
                requires_confirm=True,
                confirm_prompt="Saari saved memory, facts, notes aur chat history delete kar doon?",
            )
        if memory is not None:
            memory.wipe_user_memory()
        return _result(True, "Memory wiped clean. Fresh start ready.")

    # 3. Stop / Persona / Mood (handled in server state layer too)
    if name == "stop_speaking":
        return _result(True, "Audio stopped.", {"stop": True})
    if name == "switch_persona":
        gender = "girl" if str(a.get("user_gender", "")).lower() in ("girl", "female", "f") else "boy"
        return _result(True, f"Switched profile to {gender}.", {"user_gender": gender})
    if name == "set_mood":
        mood = str(a.get("mood", "normal")).lower()
        return _result(True, f"Mood set to {mood}.", {"mood": mood})

    # 4. Apps
    if name == "open_app":
        app = str(a.get("app", "")).lower().strip()
        cmd = _APP_COMMANDS.get(app)
        if not cmd:
            return _result(False, f"App '{app}' allowlist mein nahi hai.")
        if not dry_run and os.name == "nt":
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return _result(True, f"{app.title()} khol diya.", {"app": app})

    if name == "close_app":
        app = str(a.get("app", "")).lower().strip()
        proc_name = _PROCESS_NAMES.get(app)
        if not proc_name:
            return _result(False, f"App '{app}' safe close list mein nahi hai.")
        if not dry_run and os.name == "nt":
            subprocess.run(["taskkill", "/IM", proc_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return _result(True, f"{app.title()} close signal bhej diya.", {"app": app})

    # 5. Volume & Media
    if name == "volume_mute":
        if not dry_run:
            _send_virtual_key(_VK_VOLUME_MUTE, 1)
        return _result(True, "Volume mute/unmute toggle ho gaya.")

    if name == "volume_change":
        if "set_level" in a:
            lvl = max(0, min(100, int(a["set_level"])))
            if not dry_run and os.name == "nt":
                # Reset near 0 then step up in ~2% increments (keybd_event standard step)
                _send_virtual_key(_VK_VOLUME_DOWN, 50)
                if lvl > 0:
                    _send_virtual_key(_VK_VOLUME_UP, max(1, round(lvl / 2)))
            return _result(True, f"Volume ~{lvl}% set kar diya.", {"level": lvl})
        delta = int(a.get("delta", 10))
        steps = max(1, min(15, abs(delta) // 2 or 3))
        if not dry_run:
            _send_virtual_key(_VK_VOLUME_UP if delta >= 0 else _VK_VOLUME_DOWN, steps)
        return _result(True, f"Volume {'badha' if delta >= 0 else 'kam kar'} diya.", {"delta": delta})

    if name == "media_control":
        act = str(a.get("action", "play_pause")).lower()
        key_map = {"play_pause": _VK_MEDIA_PLAY_PAUSE, "next": _VK_MEDIA_NEXT, "prev": _VK_MEDIA_PREV}
        vk = key_map.get(act)
        if not vk:
            return _result(False, f"Unknown media control: {act}")
        if not dry_run:
            _send_virtual_key(vk, 1)
        return _result(True, f"Media {act.replace('_', '/')} kar diya.", {"action": act})

    # 6. Screenshot
    if name == "screenshot":
        if dry_run:
            return _result(True, "Screenshot captured (dry run).", {"filename": "dry_run.png"})
        shot_dir = get_data_dir() / "screenshots"
        shot_dir.mkdir(parents=True, exist_ok=True)
        fname = f"shot_{int(time.time())}.png"
        fpath = shot_dir / fname
        try:
            from PIL import ImageGrab  # type: ignore

            img = ImageGrab.grab()
            img.save(str(fpath), "PNG")
            return _result(True, "Screenshot le liya!", {"filename": fname, "url": f"/api/screenshot/{fname}"})
        except Exception as exc:
            return _result(False, f"Screenshot nahi ho paya: {exc}")

    # 7. System stats
    if name == "system_stats":
        stats = _get_system_stats()
        bat_txt = f", Battery {stats['battery_percent']}%" if stats["battery_percent"] is not None else ""
        summary = f"CPU {stats['cpu_percent']}%, RAM {stats['ram_percent']}%, Disk {stats['disk_percent']}%{bat_txt}."
        return _result(True, summary, stats)

    # 8. Folders & safe file search
    if name == "open_folder":
        folder_key = str(a.get("folder", "downloads")).lower()
        mapping = {
            "downloads": Path.home() / "Downloads",
            "desktop": Path.home() / "Desktop",
            "documents": Path.home() / "Documents",
            "pictures": Path.home() / "Pictures",
        }
        target = mapping.get(folder_key)
        if not target or not target.exists():
            return _result(False, f"Folder '{folder_key}' nahi mila.")
        if not dry_run and os.name == "nt":
            os.startfile(str(target))  # type: ignore[attr-defined]
        return _result(True, f"{folder_key.title()} folder khol diya.", {"path": str(target)})

    if name == "search_files":
        query = str(a.get("query", "")).strip().lower()
        if not query or len(query) < 2:
            return _result(False, "Search query kam se kam 2 letters ki honi chahiye.")
        matches: list[str] = []
        for base in (Path.home() / "Desktop", Path.home() / "Downloads", Path.home() / "Documents"):
            if not base.exists():
                continue
            try:
                for p in base.iterdir():
                    if query in p.name.lower():
                        matches.append(str(p))
                        if len(matches) >= 10:
                            break
            except OSError:
                continue
        return _result(True, f"{len(matches)} file(s) mili." if matches else "Koi matching file nahi mili.", {"matches": matches})

    # 9. Clipboard
    if name == "clipboard_get":
        if dry_run:
            return _result(True, "Clipboard read (dry run).", {"text": ""})
        txt = _get_clipboard_text()
        return _result(True, f"Clipboard: {txt[:160]}" if txt else "Clipboard khaali hai.", {"text": txt})

    if name == "clipboard_set":
        txt = str(a.get("text", ""))
        if not dry_run:
            _set_clipboard_text(txt)
        return _result(True, "Clipboard mein copy ho gaya.", {"text": txt[:200]})

    # 10. Timers
    if name == "set_timer":
        secs = max(1, min(86400, int(a.get("seconds", 60))))
        label = str(a.get("label", "Timer"))[:60]
        tid = int(time.time() * 1000)
        ends_at = time.time() + secs
        entry = {"id": tid, "label": label, "ends_at": ends_at}
        if not dry_run:
            with _TIMERS_LOCK:
                _ACTIVE_TIMERS.append(entry)

            def _ring() -> None:
                with _TIMERS_LOCK:
                    _ACTIVE_TIMERS[:] = [t for t in _ACTIVE_TIMERS if t["id"] != tid]
                    _FIRED_TIMERS.append({"id": tid, "label": label, "fired_at": time.time()})

            t = threading.Timer(secs, _ring)
            t.daemon = True
            t.start()
        mins, rem = divmod(secs, 60)
        human = f"{mins}m {rem}s" if mins and rem else (f"{mins} minute" if mins else f"{rem} second")
        return _result(True, f"{human} ka timer lag gaya!", {"id": tid, "seconds": secs, "label": label})

    # 11. Notes & Todos
    if name == "add_note":
        if memory is None:
            return _result(False, "Memory store unavailable.")
        note = memory.add_note(str(a.get("text", "")))
        return _result(True, "Note save ho gaya.", {"note": note})

    if name == "list_notes":
        if memory is None:
            return _result(False, "Memory store unavailable.")
        notes = memory.list_notes()
        return _result(True, f"{len(notes)} notes saved hain.", {"notes": notes})

    if name == "add_todo":
        if memory is None:
            return _result(False, "Memory store unavailable.")
        todo = memory.add_todo(str(a.get("text", "")))
        return _result(True, "To-do add ho gaya.", {"todo": todo})

    if name == "list_todos":
        if memory is None:
            return _result(False, "Memory store unavailable.")
        todos = memory.list_todos()
        return _result(True, f"{len(todos)} to-dos saved hain.", {"todos": todos})

    # 12. Web & URLs (strict http/https)
    if name == "open_url":
        url = str(a.get("url", "")).strip()
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return _result(False, "Sirf valid http:// ya https:// URLs allowed hain.")
        if not dry_run:
            webbrowser.open(url)
        return _result(True, f"Browser mein khol diya: {parsed.netloc}", {"url": url})

    if name == "web_search":
        engine = str(a.get("engine", "google")).lower()
        query = str(a.get("query", "")).strip()
        if not query:
            return _result(False, "Search query khaali hai.")
        q_enc = urllib.parse.quote_plus(query)
        url = (
            f"https://www.youtube.com/results?search_query={q_enc}"
            if engine == "youtube"
            else f"https://www.google.com/search?q={q_enc}"
        )
        if not dry_run:
            webbrowser.open(url)
        return _result(True, f"{engine.title()} par '{query}' khol diya.", {"url": url, "query": query, "engine": engine})

    # 13. Weather & News (free, no key!)
    if name == "get_weather":
        if dry_run:
            return _result(True, "Weather check (dry run).", {"city": default_city})
        try:
            w = _fetch_weather(str(a.get("city") or default_city))
            return _result(
                True,
                f"{w['city']}: {w['temp_c']}°C, Humidity {w['humidity']}%, Wind {w['wind_kmh']} km/h.",
                w,
            )
        except Exception:
            return _result(False, "Weather abhi fetch nahi ho paya — internet check karo.")

    if name == "get_news":
        if dry_run:
            return _result(True, "News check (dry run).", {"headlines": []})
        try:
            items = _fetch_news_headlines(5)
            top = "; ".join(it["title"] for it in items[:3])
            return _result(True, f"Top headlines: {top}" if top else "No headlines found.", {"headlines": items})
        except Exception:
            return _result(False, "News abhi load nahi ho payi — internet check karo.")

    return _result(False, f"Unhandled action: {name}")
