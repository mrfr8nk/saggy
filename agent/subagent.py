"""Sub-agents: focused workers the main agent can run IN PARALLEL (research five sites at once, review several files,
build independent pieces). Each has its own short conversation and a restricted toolset; only the main agent talks to the user.
Wall-clock for N independent jobs is roughly the slowest one instead of the sum.
"""
import contextvars
import json
import time
from concurrent.futures import ThreadPoolExecutor

from agent import cancel, core
from agent.tools import BUILTIN, execute
from context import current_chat_id
from settings import SUBAGENT_MAX

ALLOWED = {"read_file", "list_files", "grep", "glob", "web_search", "web_fetch", "analyze_file", "write_file", "edit_file", "shell"}
SYSTEM = ("You are a focused sub-agent working for a main agent. Do exactly the task you are given, using tools when needed, then "
          "reply with a concise result (max 200 words): concrete findings, file paths you created/changed, and anything that failed. "
          "You cannot talk to the user. `shell` runs in your own throw-away shell (no state shared with others). Stay inside your task: "
          "other sub-agents work on other parts at the same time, so only touch the files your task names.")


def _schemas():
    return [BUILTIN[n][0] for n in ALLOWED if n in BUILTIN]


def run_one(name: str, goal: str, max_steps: int = 12, budget: int = 240) -> dict:
    t0, chat_id = time.monotonic(), current_chat_id.get()
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": goal}]
    steps = 0
    try:
        for steps in range(1, max_steps + 1):
            if cancel.is_set(chat_id):
                return {"name": name, "result": "(stopped by user)", "steps": steps}
            if time.monotonic() - t0 > budget:
                return {"name": name, "result": "(ran out of time) partial progress is in the files", "steps": steps}
            msg = core._call_model(msgs, _schemas())
            msgs.append(core._as_dict(msg))
            if not msg.tool_calls:
                return {"name": name, "result": (msg.content or "").strip()[:2500] or "(no output)", "steps": steps,
                        "seconds": round(time.monotonic() - t0, 1)}
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                    if tc.function.name not in ALLOWED:
                        res = {"error": f"{tc.function.name} is not available to sub-agents"}
                    else:
                        if tc.function.name == "shell":
                            args["fresh"] = True
                        res = execute(tc.function.name, args)
                except Exception as e:
                    res = {"error": f"{type(e).__name__}: {e}"}
                msgs.append({"role": "tool", "tool_call_id": tc.id, "content": core._truncate(json.dumps(res, default=str, ensure_ascii=False))[:4000]})
        return {"name": name, "result": "(step limit reached)", "steps": steps}
    except Exception as e:
        return {"name": name, "error": f"{type(e).__name__}: {e}", "steps": steps}


def run_many(tasks: list[dict]) -> list[dict]:
    tasks = tasks[:SUBAGENT_MAX]
    with ThreadPoolExecutor(max_workers=len(tasks), thread_name_prefix="sub") as ex:
        futs = [ex.submit(contextvars.copy_context().run, run_one, str(t.get("name") or f"task{i + 1}")[:30], str(t.get("goal") or "")[:3000])
                for i, t in enumerate(tasks)]
        return [f.result() for f in futs]
