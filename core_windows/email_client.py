"""Real TLS IMAP/SMTP Email Client (pure stdlib, dormant until credentials configured via DPAPI)."""

from __future__ import annotations

import email
import imaplib
import smtplib
from email.header import decode_header
from email.message import EmailMessage
from typing import Any


def _decode_hdr(val: str | None) -> str:
    if not val:
        return ""
    parts = decode_header(val)
    out = []
    for chunk, enc in parts:
        if isinstance(chunk, bytes):
            out.append(chunk.decode(enc or "utf-8", errors="ignore"))
        else:
            out.append(str(chunk))
    return "".join(out).strip()


def fetch_recent_inbox(
    email_addr: str,
    app_password: str,
    imap_host: str = "imap.gmail.com",
    limit: int = 8,
) -> dict[str, Any]:
    """Read recent inbox subjects/senders strictly over IMAP SSL."""
    addr = (email_addr or "").strip()
    pwd = (app_password or "").strip()
    if not addr or not pwd:
        return {"ok": False, "status": "not_configured", "messages": []}
    try:
        mail = imaplib.IMAP4_SSL(imap_host, 993, timeout=8)
        mail.login(addr, pwd)
        mail.select("INBOX", readonly=True)
        _, ids_raw = mail.search(None, "ALL")
        ids = (ids_raw[0] or b"").split()
        recent = list(reversed(ids[-limit:]))
        messages = []
        for mid in recent:
            _, msg_data = mail.fetch(mid, "(RFC822.HEADER)")
            if not msg_data or not isinstance(msg_data[0], tuple):
                continue
            parsed = email.message_from_bytes(msg_data[0][1])
            messages.append({
                "id": mid.decode("ascii", errors="ignore"),
                "from": _decode_hdr(parsed.get("From")),
                "subject": _decode_hdr(parsed.get("Subject")),
                "date": _decode_hdr(parsed.get("Date")),
            })
        mail.logout()
        return {"ok": True, "status": "connected", "messages": messages}
    except Exception as exc:
        return {"ok": False, "status": "error", "error": str(exc)[:140], "messages": []}


def send_email_tls(
    email_addr: str,
    app_password: str,
    to_addr: str,
    subject: str,
    body: str,
    smtp_host: str = "smtp.gmail.com",
    *,
    confirmed: bool = False,
) -> dict[str, Any]:
    """Send email over SMTP SSL ONLY after explicit user confirmation."""
    addr = (email_addr or "").strip()
    pwd = (app_password or "").strip()
    to_clean = (to_addr or "").strip()
    if not addr or not pwd:
        return {"ok": False, "error": "Email credentials not configured."}
    if not to_clean or "@" not in to_clean:
        return {"ok": False, "error": "Valid recipient email required."}
    if not confirmed:
        return {
            "ok": False,
            "requires_confirm": True,
            "confirm_prompt": f"Send email to {to_clean} with subject '{subject}'?",
        }
    try:
        msg = EmailMessage()
        msg["From"] = addr
        msg["To"] = to_clean
        msg["Subject"] = (subject or "").strip()[:160]
        msg.set_content(body or "")
        with smtplib.SMTP_SSL(smtp_host, 465, timeout=10) as smtp:
            smtp.login(addr, pwd)
            smtp.send_message(msg)
        return {"ok": True, "to": to_clean, "subject": subject}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:140]}
