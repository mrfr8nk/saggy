import os

from agent import cancel, guard, sandbox, shellsession
from agent.notify import make_notifier
from agent.workspace import chat_dir
from context import current_chat_id
from settings import SHELL_DEFAULT_TIMEOUT, SHELL_MAX_TIMEOUT

from .base import schema

SCHEMA = schema(
    "shell",
    "Run a bash command in this chat's persistent shell: `cd`, `export`, activated venvs and functions carry over "
    "between calls, so work like a developer in one terminal. Multi-line scripts and heredocs are fine. Output is "
    "stdout+stderr merged (long output keeps the start and the end). Use it for python/node, pip/npm, git, ffmpeg, "
    f"tests, builds. Default timeout {SHELL_DEFAULT_TIMEOUT}s, max {SHELL_MAX_TIMEOUT}s (set timeout_seconds for npm install etc.). "
    "NEVER start servers/watchers here (no trailing `&`, nohup): use the `process` tool. Chain steps with `&&` to save "
    "round trips. `say \"text\"` sends the user a progress note immediately (max 10 per command). "
    "Dangerous commands are blocked; destructive ones need confirmed=true (only after the user said yes). "
    "fresh=true runs it in a throw-away shell instead (no state in or out).",
    {
        "command": {"type": "string", "description": "Command or script to execute."},
        "timeout_seconds": {"type": "integer", "description": f"Optional timeout, 1-{SHELL_MAX_TIMEOUT}."},
        "confirmed": {"type": "boolean", "description": "True ONLY if the user explicitly approved this exact action."},
        "fresh": {"type": "boolean", "description": "Run in an isolated one-off shell."},
    },
    ["command"],
)

_PRELUDE = "say() { printf '%s %s\\n' '::say::' \"$*\"; }\n"  # for the one-shot path


def run(args):
    command = (args.get("command") or "").strip()
    if not command:
        return {"error": "Empty command"}
    verdict = guard.check(command)
    if verdict and not (verdict[0] == "confirm" and args.get("confirmed") is True):
        return guard.blocked(*verdict)
    if guard.background_use(command):
        return {"error": "Backgrounding (`&`, nohup, setsid) is not allowed in `shell`: the child would hold the shell open. "
                         "Start servers/watchers with the `process` tool (action=start), then use `shell` for everything else."}

    timeout = max(1, min(int(args.get("timeout_seconds") or SHELL_DEFAULT_TIMEOUT), SHELL_MAX_TIMEOUT))
    chat_id = current_chat_id.get()
    notify = make_notifier(chat_id)
    base = chat_dir()

    if shellsession.AVAILABLE and not args.get("fresh"):
        result = shellsession.get(chat_id, base).run(command, timeout, on_say=notify, cancel=cancel.flag(chat_id))
        if result.pop("restarted", None) is None:
            pass
    else:
        full = (_PRELUDE + command) if os.name == "posix" else command
        res = sandbox.run(full, shell=True, cwd=base, timeout=timeout, on_say=notify)
        result = {"output": (res["stdout"] + (("\n" + res["stderr"]) if res["stderr"] else "")).strip(),
                  "returncode": res["returncode"], "timed_out": res["timed_out"]}

    if notify.state["sent"]:
        result["sent_to_user"] = notify.state["sent"]
        if notify.state["dropped"]:
            result["say_limit_hit"] = f"{notify.state['dropped']} more say lines were dropped (max 10 per command)"
    if result.get("timed_out"):
        result["error"] = f"Command timed out after {timeout}s and was killed (shell state was reset; cwd kept)"
    elif result.get("cancelled"):
        result["error"] = "Stopped by the user (/stop)"
    elif result.get("shell_exited"):
        result["note"] = "The command exited the shell; a fresh one starts on the next call."
    return result


TOOLS = {"shell": (SCHEMA, run)}
