"""Lightweight persistent async multi-step workflow/agent runner (Module 11)."""

from __future__ import annotations

import datetime
import json
import threading
from pathlib import Path
from typing import Any

from core_windows import actions_win, docs_intel, research
from core_windows.config import get_data_dir
from core_windows.life import LifeStore
from core_windows.memory import MemoryStore

_CANCEL_FLAGS: set[int] = set()
_LOCK = threading.Lock()


def cancel_task(task_id: int, life: LifeStore) -> bool:
    with _LOCK:
        _CANCEL_FLAGS.add(int(task_id))
    row = life.get_agent_task(task_id)
    if not row:
        return False
    life.update_agent_task(task_id, status="cancelled", result_summary="Cancelled by user.")
    life.log_audit("agent_cancel", f"Task #{task_id} ({row['workflow']})")
    return True


def _is_cancelled(task_id: int) -> bool:
    with _LOCK:
        return task_id in _CANCEL_FLAGS


def start_workflow(
    workflow: str,
    params: dict[str, Any] | None,
    *,
    life: LifeStore,
    memory: MemoryStore,
    monthly_budget: float = 0.0,
    city: str = "Delhi",
    sync: bool = False,
) -> dict[str, Any]:
    """Queue and run a real multi-step workflow with progress, checkpoints, and output verification."""
    wf = (workflow or "").strip().lower()
    p = params if isinstance(params, dict) else {}
    allowed = {"morning_briefing", "research_topic", "duplicate_scan", "organize_preview", "expense_report"}
    if wf not in allowed:
        return {"ok": False, "error": f"Unknown workflow: {wf}"}

    task = life.create_agent_task(wf, json.dumps(p))
    tid = int(task["id"])
    life.log_audit("agent_start", f"Task #{tid} workflow={wf}")

    def _run() -> None:
        try:
            life.update_agent_task(tid, status="running", progress=15)
            if _is_cancelled(tid):
                return

            if wf == "morning_briefing":
                stats = actions_win.execute_action("system_stats", {})["data"]
                life.update_agent_task(tid, progress=40)
                w = actions_win.execute_action("get_weather", {"city": city})
                life.update_agent_task(tid, progress=65)
                todos = [t for t in memory.list_todos() if not t["done"]]
                habits = life.list_habits()
                exp = life.expense_summary(monthly_budget)
                if _is_cancelled(tid):
                    return
                lines = [
                    f"# Morning Briefing ({datetime.date.today().isoformat()})",
                    f"- **System:** CPU {stats.get('cpu_percent')}%, RAM {stats.get('ram_percent')}%, Disk {stats.get('disk_percent')}%, Battery {stats.get('battery_percent')}%",
                    f"- **Weather:** {w.get('summary') if w.get('ok') else 'Offline'}",
                    f"- **Pending To-Dos:** {len(todos)}",
                    f"- **Habits Tracked:** {len(habits)}",
                    f"- **Monthly Expenses:** {exp['total']}" + (f" / {monthly_budget} ({exp['budget_pct']}%)" if monthly_budget > 0 else ""),
                ]
                out_dir = get_data_dir() / "reports"
                out_dir.mkdir(parents=True, exist_ok=True)
                out_path = out_dir / f"briefing_{datetime.date.today().isoformat()}.md"
                out_path.write_text("\n".join(lines), encoding="utf-8")
                life.update_agent_task(
                    tid, status="completed", progress=100,
                    result_summary=f"Briefing ready: {len(todos)} pending to-dos, {exp['total']} spent this month.",
                    output_path=str(out_path),
                )

            elif wf == "research_topic":
                topic = str(p.get("topic", "")).strip()
                if not topic:
                    life.update_agent_task(tid, status="failed", progress=100, result_summary="Topic missing.")
                    return
                life.add_search(topic, "research_agent")
                life.update_agent_task(tid, progress=45)
                rep = research.generate_research_report(topic)
                if _is_cancelled(tid):
                    return
                life.update_agent_task(
                    tid, status="completed", progress=100,
                    result_summary=f"Report saved ({rep['sources_count']} sources, {int(rep['confidence']*100)}% confidence).",
                    output_path=rep["report_path"],
                )

            elif wf == "duplicate_scan":
                target = Path(str(p.get("folder") or (Path.home() / "Downloads")))
                res = docs_intel.find_duplicates(target)
                life.update_agent_task(tid, progress=85)
                if _is_cancelled(tid):
                    return
                if not res["ok"]:
                    life.update_agent_task(tid, status="failed", progress=100, result_summary=res.get("error", "Scan failed"))
                    return
                life.update_agent_task(
                    tid, status="completed", progress=100,
                    result_summary=f"Scanned {res['scanned']} files in {target.name}: {res['count']} duplicate group(s).",
                    output_path="",
                )

            elif wf == "organize_preview":
                target = Path(str(p.get("folder") or (Path.home() / "Downloads")))
                plan = docs_intel.plan_organize_folder(target)
                if not plan["ok"]:
                    life.update_agent_task(tid, status="failed", progress=100, result_summary=plan.get("error", "Preview failed"))
                    return
                life.update_agent_task(
                    tid, status="completed", progress=100,
                    result_summary=f"Preview ready: {plan['count']} files in {target.name} can be organized.",
                    output_path="",
                )

            elif wf == "expense_report":
                out_dir = get_data_dir() / "reports"
                csv_path = life.export_expense_csv(out_dir / f"expenses_{datetime.date.today().strftime('%Y_%m')}.csv")
                exp = life.expense_summary(monthly_budget)
                life.update_agent_task(
                    tid, status="completed", progress=100,
                    result_summary=f"Exported {exp['count']} expenses (total {exp['total']}).",
                    output_path=str(csv_path),
                )
        except Exception as exc:
            life.update_agent_task(tid, status="failed", progress=100, result_summary=str(exc)[:180])
        finally:
            with _LOCK:
                _CANCEL_FLAGS.discard(tid)

    if sync:
        _run()
        return {"ok": True, "task": life.get_agent_task(tid)}

    th = threading.Thread(target=_run, daemon=True)
    th.start()
    return {"ok": True, "task": task}
