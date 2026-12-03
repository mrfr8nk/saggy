"""Per-chat cancel flags so /stop can interrupt a running turn (and the shell command inside it)."""
import threading

_flags: dict[str, threading.Event] = {}
_lock = threading.Lock()


def flag(chat_id) -> threading.Event:
    with _lock:
        return _flags.setdefault(str(chat_id), threading.Event())


def request(chat_id) -> None:
    flag(chat_id).set()


def clear(chat_id) -> None:
    flag(chat_id).clear()


def is_set(chat_id) -> bool:
    return flag(chat_id).is_set()
