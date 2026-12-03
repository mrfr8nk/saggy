from agent import scheduler
from context import current_chat_id

from .base import schema

SCHEMA = schema(
    "schedule",
    "Reminders and scheduled work. action=add: `when` is 'in 30m', 'in 2h' or 'YYYY-MM-DD HH:MM' (user's timezone; use the Now "
    "line in your prompt to compute it); mode=remind sends `text` as a message, mode=task runs `text` as a fresh instruction to you "
    "at that time and sends the result; `every` ('1h', '1d') repeats. action=list | cancel (id).",
    {"action": {"type": "string", "enum": ["add", "list", "cancel"]}, "when": {"type": "string"}, "text": {"type": "string"},
     "mode": {"type": "string", "enum": ["remind", "task"]}, "every": {"type": "string"}, "id": {"type": "integer"}},
    ["action"],
)


def run(args):
    chat_id, a = current_chat_id.get(), args.get("action")
    try:
        if a == "add":
            if not args.get("when") or not args.get("text"):
                return {"error": "add needs `when` and `text`"}
            return scheduler.add(chat_id, args["when"], args["text"], args.get("mode") or "remind", args.get("every"))
        if a == "list":
            return {"scheduled": scheduler.listing(chat_id)}
        if a == "cancel":
            return {"ok": scheduler.cancel(chat_id, int(args.get("id") or 0))}
    except ValueError as e:
        return {"error": str(e)}
    return {"error": "action must be add, list or cancel"}


TOOLS = {"schedule": (SCHEMA, run)}
