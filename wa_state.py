"""Small SQLite store for what WhatsApp makes us track ourselves (DATA_DIR/whatsapp.db):

- seen:    webhook message ids already handled (Meta retries deliveries, so every message must be de-duplicated)
- chats:   when each person last wrote to us -> is the 24 h free-form window still open?
- media:   incoming media by message id, so "replying to a photo" can pull that photo back in (Meta keeps media ~30 days)
- outbox:  messages (reminders, scheduled-task results) that could not be sent because the window was closed; sent on next contact
- aliases: BSUID -> phone number, so a person who sometimes arrives without a phone number keeps one memory and workspace
"""
import json
import sqlite3
import threading
import time

from settings import DATA_DIR

DB = DATA_DIR / "whatsapp.db"
WINDOW_SECONDS = 24 * 3600 - 300        # 5 min safety margin
_lock = threading.RLock()   # re-entrant: _db() takes it again on first use
_ready = False


def _db() -> sqlite3.Connection:
    global _ready
    db = sqlite3.connect(DB, timeout=10)
    if not _ready:
        with _lock:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY, ts REAL);
                CREATE TABLE IF NOT EXISTS chats (chat_id TEXT PRIMARY KEY, last_in REAL, name TEXT);
                CREATE TABLE IF NOT EXISTS media (msg_id TEXT PRIMARY KEY, chat_id TEXT, data TEXT, ts REAL);
                CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT, text TEXT, ts REAL);
                CREATE TABLE IF NOT EXISTS aliases (alt TEXT PRIMARY KEY, canonical TEXT);
            """)
            try:
                DB.chmod(0o600)
            except OSError:
                pass
            _ready = True
    return db


def first_seen(msg_id: str) -> bool:
    """True the first time a message id is seen, False for a retry/duplicate."""
    with _lock, _db() as db:
        return db.execute("INSERT OR IGNORE INTO seen (id, ts) VALUES (?, ?)", (msg_id, time.time())).rowcount == 1


def touch(chat_id: str, name: str | None = None) -> None:
    """The person just wrote: the 24 h window is (re)opened."""
    with _lock, _db() as db:
        db.execute("INSERT INTO chats (chat_id, last_in, name) VALUES (?,?,?) ON CONFLICT(chat_id) DO UPDATE SET last_in=excluded.last_in, "
                   "name=COALESCE(excluded.name, chats.name)", (str(chat_id), time.time(), name))


def window_open(chat_id: str) -> bool:
    with _lock, _db() as db:
        row = db.execute("SELECT last_in FROM chats WHERE chat_id=?", (str(chat_id),)).fetchone()
    return bool(row and time.time() - row[0] < WINDOW_SECONDS)


def save_media(msg_id: str, chat_id: str, media: dict) -> None:
    with _lock, _db() as db:
        db.execute("INSERT OR REPLACE INTO media (msg_id, chat_id, data, ts) VALUES (?,?,?,?)", (msg_id, str(chat_id), json.dumps(media), time.time()))


def get_media(msg_id: str, chat_id: str) -> dict | None:
    with _lock, _db() as db:
        row = db.execute("SELECT data FROM media WHERE msg_id=? AND chat_id=?", (msg_id, str(chat_id))).fetchone()
    return json.loads(row[0]) if row else None


def queue(chat_id: str, text: str) -> int:
    """Hold a message until the person writes again. Returns how many messages are now waiting for them."""
    with _lock, _db() as db:
        db.execute("INSERT INTO outbox (chat_id, text, ts) VALUES (?,?,?)", (str(chat_id), text, time.time()))
        return db.execute("SELECT COUNT(*) FROM outbox WHERE chat_id=?", (str(chat_id),)).fetchone()[0]


def drain(chat_id: str) -> list[str]:
    with _lock, _db() as db:
        rows = db.execute("SELECT id, text FROM outbox WHERE chat_id=? ORDER BY id", (str(chat_id),)).fetchall()
        db.execute("DELETE FROM outbox WHERE chat_id=?", (str(chat_id),))
    return [t for _, t in rows]


def set_alias(alt: str, canonical: str) -> None:
    with _lock, _db() as db:
        db.execute("INSERT OR REPLACE INTO aliases (alt, canonical) VALUES (?,?)", (alt, canonical))


def resolve(alt: str) -> str:
    with _lock, _db() as db:
        row = db.execute("SELECT canonical FROM aliases WHERE alt=?", (alt,)).fetchone()
    return row[0] if row else alt


def purge() -> None:
    now = time.time()
    with _lock, _db() as db:
        db.execute("DELETE FROM seen WHERE ts < ?", (now - 7 * 86400,))
        db.execute("DELETE FROM media WHERE ts < ?", (now - 29 * 86400,))
        db.execute("DELETE FROM outbox WHERE ts < ?", (now - 30 * 86400,))
