"""Proactive Intelligence engine: real low-battery, RAM/disk, budget, and deadline alerts."""

from __future__ import annotations

import datetime
from typing import Any

from core_windows.life import LifeStore


def evaluate_alerts(
    stats: dict[str, Any],
    life: LifeStore,
    *,
    monthly_budget: float = 0.0,
) -> list[dict[str, str]]:
    """Compute actionable, real alerts with minimal false positives."""
    alerts: list[dict[str, str]] = []

    bat = stats.get("battery_percent")
    plugged = stats.get("battery_plugged")
    if bat is not None and bat <= 20 and not plugged:
        alerts.append({
            "id": "low_battery",
            "severity": "warn",
            "title": f"Low Battery ({bat}%)",
            "detail": "Charger connect kar lo warna laptop sleep ho sakta hai.",
        })

    ram = float(stats.get("ram_percent") or 0)
    if ram >= 88:
        alerts.append({
            "id": "high_ram",
            "severity": "warn",
            "title": f"High RAM Usage ({ram:.0f}%)",
            "detail": "Unused browser tabs/apps band karne se speed better hogi.",
        })

    disk = float(stats.get("disk_percent") or 0)
    if disk >= 90:
        alerts.append({
            "id": "low_disk",
            "severity": "warn",
            "title": f"Low Disk Space ({disk:.0f}% used)",
            "detail": "Downloads cleanup ya duplicate scan chala kar space banao.",
        })

    if monthly_budget > 0:
        exp = life.expense_summary(monthly_budget)
        if exp["budget_pct"] >= 80:
            alerts.append({
                "id": "budget_alert",
                "severity": "warn" if exp["budget_pct"] < 100 else "critical",
                "title": f"Budget Alert ({exp['budget_pct']:.0f}% used)",
                "detail": f"Is mahine {exp['total']} / {monthly_budget} kharch ho chuke hain.",
            })

    today = datetime.date.today()
    for g in life.list_goals():
        if g["done"] or not g.get("due_date"):
            continue
        try:
            due = datetime.date.fromisoformat(g["due_date"])
            diff = (due - today).days
            if 0 <= diff <= 2:
                alerts.append({
                    "id": f"goal_{g['id']}",
                    "severity": "info",
                    "title": f"Deadline Soon: {g['title']}",
                    "detail": "Aaj due hai!" if diff == 0 else f"{diff} din mein due ({g['due_date']}).",
                })
            elif diff < 0:
                alerts.append({
                    "id": f"goal_over_{g['id']}",
                    "severity": "warn",
                    "title": f"Overdue Goal: {g['title']}",
                    "detail": f"Due date thi {g['due_date']}.",
                })
        except ValueError:
            continue

    today_md = today.strftime("%m-%d")
    tmrw_md = (today + datetime.timedelta(days=1)).strftime("%m-%d")
    for b in life.list_birthdays():
        if b["month_day"] == today_md:
            alerts.append({
                "id": f"bday_{b['id']}",
                "severity": "info",
                "title": f"🎂 Birthday Today: {b['name']}",
                "detail": "Wish karna mat bhoolna!",
            })
        elif b["month_day"] == tmrw_md:
            alerts.append({
                "id": f"bday_tmrw_{b['id']}",
                "severity": "info",
                "title": f"🎂 Birthday Tomorrow: {b['name']}",
                "detail": f"Kal ({b['month_day']}) birthday hai.",
            })

    return alerts
