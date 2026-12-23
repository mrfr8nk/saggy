"""Reminders and scheduled agent tasks, persisted in SQLite and polled by one background thread."""
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from settings import AGENT_DB, MAX_SCHEDULES_PER_CHAT, TIMEZONE, private

_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_DUR = re.compile(r"(?:in\s+|every\s+)?(\d+(?:\.\d+)?)\s*(s|sec|secs|seconds?|m|min|mins|minutes?|h|hr|hrs|hours?|d|days?)", re.I)
_started = False


def _db():
    db = sqlite3.connect(AGENT_DB, timeout=10)
    private(AGENT_DB)
    db.execute("""CREATE TABLE IF NOT EXISTS schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT NOT NULL, due REAL NOT NULL, text TEXT NOT NULL,
        mode TEXT NOT NULL, every REAL, created REAL NOT NULL)""")
    return db


def parse_duration(s: str) -> float | None:
    m = _DUR.fullmatch((s or "").strip())
    return float(m.group(1)) * _UNITS[m.group(2)[0].lower()] if m else None


def parse_when(s: str) -> float:
    """'in 10m', '2h', or an absolute 'YYYY-MM-DD HH:MM' (in TIMEZONE) -> epoch seconds."""
    d = parse_duration(s)
    if d is not None:
        return time.time() + d
    try:
        dt = datetime.fromisoformat((s or "").strip())
    except ValueError:
        raise ValueError("Time not understood. Use 'in 10m', 'in 2h', or 'YYYY-MM-DD HH:MM'.")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(TIMEZONE))
    return dt.timestamp()


def add(chat_id, when: str, text: str, mode: str = "remind", every: str | None = None) -> dict:
    due = parse_when(when)
    if due < time.time() - 5:
        raise ValueError("That time is in the past.")
    rep = parse_duration(every) if every else None
    if every and (rep is None or rep < (300 if mode == "task" else 60)):
        raise ValueError("`every` must be like '1h' (min 1m for reminders, 5m for tasks).")
    with _db() as db:
        n = db.execute("SELECT COUNT(*) FROM schedules WHERE chat_id=?", (str(chat_id),)).fetchone()[0]
        if n >= MAX_SCHEDULES_PER_CHAT:
            raise ValueError(f"Limit of {MAX_SCHEDULES_PER_CHAT} scheduled items reached; cancel some first.")
        cur = db.execute("INSERT INTO schedules (chat_id,due,text,mode,every,created) VALUES (?,?,?,?,?,?)",
                         (str(chat_id), due, text[:1500], mode, rep, time.time()))
    return {"id": cur.lastrowid, "when": fmt(due), "mode": mode, "every_s": rep}


def fmt(ts: float) -> str:
    return datetime.fromtimestamp(ts, ZoneInfo(TIMEZONE)).strftime("%Y-%m-%d %H:%M")


def listing(chat_id) -> list[dict]:
    with _db() as db:
        rows = db.execute("SELECT id,due,text,mode,every FROM schedules WHERE chat_id=? ORDER BY due", (str(chat_id),)).fetchall()
    return [{"id": r[0], "when": fmt(r[1]), "mode": r[3], "text": r[2][:100], "every_s": r[4]} for r in rows]


def cancel(chat_id, sid: int) -> bool:
    with _db() as db:
        return db.execute("DELETE FROM schedules WHERE id=? AND chat_id=?", (sid, str(chat_id))).rowcount > 0


def due_now(now: float | None = None) -> list[tuple]:
    """Claim and return due rows [(id, chat_id, text, mode)]; recurring ones are moved forward, one-offs deleted."""
    now = now or time.time()
    out = []
    with _db() as db:
        for sid, chat, due, text, mode, every in db.execute("SELECT id,chat_id,due,text,mode,every FROM schedules WHERE due<=?", (now,)).fetchall():
            out.append((sid, chat, text, mode))
            if every:
                nxt = due + every * (int((now - due) // every) + 1)
                db.execute("UPDATE schedules SET due=? WHERE id=?", (nxt, sid))
            else:
                db.execute("DELETE FROM schedules WHERE id=?", (sid,))
    return out


def start(send, run_task):
    """send(chat_id, text) delivers a message; run_task(chat_id, text) runs the agent and returns its reply."""
    global _started
    if _started:
        return
    _started = True

    def work(chat, text, mode):
        try:
            send(chat, f"⏰ {text}" if mode == "remind" else f"⏰ Scheduled task: {text}")
            if mode == "task":
                send(chat, run_task(chat, text))
        except Exception as e:
            print(f"[scheduler] job failed: {e!r}")

    def loop():
        while True:
            time.sleep(5)
            try:
                for _sid, chat, text, mode in due_now():
                    threading.Thread(target=work, args=(chat, text, mode), daemon=True).start()
            except Exception as e:
                print(f"[scheduler] poll error: {e!r}")

    threading.Thread(target=loop, daemon=True).start()
