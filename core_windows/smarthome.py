"""Real Home Assistant REST API integration (Module 07 — dormant until HA_URL + HA_TOKEN set)."""

from __future__ import annotations

import json
import urllib.request
from typing import Any


def list_entities(ha_url: str, ha_token: str) -> dict[str, Any]:
    url = (ha_url or "").strip().rstrip("/")
    tok = (ha_token or "").strip()
    if not url or not tok:
        return {"ok": False, "status": "not_configured", "entities": []}
    try:
        req = urllib.request.Request(
            f"{url}/api/states",
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            states = json.loads(r.read().decode("utf-8"))
        filtered = [
            {"entity_id": s["entity_id"], "state": s["state"], "name": s.get("attributes", {}).get("friendly_name", s["entity_id"])}
            for s in states
            if str(s.get("entity_id", "")).split(".", 1)[0] in ("light", "switch", "fan", "climate", "sensor", "binary_sensor")
        ][:40]
        return {"ok": True, "status": "connected", "entities": filtered}
    except Exception as exc:
        return {"ok": False, "status": "error", "error": str(exc)[:120], "entities": []}


def call_service(ha_url: str, ha_token: str, entity_id: str, action: str = "toggle") -> dict[str, Any]:
    url = (ha_url or "").strip().rstrip("/")
    tok = (ha_token or "").strip()
    if not url or not tok:
        return {"ok": False, "error": "Home Assistant not configured."}
    domain = entity_id.split(".", 1)[0] if "." in entity_id else ""
    if domain not in ("light", "switch", "fan") or action not in ("turn_on", "turn_off", "toggle"):
        return {"ok": False, "error": "Only light/switch/fan turn_on/turn_off/toggle allowed."}
    try:
        req = urllib.request.Request(
            f"{url}/api/services/{domain}/{action}",
            data=json.dumps({"entity_id": entity_id}).encode("utf-8"),
            headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return {"ok": 200 <= r.status < 300, "entity_id": entity_id, "action": action}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:120]}
