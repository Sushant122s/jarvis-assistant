"""Windows launcher for J.A.R.V.I.S. / F.R.I.D.A.Y. (`Jarvis.exe`).

Starts the lightweight local server, opens a slim app-mode HUD window (Edge/Chrome),
keeps resident in the Windows system tray (when pystray/pillow are available), and
supports a global Ctrl+Space hotkey to summon the HUD.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

from core_windows import config
from core_windows.server import JarvisServer


def _find_app_browser() -> str | None:
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    return None


def _open_hud_window(url: str) -> None:
    browser = _find_app_browser()
    if browser:
        try:
            subprocess.Popen(
                [browser, f"--app={url}", "--window-size=1080,720"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass
    webbrowser.open(url)


def _create_reactor_icon():
    from PIL import Image, ImageDraw  # type: ignore

    img = Image.new("RGBA", (64, 64), (3, 7, 17, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, 58, 58), outline=(0, 229, 255, 255), width=4)
    draw.ellipse((18, 18, 46, 46), outline=(41, 121, 255, 255), width=3)
    draw.ellipse((25, 25, 39, 39), fill=(255, 255, 255, 255))
    return img


def _hotkey_listener(on_trigger, stop_event: threading.Event) -> None:
    if os.name != "nt":
        return
    user32 = ctypes.windll.user32
    MOD_CONTROL = 0x0002
    VK_SPACE = 0x20
    HOTKEY_ID = 1
    if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL, VK_SPACE):
        return
    try:
        from ctypes import wintypes

        msg = wintypes.MSG()
        while not stop_event.is_set():
            if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                if msg.message == 0x0312 and msg.wParam == HOTKEY_ID:  # WM_HOTKEY
                    on_trigger()
            else:
                stop_event.wait(0.1)
    finally:
        user32.UnregisterHotKey(None, HOTKEY_ID)


def main() -> int:
    parser = argparse.ArgumentParser(description="J.A.R.V.I.S. / F.R.I.D.A.Y. Windows Core")
    parser.add_argument("--headless-check", action="store_true", help="Verify server health and exit.")
    parser.add_argument("--no-browser", action="store_true", help="Start server without opening UI window.")
    parser.add_argument("--port", type=int, default=0, help="Override listen port.")
    args = parser.parse_args()

    cfg = config.load_config()
    host = "0.0.0.0" if cfg.get("lan_enabled") and not args.headless_check else "127.0.0.1"
    desired_port = args.port or (0 if args.headless_check else int(cfg.get("lan_port", 8765)))

    try:
        srv = JarvisServer(host=host, port=desired_port)
    except OSError:
        # Fallback cleanly if default port is already busy
        srv = JarvisServer(host=host, port=0)

    url = f"http://127.0.0.1:{srv.port}/"
    server_thread = threading.Thread(target=srv.serve_forever, daemon=True)
    server_thread.start()

    if args.headless_check:
        try:
            with urllib.request.urlopen(f"{url}api/health", timeout=5) as r:
                body = r.read().decode("utf-8")
                print(body)
                return 0 if r.status == 200 else 1
        finally:
            srv.shutdown()
            srv.close_all()

    stop_event = threading.Event()
    if not args.no_browser:
        _open_hud_window(url)

    hk_thread = threading.Thread(target=_hotkey_listener, args=(lambda: _open_hud_window(url), stop_event), daemon=True)
    hk_thread.start()

    try:
        import pystray  # type: ignore

        icon = pystray.Icon(
            "Jarvis",
            _create_reactor_icon(),
            "J.A.R.V.I.S. / F.R.I.D.A.Y.",
            menu=pystray.Menu(
                pystray.MenuItem("Open HUD", lambda _icon, _item: _open_hud_window(url), default=True),
                pystray.MenuItem("Quit Jarvis", lambda icon_ref, _item: icon_ref.stop()),
            ),
        )
        icon.run()
    except Exception:
        # Fallback when pystray/pillow aren't installed
        print(f"Jarvis running at {url} — Press Ctrl+C to quit.")
        try:
            while not stop_event.is_set():
                stop_event.wait(1.0)
        except KeyboardInterrupt:
            pass
    finally:
        stop_event.set()
        srv.shutdown()
        srv.close_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
