from agent import state

from .base import schema

SCHEMA = schema(
    "notes",
    "Persistent notes for this chat (survive /reset and restarts, shown to you at the top of every turn). Keep them short: "
    "the user's goals and preferences, project decisions (stack, ports, file layout), what is done and what is next. "
    "Update them at the end of any build so you can resume later. action: read | append | replace.",
    {"action": {"type": "string", "enum": ["read", "append", "replace"]}, "text": {"type": "string"}},
    ["action"],
)


def run(args):
    a, text = args.get("action"), args.get("text") or ""
    if a == "read":
        return {"notes": state.get_notes() or "(empty)"}
    if a == "append":
        state.set_notes((state.get_notes().rstrip() + "\n" + text.strip()).strip())
    elif a == "replace":
        state.set_notes(text.strip())
    else:
        return {"error": "action must be read, append or replace"}
    return {"ok": True, "chars": len(state.get_notes())}


TOOLS = {"notes": (SCHEMA, run)}
