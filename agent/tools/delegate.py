from .base import schema
from settings import SUBAGENT_MAX

SCHEMA = schema(
    "delegate",
    f"Run up to {SUBAGENT_MAX} independent sub-agents IN PARALLEL and get their results back together. Use it when a job splits into "
    "separate parts that don't depend on each other (research 4 competitors, check 3 websites, write 3 independent modules, review "
    "several files): total time is the slowest part, not the sum. Each task needs a self-contained `goal` with all context it needs "
    "(sub-agents can't see this chat). They can read/search files, search/fetch the web, write files and run throw-away shell commands, "
    "but not talk to the user or use the browser. Don't delegate tiny steps or things that depend on each other.",
    {"tasks": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "goal": {"type": "string"}},
                                          "required": ["goal"]}}},
    ["tasks"],
)


def run(args):
    from agent import subagent
    tasks = [t for t in (args.get("tasks") or []) if isinstance(t, dict) and t.get("goal")]
    if not tasks:
        return {"error": "Give at least one task with a goal"}
    return {"results": subagent.run_many(tasks), "note": "Check the results, fix gaps yourself, then combine them for the user."}


TOOLS = {"delegate": (SCHEMA, run)}
