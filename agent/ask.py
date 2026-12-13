"""ask_user: the agent asks a question with tap-able WhatsApp buttons and waits for the answer (confirmations, choices).

Up to 3 options are shown as reply buttons, 4-6 as a pop-up list. The person can also just type the option's text or its
number. Only the person the question was sent to can answer it.
"""
import secrets
import threading
import time

from agent import access, cancel
from context import current_user_id

_pending: dict[str, dict] = {}


def ask(chat_id, question: str, options: list[str], timeout: int = 120, details: list[str] | None = None) -> dict:
    from wa import get_client

    options = [str(o)[:40] for o in options][:6]
    token = secrets.token_hex(4)
    rec = {"event": threading.Event(), "answer": None, "options": options, "asker": current_user_id.get(), "question": question,
           "chat": str(chat_id)}
    _pending[token] = rec
    wa = get_client()
    q = f"❓ {question}"
    try:
        if len(options) <= 3:
            wa.send_buttons(chat_id, q, [(f"ask:{token}:{i}", o) for i, o in enumerate(options)])
        else:
            wa.send_list(chat_id, q, "Choose", [(f"ask:{token}:{i}", o, (details[i] if details and i < len(details) else "")) for i, o in enumerate(options)])
    except Exception as e:
        print(f"[ask] interactive message failed ({e!r}); falling back to text")
        wa.send_text(chat_id, q + "\n" + "\n".join(f"{i + 1}. {o}" for i, o in enumerate(options)) + "\n(reply with the option or its number)")
    flag, deadline = cancel.flag(chat_id), time.monotonic() + timeout
    while not rec["event"].wait(0.5):
        if flag.is_set() or time.monotonic() > deadline:
            break
    _pending.pop(token, None)
    if rec["answer"] is not None:
        return {"answer": rec["answer"]}
    return {"answer": None, "timed_out": not flag.is_set(), "note": "No answer. Do NOT proceed with the action; tell the user you are waiting."}


def pending_for(chat_id) -> dict | None:
    return next((r for r in list(_pending.values()) if r["chat"] == str(chat_id)), None)


def answer_text(chat_id, text: str) -> bool:
    """The person typed instead of tapping: accept an exact option (any case) or its number. True if it answered a question."""
    rec = pending_for(chat_id)
    if rec is None:
        return False
    t = (text or "").strip().lower().rstrip(".!")
    for i, o in enumerate(rec["options"]):
        if t == o.lower() or t == str(i + 1):
            rec["answer"] = o
            rec["event"].set()
            return True
    return False


def handle_reply(chat_id, user_id, button_id: str) -> str:
    """A button / list row was tapped. -> 'ok' | 'expired' | 'not_asker' | 'invalid'."""
    try:
        _, token, idx = button_id.split(":")
        rec = _pending.get(token)
        if rec is None or rec["chat"] != str(chat_id):
            return "expired"
        if rec["asker"] is not None and str(user_id) != str(rec["asker"]) and not access.is_owner(user_id):
            return "not_asker"
        rec["answer"] = rec["options"][int(idx)]
        rec["event"].set()
        return "ok"
    except (ValueError, IndexError):
        return "invalid"
