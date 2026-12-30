"""Read-only coding & Git helper: repo status/log, build log analyzer, public GitHub issues/PRs."""

from __future__ import annotations

import json
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

_ERR_RE = re.compile(r"(error|exception|traceback|failed|fatal|syntaxerror|typeerror|nullpointer|crash)", re.I)
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def git_repo_summary(repo_path: str | Path) -> dict[str, Any]:
    """Return read-only branch, status, and last 5 commits (never modifies repo, no shell=True)."""
    p = Path(repo_path).expanduser()
    if not p.is_dir():
        return {"ok": False, "error": f"Directory not found: {repo_path}"}
    try:
        br = subprocess.run(["git", "-C", str(p), "branch", "--show-current"], capture_output=True, text=True, timeout=6, check=False)
        st = subprocess.run(["git", "-C", str(p), "status", "-s"], capture_output=True, text=True, timeout=6, check=False)
        lg = subprocess.run(["git", "-C", str(p), "log", "-n", "5", "--oneline"], capture_output=True, text=True, timeout=6, check=False)
        if br.returncode != 0 and st.returncode != 0:
            return {"ok": False, "error": (st.stderr or br.stderr or "Not a git repository").strip()[:160]}
        changes = [ln for ln in (st.stdout or "").splitlines() if ln.strip()]
        commits = [ln for ln in (lg.stdout or "").splitlines() if ln.strip()]
        return {
            "ok": True,
            "branch": (br.stdout or "").strip() or "(detached)",
            "changed_count": len(changes),
            "changes": changes[:20],
            "recent_commits": commits,
        }
    except FileNotFoundError:
        return {"ok": False, "error": "git CLI not installed on PATH."}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:120]}


def analyze_log_text(raw_text: str, max_findings: int = 12) -> dict[str, Any]:
    """Scan build/runtime log text and highlight error/exception lines with hints."""
    lines = (raw_text or "").splitlines()
    findings: list[dict[str, Any]] = []
    for idx, line in enumerate(lines, start=1):
        if _ERR_RE.search(line):
            findings.append({"line": idx, "text": line.strip()[:220]})
            if len(findings) >= max_findings:
                break
    joined = "\n".join(f["text"].lower() for f in findings)
    hint = "Inspect the first error line above — downstream errors are often cascading."
    if "permission" in joined or "access denied" in joined:
        hint = "File/process permission issue — check if another process locks the file or admin access is required."
    elif "modulenotfounderror" in joined or "cannot find symbol" in joined:
        hint = "Missing dependency/import — verify installed package or class name."
    elif "nullpointer" in joined or "nonetype" in joined:
        hint = "Null reference detected — add a null check before dereferencing."
    elif "timeout" in joined or "connection" in joined:
        hint = "Network timeout — check internet connectivity or target endpoint."
    elif "outofmemory" in joined:
        hint = "Memory limit hit — close parallel processes or lower JVM heap flags."

    return {
        "ok": True,
        "total_lines": len(lines),
        "error_count": len(findings),
        "findings": findings,
        "hint": hint if findings else "No error/exception keywords detected.",
    }


def analyze_log_file(log_path: str | Path) -> dict[str, Any]:
    p = Path(log_path).expanduser()
    if not p.is_file():
        return {"ok": False, "error": f"Log file not found: {log_path}"}
    raw = p.read_text(encoding="utf-8", errors="ignore")[-200_000:]
    res = analyze_log_text(raw)
    res["file"] = p.name
    return res


def fetch_github_issues(repo: str, state: str = "open", limit: int = 8) -> dict[str, Any]:
    """Read-only public GitHub REST API issues/PR list (zero token needed, handles rate limit)."""
    clean_repo = (repo or "").strip()
    if not _REPO_RE.match(clean_repo):
        return {"ok": False, "error": "Repo must be in owner/name format."}
    st = state if state in ("open", "closed", "all") else "open"
    url = f"https://api.github.com/repos/{clean_repo}/issues?state={st}&per_page={max(1, min(15, int(limit)))}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "JarvisAssistant/1.3", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        out = []
        for it in items:
            out.append({
                "number": it.get("number"),
                "title": str(it.get("title", ""))[:140],
                "kind": "pr" if "pull_request" in it else "issue",
                "state": it.get("state"),
                "url": it.get("html_url"),
            })
        return {"ok": True, "repo": clean_repo, "items": out}
    except Exception as exc:
        return {"ok": False, "error": f"GitHub API error: {str(exc)[:120]}"}
