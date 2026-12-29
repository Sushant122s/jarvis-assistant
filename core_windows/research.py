"""Free Internet & Research Intelligence (zero API keys): Wikipedia, Currency, News, Reports."""

from __future__ import annotations

import datetime
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from core_windows.config import get_data_dir
from core_windows.security import sanitize_untrusted_text


def _get_json(url: str, timeout: int = 6) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "JarvisResearch/0.5"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def convert_currency(amount: float, from_cur: str, to_cur: str) -> dict[str, Any]:
    """Convert currency using free Frankfurter API (no key required)."""
    f_cur = (from_cur or "USD").strip().upper()[:3]
    t_cur = (to_cur or "INR").strip().upper()[:3]
    amt = float(amount)
    if amt <= 0:
        return {"ok": False, "error": "Amount must be positive."}
    if f_cur == t_cur:
        return {"ok": True, "amount": amt, "from": f_cur, "to": t_cur, "result": round(amt, 2), "date": ""}
    try:
        url = f"https://api.frankfurter.app/latest?amount={amt}&from={f_cur}&to={t_cur}"
        data = _get_json(url)
        val = data.get("rates", {}).get(t_cur)
        if val is None:
            return {"ok": False, "error": f"Rate unavailable for {f_cur}->{t_cur}."}
        return {
            "ok": True,
            "amount": amt,
            "from": f_cur,
            "to": t_cur,
            "result": round(float(val), 2),
            "date": data.get("date", ""),
            "source": "frankfurter.app",
        }
    except Exception:
        return {"ok": False, "error": "Currency service offline."}


def fetch_wikipedia_summary(topic: str) -> dict[str, Any]:
    """Fetch concise cited summary from Wikipedia REST API (free, no key)."""
    q = (topic or "").strip()
    if not q:
        return {"ok": False, "error": "Topic is required."}
    try:
        enc = urllib.parse.quote(q.replace(" ", "_"))
        data = _get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{enc}")
        extract = sanitize_untrusted_text(data.get("extract", ""), max_chars=900)
        url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
        if not extract:
            return {"ok": False, "error": "No summary found."}
        return {
            "ok": True,
            "title": data.get("title", q),
            "summary": extract,
            "source_url": url,
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
        }
    except Exception:
        return {"ok": False, "error": "Wikipedia summary unavailable."}


def fetch_news_for_topic(topic: str = "", limit: int = 5) -> list[dict[str, str]]:
    """Fetch Google News RSS headlines (general or topic-specific)."""
    if topic.strip():
        q = urllib.parse.quote_plus(topic.strip())
        url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    else:
        url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
    req = urllib.request.Request(url, headers={"User-Agent": "JarvisResearch/0.5"})
    with urllib.request.urlopen(req, timeout=6) as r:
        root = ET.fromstring(r.read())
    out: list[dict[str, str]] = []
    for item in root.findall("./channel/item")[:limit]:
        title = sanitize_untrusted_text(item.findtext("title") or "", 180)
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if title:
            out.append({"title": title, "link": link, "published": pub})
    return out


def generate_research_report(topic: str) -> dict[str, Any]:
    """Build a multi-source cited Markdown research report saved to reports/."""
    clean = (topic or "").strip()
    if not clean:
        return {"ok": False, "error": "Topic is required."}

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    wiki = fetch_wikipedia_summary(clean)
    try:
        news = fetch_news_for_topic(clean, limit=5)
    except Exception:
        news = []

    sources: list[str] = []
    lines = [
        f"# Research Report: {clean}",
        f"**Generated:** {now}",
        "",
        "## Overview (Wikipedia)",
    ]
    if wiki.get("ok"):
        lines.append(wiki["summary"])
        if wiki.get("source_url"):
            sources.append(wiki["source_url"])
            lines.append(f"\n*Source:* {wiki['source_url']}")
    else:
        lines.append("_Wikipedia summary unavailable (offline or ambiguous title)._")

    lines.append("\n## Latest News Headlines")
    if news:
        for n in news:
            lines.append(f"- **{n['title']}** ({n['published']})")
            if n.get("link"):
                sources.append(n["link"])
                lines.append(f"  - {n['link']}")
    else:
        lines.append("_No live news retrieved._")

    lines.append("\n## Confidence & Verification Note")
    confidence = 0.85 if (wiki.get("ok") and news) else (0.65 if (wiki.get("ok") or news) else 0.2)
    lines.append(f"- Estimated confidence: **{int(confidence * 100)}%** ({len(sources)} source URLs)")
    lines.append("- Automated summary — verify critical numbers independently.")

    reports_dir = get_data_dir() / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    slug = "".join(c if c.isalnum() else "_" for c in clean.lower())[:36].strip("_") or "topic"
    fname = f"research_{slug}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    fpath = reports_dir / fname
    fpath.write_text("\n".join(lines), encoding="utf-8")

    return {
        "ok": True,
        "topic": clean,
        "confidence": confidence,
        "sources_count": len(sources),
        "report_path": str(fpath),
        "report_name": fname,
        "preview": "\n".join(lines[:14]),
    }


def fetch_crypto_price(coin_id: str = "bitcoin", vs_currency: str = "inr") -> dict[str, Any]:
    """Fetch live crypto price via free CoinGecko API (zero key)."""
    cid = (coin_id or "bitcoin").strip().lower()
    vs = (vs_currency or "inr").strip().lower()[:5]
    try:
        url = f"https://api.coingecko.com/api/v3/simple/price?ids={urllib.parse.quote(cid)}&vs_currencies={urllib.parse.quote(vs)}&include_24hr_change=true"
        data = _get_json(url)
        entry = data.get(cid)
        if not entry or vs not in entry:
            return {"ok": False, "error": f"Coin '{cid}' not found."}
        chg = entry.get(f"{vs}_24h_change")
        return {
            "ok": True,
            "coin": cid,
            "currency": vs.upper(),
            "price": entry[vs],
            "change_24h": round(float(chg), 2) if chg is not None else 0.0,
            "source": "coingecko.com",
        }
    except Exception:
        return {"ok": False, "error": "Crypto price service offline."}


def ping_website(url: str) -> dict[str, Any]:
    """Check if an http/https website is reachable and measure latency."""
    parsed = urllib.parse.urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return {"ok": False, "error": "Valid http/https URL required."}
    import time as _t
    t0 = _t.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "JarvisPing/1.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            ms = int(round((_t.perf_counter() - t0) * 1000))
            return {"ok": True, "url": url, "status": r.status, "latency_ms": ms}
    except Exception as exc:
        return {"ok": False, "url": url, "error": str(exc)[:100]}
