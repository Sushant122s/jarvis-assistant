"""Media, YouTube metadata/transcript summarizer, offline Doc/PDF Q&A, and feed alert monitor."""

from __future__ import annotations

import html
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

from core_windows.security import sanitize_untrusted_text

_YT_ID_RE = re.compile(
    r"(?:youtu\.be/|youtube\.com/(?:watch\?.*?v=|shorts/|embed/|live/))([A-Za-z0-9_-]{11})"
)
_WORD_RE = re.compile(r"[a-zA-Z0-9\u0900-\u097F']+")
_STOP = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "of", "to", "in", "on", "for",
    "with", "as", "by", "at", "from", "that", "this", "it", "be", "has", "have", "had", "what",
    "who", "where", "when", "why", "how", "kya", "hai", "hain", "ka", "ki", "ke", "me", "mein",
}


def extract_youtube_id(url_or_id: str) -> str:
    raw = (url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", raw):
        return raw
    m = _YT_ID_RE.search(raw)
    return m.group(1) if m else ""


def _http_get(url: str, timeout: float = 8.0) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http/https URLs allowed")
    req = urllib.request.Request(url, headers={"User-Agent": "JarvisAssistant/1.3 (+local)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(1_500_000).decode("utf-8", errors="ignore")


def _extract_sentences(text: str, max_items: int = 5) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+", clean) if len(p.strip()) >= 20]
    if not parts:
        return [clean[:240]]
    freq = Counter(w.lower() for w in _WORD_RE.findall(clean) if w.lower() not in _STOP and len(w) > 2)
    scored: list[tuple[float, int, str]] = []
    for idx, sent in enumerate(parts[:80]):
        words = [w.lower() for w in _WORD_RE.findall(sent) if w.lower() not in _STOP and len(w) > 2]
        if not words:
            continue
        score = sum(freq[w] for w in words) / math.sqrt(len(words))
        scored.append((score, idx, sent[:240]))
    top = sorted(scored, key=lambda x: x[0], reverse=True)[:max_items]
    return [s for _, _, s in sorted(top, key=lambda x: x[1])]


def parse_caption_xml(xml_text: str) -> str:
    """Extract clean plain text from YouTube timedtext XML."""
    try:
        root = ET.fromstring(xml_text)
        chunks = [html.unescape((el.text or "").replace("\n", " ")).strip() for el in root.iter("text")]
        return re.sub(r"\s+", " ", " ".join(c for c in chunks if c)).strip()
    except ET.ParseError:
        return ""


def summarize_youtube(url_or_id: str, timeout: float = 8.0) -> dict[str, Any]:
    """Fetch public YouTube metadata + captions (when available) and summarize cleanly."""
    vid = extract_youtube_id(url_or_id)
    if not vid:
        return {"ok": False, "error": "Invalid YouTube URL or 11-char video ID."}
    watch_url = f"https://www.youtube.com/watch?v={vid}"
    try:
        page = _http_get(watch_url, timeout=timeout)
    except Exception as exc:
        return {"ok": False, "video_id": vid, "error": f"YouTube unreachable: {str(exc)[:100]}"}

    title = ""
    author = ""
    desc = ""
    transcript = ""
    m_t = re.search(r'"title":"([^"]{1,240})"', page)
    if m_t:
        title = html.unescape(m_t.group(1).encode("utf-8").decode("unicode_escape", errors="ignore"))
    m_a = re.search(r'"author":"([^"]{1,120})"', page)
    if m_a:
        author = html.unescape(m_a.group(1))
    m_d = re.search(r'"shortDescription":"((?:\\.|[^"\\]){0,3000})"', page)
    if m_d:
        try:
            desc = json.loads(f'"{m_d.group(1)}"')
        except json.JSONDecodeError:
            desc = m_d.group(1).replace("\\n", "\n")

    # Try fetching public caption track if exposed in player payload
    m_cap = re.search(r'"captionTracks":(\[.*?\])', page)
    if m_cap:
        try:
            tracks = json.loads(m_cap.group(1))
            if isinstance(tracks, list) and tracks:
                picked = next((t for t in tracks if str(t.get("languageCode", "")).startswith(("en", "hi"))), tracks[0])
                base_url = str(picked.get("baseUrl", ""))
                if base_url.startswith("https://"):
                    transcript = parse_caption_xml(_http_get(base_url, timeout=timeout))
        except Exception:
            transcript = ""

    source_text = sanitize_untrusted_text(transcript or desc or title, max_chars=12000)
    bullets = _extract_sentences(source_text, max_items=5)
    return {
        "ok": True,
        "video_id": vid,
        "url": watch_url,
        "title": title or vid,
        "author": author,
        "used_transcript": bool(transcript),
        "uncertainty": "" if transcript else "Captions unavailable — summarized from title/description only.",
        "key_points": bullets,
        "summary": f"{title or vid}: " + " ".join(bullets[:3]),
    }


def _read_doc_chunks(file_path: Path) -> list[tuple[str, str]]:
    """Return list of (citation_label, text) chunks from txt/md/csv/json/pdf."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(file_path))
        out: list[tuple[str, str]] = []
        for idx, pg in enumerate(reader.pages[:60], start=1):
            txt = (pg.extract_text() or "").strip()
            if txt:
                out.append((f"page {idx}", txt))
        return out
    raw = file_path.read_text(encoding="utf-8", errors="ignore")
    chunks: list[tuple[str, str]] = []
    for idx, para in enumerate(re.split(r"\n\s*\n", raw)[:200], start=1):
        p = para.strip()
        if p:
            chunks.append((f"section {idx}", p))
    return chunks


def ask_document(file_path: str | Path, question: str, top_k: int = 3) -> dict[str, Any]:
    """Offline TF-style keyword retrieval Q&A over local documents with exact citations."""
    p = Path(file_path).expanduser()
    if not p.is_file():
        return {"ok": False, "error": f"File not found: {p.name}"}
    q_words = [w.lower() for w in _WORD_RE.findall(question or "") if w.lower() not in _STOP and len(w) > 1]
    if not q_words:
        return {"ok": False, "error": "Please enter a clear question."}
    try:
        chunks = _read_doc_chunks(p)
    except Exception as exc:
        return {"ok": False, "error": f"Could not read {p.name}: {str(exc)[:100]}"}
    if not chunks:
        return {"ok": False, "error": "Document appears empty or scanned (use OCR/Vision for image PDFs)."}

    q_set = set(q_words)
    ranked: list[tuple[float, str, str]] = []
    for cite, txt in chunks:
        words = [w.lower() for w in _WORD_RE.findall(txt)]
        if not words:
            continue
        counts = Counter(words)
        overlap = sum(1 for w in q_set if w in counts)
        if overlap == 0:
            continue
        tf_score = sum(min(counts[w], 4) for w in q_set) / math.sqrt(len(words))
        score = overlap * 2.0 + tf_score
        ranked.append((score, cite, re.sub(r"\s+", " ", txt)[:360]))

    if not ranked:
        return {
            "ok": True,
            "file": p.name,
            "confidence": "low",
            "matches": [],
            "answer": f"'{question}' se match karta hua content {p.name} mein nahi mila.",
        }

    top = sorted(ranked, key=lambda x: x[0], reverse=True)[:top_k]
    conf = "high" if top[0][0] >= 4.0 else ("medium" if top[0][0] >= 2.2 else "low")
    matches = [{"citation": c, "score": round(s, 2), "snippet": t} for s, c, t in top]
    answer = f"[{p.name} · {top[0][1]}] {top[0][2]}"
    return {"ok": True, "file": p.name, "confidence": conf, "matches": matches, "answer": answer}


def check_feed_alert(url: str, keyword: str, timeout: float = 8.0) -> dict[str, Any]:
    """Check an RSS/Atom/web URL for headlines or lines matching a keyword."""
    kw = (keyword or "").strip().lower()
    if not kw:
        return {"ok": False, "error": "Keyword required."}
    try:
        raw = _http_get(url, timeout=timeout)
    except Exception as exc:
        return {"ok": False, "error": f"Feed unreachable: {str(exc)[:100]}"}

    hits: list[str] = []
    if "<item" in raw or "<entry" in raw:
        try:
            root = ET.fromstring(raw)
            for tag in ("title", "{http://www.w3.org/2005/Atom}title"):
                for el in root.iter(tag):
                    t = (el.text or "").strip()
                    if kw in t.lower() and t not in hits:
                        hits.append(t[:180])
        except ET.ParseError:
            pass
    if not hits:
        for line in re.split(r"[\r\n]+", re.sub(r"<[^>]+>", " ", raw)):
            clean = re.sub(r"\s+", " ", line).strip()
            if kw in clean.lower() and 5 <= len(clean) <= 200 and clean not in hits:
                hits.append(clean)
            if len(hits) >= 8:
                break
    return {"ok": True, "keyword": keyword, "count": len(hits), "matches": hits[:8]}
