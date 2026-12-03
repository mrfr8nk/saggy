"""Single shared TeleBot instance (so tools never need to import bot.py)."""
import threading

import telebot

from context import current_thread_id
from settings import env

_bot = None
_lock = threading.Lock()


def get_bot() -> telebot.TeleBot:
    global _bot
    with _lock:
        if _bot is None:
            # num_threads > 2 so a long agent run doesn't block every other chat
            _bot = telebot.TeleBot(env("TELEGRAM_TOKEN", required=True), num_threads=8)
        return _bot


def thread_kwargs() -> dict:
    """Extra send_* arguments so answers land in the forum topic the user wrote in."""
    t = current_thread_id.get()
    return {"message_thread_id": t} if t else {}
