"""Windows system extras: audio devices, desktop toast notifications, light GIF screen clip, retention cleanup."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir


def list_audio_devices() -> dict[str, Any]:
    """List real Windows sound devices (speakers/mics) via CimInstance (zero extra deps)."""
    if os.name != "nt":
        return {"ok": True, "devices": [], "note": "Windows-only audio enumeration."}
    try:
        proc = subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_SoundDevice | Select-Object -ExpandProperty Name",
            ],
            capture_output=True, text=True, timeout=8, check=False,
        )
        names = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
        return {"ok": True, "devices": names}
    except Exception as exc:
        return {"ok": False, "devices": [], "error": str(exc)[:100]}


def send_desktop_notification(title: str, message: str, dry_run: bool = False) -> dict[str, Any]:
    """Show a real Windows desktop notification balloon (safe, zero external packages)."""
    t = (title or "J.A.R.V.I.S.").strip()[:80]
    m = (message or "").strip()[:220]
    if dry_run or os.name != "nt":
        return {"ok": True, "dry_run": True, "summary": f"Notification queued: {t}"}
    # Escape single quotes safely for PowerShell string literals
    t_ps = t.replace("'", "''")
    m_ps = m.replace("'", "''")
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "Add-Type -AssemblyName System.Drawing; "
        "$n = New-Object System.Windows.Forms.NotifyIcon; "
        "$n.Icon = [System.Drawing.SystemIcons]::Information; "
        "$n.Visible = $true; "
        f"$n.ShowBalloonTip(4000, '{t_ps}', '{m_ps}', [System.Windows.Forms.ToolTipIcon]::Info); "
        "Start-Sleep -Milliseconds 1200; "
        "$n.Dispose()"
    )
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return {"ok": True, "summary": f"Desktop notification shown: {t}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:100]}


def capture_screen_clip(frames: int = 5, interval_sec: float = 0.8, dry_run: bool = False) -> dict[str, Any]:
    """Lightweight low-RAM animated GIF screen clip recorder (max 12 frames, scaled down)."""
    n_frames = max(2, min(12, int(frames)))
    gap = max(0.2, min(3.0, float(interval_sec)))
    out_dir = get_data_dir() / "recordings"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"clip_{int(time.time())}.gif"

    if dry_run:
        return {"ok": True, "dry_run": True, "frames": n_frames, "path": str(out_path), "summary": f"Dry-run clip ({n_frames} frames)"}

    try:
        from PIL import Image, ImageGrab  # type: ignore

        imgs = []
        for i in range(n_frames):
            shot = ImageGrab.grab().convert("RGB")
            shot.thumbnail((640, 360))
            imgs.append(shot.quantize(colors=64, method=Image.Quantize.MEDIANCUT))
            if i + 1 < n_frames:
                time.sleep(gap)
        imgs[0].save(
            str(out_path), save_all=True, append_images=imgs[1:],
            duration=int(gap * 1000), loop=0, optimize=True,
        )
        size_kb = round(out_path.stat().st_size / 1024, 1)
        return {
            "ok": True,
            "path": str(out_path),
            "name": out_path.name,
            "frames": n_frames,
            "size_kb": size_kb,
            "summary": f"Screen clip saved: {out_path.name} ({n_frames} frames, {size_kb} KB)",
        }
    except Exception as exc:
        return {"ok": False, "error": f"Clip failed: {str(exc)[:100]}"}


def cleanup_old_data(retention_days: int = 30, data_dir: Path | None = None) -> dict[str, Any]:
    """Prune expired cache/screenshot/recording files older than `retention_days`."""
    days = max(1, min(3650, int(retention_days)))
    root = Path(data_dir) if data_dir else get_data_dir()
    cutoff = time.time() - (days * 86400)
    removed = 0
    reclaimed_bytes = 0
    for sub in ("tts_cache", "screenshots", "recordings"):
        d = root / sub
        if not d.exists():
            continue
        for f in d.iterdir():
            if not f.is_file():
                continue
            try:
                st = f.stat()
                if st.st_mtime < cutoff:
                    reclaimed_bytes += st.st_size
                    f.unlink()
                    removed += 1
            except OSError:
                continue
    return {
        "ok": True,
        "retention_days": days,
        "removed_files": removed,
        "reclaimed_kb": round(reclaimed_bytes / 1024, 1),
        "summary": f"Cleanup done: {removed} old file(s) removed ({round(reclaimed_bytes / 1024, 1)} KB freed).",
    }


def list_top_processes(limit: int = 12) -> dict[str, Any]:
    """Return top memory-consuming background processes safely (read-only via psutil)."""
    cap = max(1, min(30, int(limit)))
    try:
        import psutil  # type: ignore

        items: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                info = proc.info
                mem = info.get("memory_info")
                rss_mb = round((mem.rss / (1024 * 1024)), 1) if mem else 0.0
                items.append({
                    "pid": int(info.get("pid") or 0),
                    "name": str(info.get("name") or "unknown")[:60],
                    "memory_mb": rss_mb,
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        items.sort(key=lambda x: x["memory_mb"], reverse=True)
        return {"ok": True, "count": len(items), "processes": items[:cap]}
    except Exception as exc:
        return {"ok": False, "processes": [], "error": str(exc)[:100]}
