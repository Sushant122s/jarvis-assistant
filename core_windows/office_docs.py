"""Office Document Intelligence: Read/Create Word (.docx), Excel (.xlsx), PowerPoint (.pptx)."""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir


def _reports_dir() -> Path:
    d = get_data_dir() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_docx(file_path: Path) -> dict[str, Any]:
    p = Path(file_path)
    if not p.exists():
        return {"ok": False, "error": "File not found."}
    try:
        from docx import Document  # type: ignore

        doc = Document(str(p))
        paras = [pr.text.strip() for pr in doc.paragraphs if pr.text.strip()]
        text = "\n".join(paras)
        return {
            "ok": True,
            "name": p.name,
            "paragraphs": len(paras),
            "words": len(text.split()),
            "preview": text[:2000],
        }
    except Exception as exc:
        return {"ok": False, "error": f"DOCX read failed: {exc}"}


def create_docx(title: str, body: str, filename: str = "") -> dict[str, Any]:
    try:
        from docx import Document  # type: ignore

        doc = Document()
        doc.add_heading((title or "Jarvis Document").strip()[:120], level=1)
        doc.add_paragraph(f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
        for line in (body or "").splitlines():
            doc.add_paragraph(line)
        slug = "".join(c if c.isalnum() else "_" for c in (filename or title or "doc").lower())[:36].strip("_") or "doc"
        out = _reports_dir() / f"{slug}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        doc.save(str(out))
        return {"ok": True, "path": str(out), "name": out.name, "size_bytes": out.stat().st_size}
    except Exception as exc:
        return {"ok": False, "error": f"DOCX create failed: {exc}"}


def read_xlsx(file_path: Path) -> dict[str, Any]:
    p = Path(file_path)
    if not p.exists():
        return {"ok": False, "error": "File not found."}
    try:
        from openpyxl import load_workbook  # type: ignore

        wb = load_workbook(str(p), read_only=True, data_only=True)
        ws = wb.active
        rows = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i >= 25:
                break
            rows.append(["" if v is None else str(v) for v in row])
        sheets = wb.sheetnames
        wb.close()
        return {"ok": True, "name": p.name, "sheets": sheets, "preview_rows": rows, "row_count": len(rows)}
    except Exception as exc:
        return {"ok": False, "error": f"XLSX read failed: {exc}"}


def create_xlsx(title: str, rows: list[list[Any]], filename: str = "") -> dict[str, Any]:
    try:
        from openpyxl import Workbook  # type: ignore

        wb = Workbook()
        ws = wb.active
        ws.title = (title or "Sheet1")[:30]
        for r in rows:
            ws.append([str(c) if c is not None else "" for c in r])
        slug = "".join(c if c.isalnum() else "_" for c in (filename or title or "sheet").lower())[:36].strip("_") or "sheet"
        out = _reports_dir() / f"{slug}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        wb.save(str(out))
        return {"ok": True, "path": str(out), "name": out.name, "size_bytes": out.stat().st_size}
    except Exception as exc:
        return {"ok": False, "error": f"XLSX create failed: {exc}"}


def read_pptx(file_path: Path) -> dict[str, Any]:
    p = Path(file_path)
    if not p.exists():
        return {"ok": False, "error": "File not found."}
    try:
        from pptx import Presentation  # type: ignore

        prs = Presentation(str(p))
        slides = []
        for idx, slide in enumerate(list(prs.slides)[:15], start=1):
            txts = [sh.text.strip() for sh in slide.shapes if hasattr(sh, "text") and sh.text.strip()]
            slides.append({"slide": idx, "text": " | ".join(txts)[:400]})
        return {"ok": True, "name": p.name, "slide_count": len(prs.slides), "preview": slides}
    except Exception as exc:
        return {"ok": False, "error": f"PPTX read failed: {exc}"}


def create_pptx(title: str, bullets: list[str], filename: str = "") -> dict[str, Any]:
    try:
        from pptx import Presentation  # type: ignore

        prs = Presentation()
        s1 = prs.slides.add_slide(prs.slide_layouts[0])
        s1.shapes.title.text = (title or "Jarvis Deck")[:100]
        if len(s1.placeholders) > 1:
            s1.placeholders[1].text = f"Generated {datetime.date.today().isoformat()}"
        if bullets:
            s2 = prs.slides.add_slide(prs.slide_layouts[1])
            s2.shapes.title.text = "Key Points"
            tf = s2.placeholders[1].text_frame
            for i, b in enumerate(bullets[:12]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = str(b)
        slug = "".join(c if c.isalnum() else "_" for c in (filename or title or "deck").lower())[:36].strip("_") or "deck"
        out = _reports_dir() / f"{slug}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pptx"
        prs.save(str(out))
        return {"ok": True, "path": str(out), "name": out.name, "size_bytes": out.stat().st_size}
    except Exception as exc:
        return {"ok": False, "error": f"PPTX create failed: {exc}"}
