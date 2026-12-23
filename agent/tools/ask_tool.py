from agent import ask
from context import current_chat_id

from .base import schema

SCHEMA = schema(
    "ask_user",
    "Ask the user a question with 2-6 tap-able buttons and WAIT for the answer (up to timeout_seconds). Use it to confirm anything "
    "destructive, public or irreversible (deleting, deploying, posting, buying, submitting forms, sending messages) and to choose "
    "between real alternatives when guessing would be expensive. Not for trivia: for cheap decisions just decide. "
    "If answer is null (timeout), do NOT do the action.",
    {"question": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}, "description": "2-6 short labels, e.g. ['Yes, delete', 'No']"},
     "timeout_seconds": {"type": "integer", "description": "Default 120, max 300."}},
    ["question", "options"],
)


def run(args):
    opts = args.get("options") or []
    if len(opts) < 2:
        return {"error": "Give at least 2 options"}
    return ask.ask(current_chat_id.get(), str(args.get("question") or "?")[:500], opts, max(10, min(int(args.get("timeout_seconds") or 120), 300)))


TOOLS = {"ask_user": (SCHEMA, run)}
