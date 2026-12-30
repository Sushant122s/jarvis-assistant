"""File & Document Intelligence: Read/Summarize PDF/TXT/MD/CSV/JSON, Duplicate Finder, Safe Organizer."""

from __future__ import annotations

import datetime
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir

_CATEGORY_MAP = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"},
    "PDFs": {".pdf"},
    "Docs": {".txt", ".md", ".doc", ".docx", ".rtf", ".odt", ".csv", ".xlsx", ".pptx"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "Audio": {".mp3", ".wav", ".m4a", ".ogg", ".flac"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Code": {".py", ".js", ".ts", ".java", ".kt", ".html", ".css", ".json", ".xml", ".ps1"},
}


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_metadata_and_summary(file_path: Path) -> dict[str, Any]:
    """Read metadata + concise text summary for .txt/.md/.csv/.json/.pdf files."""
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": "File not found."}
    st = p.stat()
    ext = p.suffix.lower()
    text = ""
    if ext == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(str(p))
            chunks = []
            for page in reader.pages[:10]:
                chunks.append(page.extract_text() or "")
            text = "\n".join(chunks).strip()
        except Exception as exc:
            return {"ok": False, "error": f"PDF read failed: {exc}"}
    elif ext in (".txt", ".md", ".csv", ".json", ".log", ".py", ".js", ".java"):
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")[:8000]
        except Exception as exc:
            return {"ok": False, "error": f"Read failed: {exc}"}
    else:
        return {"ok": False, "error": f"Unsupported text extension: {ext}"}

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    words = text.split()
    summary = " ".join(words[:120]) + ("..." if len(words) > 120 else "")
    return {
        "ok": True,
        "name": p.name,
        "size_bytes": st.st_size,
        "modified": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
        "sha256": file_sha256(p),
        "lines": len(lines),
        "words": len(words),
        "summary": summary or "(empty file)",
    }


def find_duplicates(folder: Path, max_files: int = 300) -> dict[str, Any]:
    """Group duplicate files by size + SHA-256 (read-only safe scan)."""
    root = Path(folder)
    if not root.exists() or not root.is_dir():
        return {"ok": False, "error": "Folder not found.", "groups": []}

    by_size: dict[int, list[Path]] = {}
    scanned = 0
    for p in root.iterdir():
        if not p.is_file():
            continue
        scanned += 1
        if scanned > max_files:
            break
        try:
            sz = p.stat().st_size
            by_size.setdefault(sz, []).append(p)
        except OSError:
            continue

    groups: list[dict[str, Any]] = []
    for sz, paths in by_size.items():
        if len(paths) < 2 or sz == 0:
            continue
        by_hash: dict[str, list[str]] = {}
        for p in paths:
            try:
                h = file_sha256(p)
                by_hash.setdefault(h, []).append(str(p))
            except OSError:
                continue
        for h, dups in by_hash.items():
            if len(dups) >= 2:
                groups.append({"sha256": h[:16], "size_bytes": sz, "files": dups})

    return {"ok": True, "folder": str(root), "scanned": scanned, "duplicate_groups": groups, "count": len(groups)}


def _category_for(ext: str) -> str:
    for cat, exts in _CATEGORY_MAP.items():
        if ext in exts:
            return cat
    return "Other"


def plan_organize_folder(folder: Path) -> dict[str, Any]:
    """Preview how files in folder would be sorted into category subfolders (dry-run)."""
    root = Path(folder)
    if not root.exists() or not root.is_dir():
        return {"ok": False, "error": "Folder not found.", "moves": []}
    moves: list[dict[str, str]] = []
    for p in root.iterdir():
        if not p.is_file():
            continue
        cat = _category_for(p.suffix.lower())
        moves.append({"file": p.name, "from": str(p), "to": str(root / cat / p.name), "category": cat})
    return {"ok": True, "folder": str(root), "moves": moves, "count": len(moves)}


def apply_organize_folder(folder: Path, *, confirmed: bool = False) -> dict[str, Any]:
    """Move files into category subfolders ONLY after explicit confirmation; records undo journal."""
    plan = plan_organize_folder(folder)
    if not plan["ok"]:
        return plan
    if not confirmed:
        return {
            "ok": False,
            "requires_confirm": True,
            "confirm_prompt": f"{plan['count']} files ko category folders mein organize kar doon?",
            "plan": plan,
        }
    moved = 0
    journal_moves: list[dict[str, str]] = []
    for mv in plan["moves"]:
        src = Path(mv["from"])
        dst = Path(mv["to"])
        if not src.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            dst = dst.with_name(f"{dst.stem}_{int(datetime.datetime.now().timestamp())}{dst.suffix}")
        shutil.move(str(src), str(dst))
        journal_moves.append({"from": str(src), "to": str(dst)})
        moved += 1
    if journal_moves:
        jpath = get_data_dir() / "last_organize_journal.json"
        jpath.write_text(json.dumps({"folder": str(folder), "moves": journal_moves}, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "moved": moved, "folder": str(folder), "undo_available": bool(journal_moves)}


def undo_last_organize() -> dict[str, Any]:
    """Restore files moved by the most recent apply_organize_folder() run without overwriting."""
    jpath = get_data_dir() / "last_organize_journal.json"
    if not jpath.is_file():
        return {"ok": False, "restored": 0, "error": "No organize action available to undo."}
    try:
        data = json.loads(jpath.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "restored": 0, "error": "Corrupt undo journal."}
    restored = 0
    skipped = 0
    for mv in reversed(data.get("moves") or []):
        orig = Path(str(mv.get("from", "")))
        curr = Path(str(mv.get("to", "")))
        if not curr.exists() or orig.exists():
            skipped += 1
            continue
        orig.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(curr), str(orig))
        restored += 1
    jpath.unlink(missing_ok=True)
    return {"ok": True, "restored": restored, "skipped": skipped, "folder": data.get("folder", "")}


def list_reports() -> list[dict[str, Any]]:
    rdir = get_data_dir() / "reports"
    if not rdir.exists():
        return []
    files = sorted(rdir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "name": f.name,
            "size_bytes": f.stat().st_size,
            "modified": datetime.datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds"),
        }
        for f in files[:30]
        if f.is_file()
    ]
