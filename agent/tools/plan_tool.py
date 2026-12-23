from agent import state

from .base import schema

SCHEMA = schema(
    "update_plan",
    "Your task checklist, shown live to the user. Call it FIRST for any job with 3+ steps (build, research, multi-file "
    "change), then again whenever a step starts or finishes (send the FULL list each time). Exactly one item should be "
    "'doing'. Statuses: pending, doing, done, skipped, failed. The turn is not finished while items are pending/doing: "
    "mark them done/skipped or keep working. Skip it for simple questions.",
    {"tasks": {"type": "array", "description": "Full ordered list.",
               "items": {"type": "object", "properties": {
                   "text": {"type": "string", "description": "Short imperative step."},
                   "status": {"type": "string", "enum": list(state.STATUSES)}}, "required": ["text", "status"]}}},
    ["tasks"],
)


def run(args):
    plan = state.set_plan(args.get("tasks") or [])
    left = state.unfinished(plan)
    return {"ok": True, "total": len(plan), "remaining": len(left)}


TOOLS = {"update_plan": (SCHEMA, run)}
