"""ask_user: the agent asks a question with tap-able buttons and waits for the answer (confirmations, choices).

In groups only the person who started the turn (or an owner) can answer, so a bystander can't approve an action.
"""
import secrets
import threading
import time

from agent import access, cancel
from context import current_chat_id, current_user_id

_pending: dict[str, dict] = {}


def ask(chat_id, question: str, options: list[str], timeout: int = 120) -> dict:
    from telebot import types

    from tg import get_bot, thread_kwargs

    options = [str(o)[:40] for o in options][:6]
    token = secrets.token_hex(4)
    rec = {"event": threading.Event(), "answer": None, "options": options, "asker": current_user_id.get(), "question": question}
    _pending[token] = rec
    kb = types.InlineKeyboardMarkup()
    kb.row(*[types.InlineKeyboardButton(o, callback_data=f"ask:{token}:{i}") for i, o in enumerate(options)])
    bot = get_bot()
    msg = bot.send_message(chat_id, f"❓ {question}", reply_markup=kb, **thread_kwargs())
    flag, deadline = cancel.flag(chat_id), time.monotonic() + timeout
    while not rec["event"].wait(0.5):
        if flag.is_set() or time.monotonic() > deadline:
            break
    _pending.pop(token, None)
    answered = rec["answer"] is not None
    try:
        bot.edit_message_text(f"❓ {question}\n→ {rec['answer'] if answered else '(no answer)'}", chat_id, msg.message_id)
    except Exception:
        pass
    if answered:
        return {"answer": rec["answer"]}
    return {"answer": None, "timed_out": not flag.is_set(), "note": "No answer. Do NOT proceed with the action; tell the user you are waiting."}


def handle_callback(bot, call) -> None:
    try:
        _, token, idx = call.data.split(":")
        rec = _pending.get(token)
        if rec is None:
            return bot.answer_callback_query(call.id, "This question has expired.")
        uid = call.from_user.id
        if rec["asker"] is not None and uid != rec["asker"] and not access.is_owner(uid):
            return bot.answer_callback_query(call.id, "Only the person who asked me can answer this.", show_alert=True)
        rec["answer"] = rec["options"][int(idx)]
        rec["event"].set()
        bot.answer_callback_query(call.id, "Got it")
    except Exception as e:
        print(f"[ask] callback error: {e!r}")
