from agent import guard, procs
from agent.builder import project_path, slug
from agent.workspace import chat_dir, resolve
from context import current_chat_id

from .base import schema

SCHEMA = schema(
    "process",
    "Manage long-running background processes: dev servers, watchers, bots. action=start runs `command` detached, gives it a "
    "free port in $PORT (or write {PORT} in the command; bind 127.0.0.1), waits until the port answers and returns "
    "local_url + the first log lines. Also: list, logs, stop (one name, or all if no name). Servers stop after a few hours. "
    "To show the user a running app use `preview`. cwd defaults to the active project.",
    {"action": {"type": "string", "enum": ["start", "list", "logs", "stop"]},
     "name": {"type": "string", "description": "Short id, e.g. 'web'."},
     "command": {"type": "string", "description": "For start. Example: python3 app.py"},
     "cwd": {"type": "string", "description": "Workspace-relative directory; default = active project."},
     "needs_port": {"type": "boolean", "description": "Default true. False for bots/workers that open no port."},
     "wait_seconds": {"type": "integer", "description": "How long to wait for readiness (default 8, max 60)."},
     "lines": {"type": "integer", "description": "For logs: number of lines (default 60)."}},
    ["action"],
)


def run(args):
    chat_id, a = current_chat_id.get(), args.get("action")
    name = slug(args["name"]) if args.get("name") else None
    if a == "list":
        return {"processes": procs.listing(chat_id)}
    if a == "logs":
        return procs.logs(chat_id, name or "web", int(args.get("lines") or 60))
    if a == "stop":
        return procs.stop(chat_id, name)
    if a == "start":
        command = (args.get("command") or "").strip()
        if not command or not name:
            return {"error": "start needs `name` and `command`"}
        verdict = guard.check(command)
        if verdict:
            return guard.blocked(*verdict)
        try:
            cwd = resolve(args["cwd"]) if args.get("cwd") else project_path()
        except ValueError:
            cwd = chat_dir()
        wait = max(1, min(int(args.get("wait_seconds") or 8), 60))
        return procs.start(chat_id, chat_dir(), name, command, cwd, wait=wait, with_port=args.get("needs_port") is not False)
    return {"error": "action must be start, list, logs or stop"}


TOOLS = {"process": (SCHEMA, run)}
