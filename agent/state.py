"""Small per-chat state kept on disk inside the workspace (.agent/): plan, notes, active project.

It lives next to the work so it survives /reset and restarts, and so the agent can pick a build back up later.
"""
import json
import threading

from agent.workspace import chat_dir, share_upwards

_lock = threading.Lock()
NOTES_PROMPT_CHARS = 2500


def _dir():
    d = chat_dir() / ".agent"
    d.mkdir(exist_ok=True)
    share_upwards(d)
    return d


def _write(path, text: str):
    path.write_text(text, encoding="utf-8")
    share_upwards(path)


# ---- generic json state ------------------------------------------------------------
def load(name: str, default):
    try:
        return json.loads((_dir() / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(name: str, value) -> None:
    with _lock:
        _write(_dir() / f"{name}.json", json.dumps(value, ensure_ascii=False, indent=1))


# ---- plan --------------------------------------------------------------------------
STATUSES = ("pending", "doing", "done", "skipped", "failed")
ICON = {"pending": "⬜", "doing": "🔄", "done": "✅", "skipped": "➖", "failed": "❌"}


def get_plan() -> list[dict]:
    return load("plan", [])


def set_plan(tasks: list) -> list[dict]:
    clean = []
    for t in tasks[:30]:
        if isinstance(t, str):
            t = {"text": t}
        text = str(t.get("text") or t.get("task") or "").strip()[:140]
        status = t.get("status") if t.get("status") in STATUSES else "pending"
        if text:
            clean.append({"text": text, "status": status})
    save("plan", clean)
    return clean


def render_plan(plan: list[dict] | None = None) -> str:
    plan = get_plan() if plan is None else plan
    if not plan:
        return ""
    done = sum(t["status"] in ("done", "skipped") for t in plan)
    return f"📋 Plan {done}/{len(plan)}\n" + "\n".join(f"{ICON[t['status']]} {t['text']}" for t in plan)


def unfinished(plan: list[dict] | None = None) -> list[dict]:
    return [t for t in (get_plan() if plan is None else plan) if t["status"] in ("pending", "doing")]


# ---- notes (persistent scratchpad shown to the agent every turn) ----------------------
def get_notes() -> str:
    try:
        return (_dir() / "NOTES.md").read_text(encoding="utf-8")
    except OSError:
        return ""


def set_notes(text: str) -> None:
    with _lock:
        _write(_dir() / "NOTES.md", text[:20000])


# ---- active project ----------------------------------------------------------------
def active_project() -> str | None:
    return load("project", {}).get("name")


def set_active_project(name: str | None) -> None:
    save("project", {"name": name})
