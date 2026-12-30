"""GitHub Releases OTA update checker, SHA-256 integrity verifier, and Windows swapper helper."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from core_windows.config import APP_VERSION, OTA_REPO, get_data_dir

_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)")


def _parse_semver(v: str) -> tuple[int, int, int] | None:
    m = _SEMVER_RE.match((v or "").strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def compare_semver(local_v: str, remote_v: str) -> int:
    """Return 1 if remote is newer, 0 if equal, -1 if remote is older/invalid."""
    lv = _parse_semver(local_v)
    rv = _parse_semver(remote_v)
    if lv is None or rv is None:
        return -1
    if rv > lv:
        return 1
    if rv < lv:
        return -1
    return 0


def verify_sha256(file_path: Path, expected_hex: str) -> bool:
    """Compute SHA-256 of file_path and compare case-insensitively."""
    expected = (expected_hex or "").strip().lower()
    if len(expected) != 64:
        return False
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower() == expected


def check_for_update(
    current_version: str = APP_VERSION,
    ota_repo: str = OTA_REPO,
    platform: str = "windows",
    timeout: int = 6,
) -> dict[str, Any]:
    """Check GitHub Releases `latest.json` manifest for a newer platform build."""
    repo = (ota_repo or "").strip().strip("/")
    if not repo:
        return {
            "status": "dev_mode",
            "current_version": current_version,
            "latest_version": current_version,
            "download_url": "",
            "sha256": "",
            "changelog": "Dev mode — GitHub OTA repo not linked yet.",
            "error": None,
        }

    manifest_url = f"https://github.com/{repo}/releases/latest/download/latest.json"
    req = urllib.request.Request(manifest_url, headers={"User-Agent": "JarvisOTA/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
        entry = manifest.get(platform)
        if not isinstance(entry, dict):
            return {
                "status": "error",
                "current_version": current_version,
                "latest_version": "",
                "download_url": "",
                "sha256": "",
                "changelog": "",
                "error": f"No manifest entry for platform '{platform}'",
            }
        latest_v = str(entry.get("version", "")).strip()
        dl_url = str(entry.get("url", "")).strip()
        sha = str(entry.get("sha256", "")).strip().lower()
        changelog = str(manifest.get("changelog", "")).strip()

        if compare_semver(current_version, latest_v) == 1:
            parsed = urllib.parse.urlparse(dl_url)
            if parsed.scheme != "https" or not parsed.netloc:
                return {
                    "status": "error",
                    "current_version": current_version,
                    "latest_version": latest_v,
                    "download_url": "",
                    "sha256": "",
                    "changelog": "",
                    "error": "Insecure or invalid download URL in manifest",
                }
            return {
                "status": "update_available",
                "current_version": current_version,
                "latest_version": latest_v,
                "download_url": dl_url,
                "sha256": sha,
                "changelog": changelog,
                "error": None,
            }
        return {
            "status": "up_to_date",
            "current_version": current_version,
            "latest_version": latest_v or current_version,
            "download_url": "",
            "sha256": "",
            "changelog": changelog,
            "error": None,
        }
    except Exception as exc:
        return {
            "status": "error",
            "current_version": current_version,
            "latest_version": "",
            "download_url": "",
            "sha256": "",
            "changelog": "",
            "error": str(exc)[:160],
        }


def download_and_verify(url: str, expected_sha256: str, dest_path: Path, timeout: int = 30) -> dict[str, Any]:
    """Download artifact strictly over HTTPS and abort/delete on SHA-256 mismatch."""
    parsed = urllib.parse.urlparse((url or "").strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return {"ok": False, "error": "insecure_url", "path": None}

    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "JarvisOTA/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest_path, "wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
    except Exception as exc:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        return {"ok": False, "error": f"download_failed: {exc}", "path": None}

    if not verify_sha256(dest_path, expected_sha256):
        dest_path.unlink(missing_ok=True)
        return {"ok": False, "error": "sha256_mismatch", "path": None}

    return {"ok": True, "error": None, "path": str(dest_path)}


def verify_manifest_integrity(manifest: dict[str, Any], current_version: str, platform: str = "windows") -> tuple[bool, str]:
    """Validate OTA manifest structure, HTTPS download URL, 64-hex SHA-256, and anti-rollback floor."""
    if not isinstance(manifest, dict):
        return False, "invalid_manifest_type"
    entry = manifest.get(platform)
    if not isinstance(entry, dict):
        return False, f"missing_platform_{platform}"
    remote_v = str(entry.get("version", "")).strip()
    if _parse_semver(remote_v) is None:
        return False, "invalid_semver"
    if compare_semver(current_version, remote_v) < 0:
        return False, "rollback_rejected"
    url = str(entry.get("url", "")).strip()
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return False, "insecure_url"
    sha = str(entry.get("sha256", "")).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return False, "invalid_sha256_format"
    commit = str(manifest.get("source_commit", "")).strip()
    if commit and not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
        return False, "invalid_source_commit"
    return True, ""


def _ps_quote(value: str) -> str:
    """Safely wrap a string for PowerShell single-quoted literal (prevents injection/breaks)."""
    return "'" + str(value).replace("'", "''") + "'"


def generate_swapper_script(zip_path: Path, app_dir: Path, exe_name: str = "Jarvis.exe") -> Path:
    """Create a detached PowerShell updater with backup/rollback that preserves %APPDATA%\\Jarvis."""
    out_dir = get_data_dir() / "ota_temp"
    out_dir.mkdir(parents=True, exist_ok=True)
    script_path = out_dir / "apply_update.ps1"
    backup_dir = out_dir / f"backup_{APP_VERSION}"
    z_q = _ps_quote(str(zip_path))
    a_q = _ps_quote(str(app_dir))
    b_q = _ps_quote(str(backup_dir))
    e_q = _ps_quote(exe_name)
    ps = (
        "$ErrorActionPreference = 'Stop'\n"
        "Start-Sleep -Seconds 2\n"
        f"$zip = {z_q}\n"
        f"$appDir = {a_q}\n"
        f"$backupDir = {b_q}\n"
        f"$exe = Join-Path $appDir {e_q}\n"
        "if (Test-Path $backupDir) { Remove-Item -Path $backupDir -Recurse -Force -ErrorAction SilentlyContinue }\n"
        "if (Test-Path $appDir) {\n"
        "  New-Item -ItemType Directory -Force -Path $backupDir | Out-Null\n"
        "  Copy-Item -Path (Join-Path $appDir '*') -Destination $backupDir -Recurse -Force\n"
        "}\n"
        "try {\n"
        "  Expand-Archive -Path $zip -DestinationPath $appDir -Force\n"
        "  if (-not (Test-Path $exe)) { throw 'Missing executable after update extraction.' }\n"
        "  Remove-Item -Path $zip -Force -ErrorAction SilentlyContinue\n"
        "  Remove-Item -Path $backupDir -Recurse -Force -ErrorAction SilentlyContinue\n"
        "  Start-Process -FilePath $exe\n"
        "} catch {\n"
        "  if (Test-Path $backupDir) {\n"
        "    Copy-Item -Path (Join-Path $backupDir '*') -Destination $appDir -Recurse -Force\n"
        "  }\n"
        "  if (Test-Path $exe) { Start-Process -FilePath $exe }\n"
        "  exit 1\n"
        "}\n"
    )
    script_path.write_text(ps, encoding="utf-8")
    return script_path
