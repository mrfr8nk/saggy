"""SQLite store for everything Fundo remembers about students: profile, plan, usage, referrals, payments, library, gift codes.

Replaces the original MongoDB (one file, no external service, nothing to pay for or leak). One process owns the file; every
read-modify-write runs under one re-entrant lock.
"""
import json
import os
import re
import secrets
import sqlite3
import threading
import time

from settings import DATA_DIR

from . import mongo

DB = DATA_DIR / "fundo.db"
_lock = threading.RLock()
_ready = False
_first_init = False

USER_DEFAULTS = {
    "plan": "FREE", "credits": 0, "name": "", "email": "", "age": "", "school": "", "level_type": "", "level_label": "", "grade": "",
    "welcomed": 0, "referral_code": "", "referred_by": "", "referral_count": 0, "referred_users": "[]", "pending_referral": "",
    "extra_messages": 0, "extra_images": 0, "extra_projects": 0, "plan_activated_at": 0.0, "plan_expires_at": 0.0, "next_reset": 0.0,
    "last_active": 0.0, "last_reengage": 0.0, "blocked": 0, "uploads_approved": 0, "uploads_rewarded": 0, "joined_at": 0.0, "usage": "{}",
}
_JSON = {"referred_users", "usage"}


CDN_URL = os.getenv("CDN_URL", "https://mrfranko-cdn.hf.space").rstrip("/")
OLD_CDN_HOSTS = {h.strip().lower() for h in os.getenv("CDN_OLD_HOSTS", "media.mrfrankofc.gleeze.com").split(",") if h.strip()}


def fix_url(url: str) -> str:
    """Library links saved with a dead CDN domain (anything on *.gleeze.com or CDN_OLD_HOSTS) are pointed at the live CDN. Same path, new host."""
    from urllib.parse import urlsplit, urlunsplit
    if not url:
        return url
    u, new = urlsplit(url), urlsplit(CDN_URL)
    host = (u.hostname or "").lower()
    if host in OLD_CDN_HOSTS or host.endswith(".gleeze.com") or host == "gleeze.com":
        return urlunsplit((new.scheme, new.netloc, u.path, u.query, u.fragment))
    return url


def migrate_urls() -> int:
    """One-off repair of stored links (runs at startup and after every Mongo pull); changed rows are mirrored back to MongoDB."""
    with _lock, _db() as db:
        rows = db.execute("SELECT id, url FROM materials WHERE url<>''").fetchall()
        fixed = [(fix_url(r["url"]), r["id"]) for r in rows if fix_url(r["url"]) != r["url"]]
        for new, mid in fixed:
            db.execute("UPDATE materials SET url=? WHERE id=?", (new, mid))
    for _, mid in fixed:
        mongo.push("material", mid)
    return len(fixed)


def norm_level(x: str) -> str:
    """Any spelling ('O-Level', 'olevel', 'Form 3', 'Grade 5', 'A Level') -> primary | olevel | alevel | ''."""
    t = re.sub(r"[^a-z0-9]", "", str(x or "").lower())
    if not t:
        return ""
    if "prim" in t or t.startswith("grade"):
        return "primary"
    if "alevel" in t:
        return "alevel"
    if "olevel" in t:
        return "olevel"
    if t.startswith("a") and ("level" in t or "adv" in t) or t in ("form5", "form6", "lower6", "upper6"):
        return "alevel"
    if t.startswith("o") or "ordinary" in t or t.startswith("form") or "igcse" in t:
        return "olevel"
    return t if t in ("primary", "olevel", "alevel") else ""


def _db() -> sqlite3.Connection:
    global _ready, _first_init
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    if not _ready:
        with _lock:
            cols = ", ".join(f"{k} {'REAL' if isinstance(v, float) else 'INTEGER' if isinstance(v, int) else 'TEXT'} DEFAULT {json.dumps(v) if isinstance(v, str) else v}"
                             for k, v in USER_DEFAULTS.items())
            db.executescript(f"""
                CREATE TABLE IF NOT EXISTS users (phone TEXT PRIMARY KEY, {cols});
                CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, reference TEXT, plan TEXT, amount REAL,
                    method TEXT, poll_url TEXT, status TEXT DEFAULT 'pending', created REAL);
                CREATE TABLE IF NOT EXISTS materials (id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT, board TEXT, level TEXT, grade TEXT,
                    subject TEXT, year TEXT, paper TEXT, title TEXT, file TEXT, sha256 TEXT UNIQUE, uploader TEXT, status TEXT DEFAULT 'pending',
                    created REAL, downloads INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS gifts (code TEXT PRIMARY KEY, plan TEXT, max_uses INTEGER, used_by TEXT DEFAULT '[]', created REAL);
                CREATE TABLE IF NOT EXISTS flags (key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, text TEXT, ts REAL);
                CREATE INDEX IF NOT EXISTS idx_users_ref ON users(referral_code);
                CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, board TEXT, level TEXT, subject TEXT, year TEXT, paper TEXT,
                    qnum INTEGER DEFAULT 0, text TEXT, qtype TEXT DEFAULT 'structured', a TEXT DEFAULT '', b TEXT DEFAULT '', c TEXT DEFAULT '',
                    d TEXT DEFAULT '', answer TEXT DEFAULT '', explanation TEXT DEFAULT '', marks INTEGER DEFAULT 1, topic TEXT DEFAULT '',
                    source INTEGER DEFAULT 0, sig TEXT UNIQUE);
                CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, text TEXT, status TEXT DEFAULT 'open', ts REAL);
            """)
            for table, col in (("materials", "url TEXT DEFAULT ''"), ("materials", "ref TEXT DEFAULT ''"), ("payments", "proof_file TEXT DEFAULT ''"),
                               ("payments", "note TEXT DEFAULT ''")):
                try:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {col}")
                except sqlite3.OperationalError:
                    pass
            try:
                DB.chmod(0o600)
            except OSError:
                pass
            _ready = True
            _first_init = True
    if _first_init:
        _first_init = False
        mongo.restore_if_empty()          # fresh server / wiped disk: pull everything back from MongoDB once
        migrate_urls()                    # old dead-domain links -> live CDN
    return db


def _row(r) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in _JSON:
        if k in d:
            try:
                d[k] = json.loads(d[k] or ("[]" if k == "referred_users" else "{}"))
            except ValueError:
                d[k] = [] if k == "referred_users" else {}
    return d


# ---- users ---------------------------------------------------------------------------------------------------------
def user(phone: str) -> dict:
    """The student's row (created on first sight)."""
    phone = str(phone)
    with _lock, _db() as db:
        db.execute("INSERT OR IGNORE INTO users (phone, joined_at) VALUES (?, ?)", (phone, time.time()))
        return _row(db.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone())


def find(phone: str) -> dict | None:
    with _lock, _db() as db:
        return _row(db.execute("SELECT * FROM users WHERE phone=?", (str(phone),)).fetchone())


def update(phone: str, **fields) -> None:
    if not fields:
        return
    bad = set(fields) - set(USER_DEFAULTS)
    if bad:
        raise KeyError(f"unknown user fields: {bad}")
    vals = [json.dumps(v) if k in _JSON else v for k, v in fields.items()]
    with _lock, _db() as db:
        db.execute("INSERT OR IGNORE INTO users (phone, joined_at) VALUES (?, ?)", (str(phone), time.time()))
        db.execute(f"UPDATE users SET {', '.join(f'{k}=?' for k in fields)} WHERE phone=?", (*vals, str(phone)))
    mongo.push("user", str(phone))


def add(phone: str, **deltas) -> None:
    """Atomic numeric increments, e.g. add(p, extra_messages=5, referral_count=1)."""
    with _lock, _db() as db:
        db.execute("INSERT OR IGNORE INTO users (phone, joined_at) VALUES (?, ?)", (str(phone), time.time()))
        db.execute(f"UPDATE users SET {', '.join(f'{k}={k}+?' for k in deltas)} WHERE phone=?", (*deltas.values(), str(phone)))
    mongo.push("user", str(phone))


def users(limit: int = 0) -> list[dict]:
    with _lock, _db() as db:
        rows = db.execute("SELECT * FROM users ORDER BY joined_at DESC" + (f" LIMIT {int(limit)}" if limit else "")).fetchall()
    return [_row(r) for r in rows]


def by_referral_code(code: str) -> dict | None:
    with _lock, _db() as db:
        return _row(db.execute("SELECT * FROM users WHERE referral_code=?", (code.upper(),)).fetchone())


def new_referral_code(phone: str) -> str:
    u = user(phone)
    if u["referral_code"]:
        return u["referral_code"]
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        code = "FUN" + "".join(secrets.choice(alphabet) for _ in range(5))
        if not by_referral_code(code):
            update(phone, referral_code=code)
            return code


# ---- payments ------------------------------------------------------------------------------------------------------
def add_payment(phone, reference, plan, amount, method, poll_url, status: str = "pending", proof_file: str = "", note: str = "") -> int:
    with _lock, _db() as db:
        pid = db.execute("INSERT INTO payments (phone, reference, plan, amount, method, poll_url, status, proof_file, note, created) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (phone, reference, plan, amount, method, poll_url, status, proof_file, note, time.time())).lastrowid
    mongo.push("payment", pid)
    return pid


def payment(pid: int) -> dict | None:
    with _lock, _db() as db:
        r = db.execute("SELECT * FROM payments WHERE id=?", (int(pid),)).fetchone()
    return dict(r) if r else None


def set_payment(pid: int, status: str) -> None:
    with _lock, _db() as db:
        db.execute("UPDATE payments SET status=? WHERE id=?", (status, pid))
    mongo.push("payment", pid)


def payments(status: str | None = None) -> list[dict]:
    with _lock, _db() as db:
        q, a = ("SELECT * FROM payments WHERE status=? ORDER BY id", (status,)) if status else ("SELECT * FROM payments ORDER BY id", ())
        return [dict(r) for r in db.execute(q, a).fetchall()]


# ---- gift codes ----------------------------------------------------------------------------------------------------
def make_gift(plan: str, max_uses: int = 1, code: str | None = None) -> str:
    code = (code or "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))).upper()
    with _lock, _db() as db:
        db.execute("INSERT OR REPLACE INTO gifts (code, plan, max_uses, used_by, created) VALUES (?,?,?,?,?)", (code, plan, max(1, max_uses), "[]", time.time()))
    mongo.push("gift", code)
    return code


def redeem_gift(code: str, phone: str) -> tuple[str | None, str]:
    """-> (plan or None, message)"""
    with _lock, _db() as db:
        r = db.execute("SELECT * FROM gifts WHERE code=?", (code.strip().upper(),)).fetchone()
        if not r:
            return None, "That gift code isn't valid. Check it and try again."
        used = json.loads(r["used_by"])
        if phone in used:
            return None, "You have already redeemed this gift code."
        if len(used) >= r["max_uses"]:
            return None, "This gift code has already been fully redeemed."
        db.execute("UPDATE gifts SET used_by=? WHERE code=?", (json.dumps(used + [phone]), r["code"]))
    mongo.push("gift", r["code"])
    return r["plan"], "ok"


# ---- flags / reports -----------------------------------------------------------------------------------------------
def flag(key: str, default=None):
    with _lock, _db() as db:
        r = db.execute("SELECT value FROM flags WHERE key=?", (key,)).fetchone()
    return json.loads(r["value"]) if r else default


def set_flag(key: str, value) -> None:
    with _lock, _db() as db:
        db.execute("INSERT OR REPLACE INTO flags (key, value) VALUES (?,?)", (key, json.dumps(value)))
    mongo.push("flag", key)


def add_report(phone: str, text: str) -> int:
    with _lock, _db() as db:
        return db.execute("INSERT INTO reports (phone, text, ts) VALUES (?,?,?)", (phone, text[:2000], time.time())).lastrowid


# ---- materials library ---------------------------------------------------------------------------------------------
def add_material(**f) -> int | None:
    """None if a file with the same hash is already in the library."""
    f = {**f, "level": norm_level(f.get("level", "")) or str(f.get("level", "")), "url": fix_url(f.get("url", ""))}
    cols = ("category", "board", "level", "grade", "subject", "year", "paper", "title", "file", "sha256", "uploader", "status", "url", "ref")
    with _lock, _db() as db:
        try:
            mid = db.execute(f"INSERT INTO materials ({', '.join(cols)}, created) VALUES ({', '.join('?' * len(cols))}, ?)",
                             (*[f.get(c, "") or (None if c == "sha256" else "") for c in cols], time.time())).lastrowid
        except sqlite3.IntegrityError:
            return None
    mongo.push("material", mid)
    if str(f.get("status", "")) == "approved":
        _announce(mid)
    return mid


def _announce(mid: int) -> None:
    try:
        from fundo import library
        library.announce_new(mid)
    except Exception as e:  # noqa: BLE001
        print(f"[notify] {type(e).__name__}: {str(e)[:100]}")


def material(mid: int) -> dict | None:
    with _lock, _db() as db:
        r = db.execute("SELECT * FROM materials WHERE id=?", (int(mid),)).fetchone()
    return dict(r) if r else None


def materials(status: str = "approved", category: str | None = None, board: str | None = None, level: str | None = None,
              subject: str | None = None, year: str | None = None, q: str | None = None, limit: int = 50, offset: int = 0,
              grade: str | None = None) -> list[dict]:
    where, args = ["status=?"], [status]
    if grade:
        where.append("(LOWER(grade)=LOWER(?) OR grade='')")      # grade-less files (A Level, whole-level books) always match
        args.append(grade)
    for col, val in (("category", category), ("board", board), ("level", level), ("year", year)):
        if val:
            where.append(f"LOWER({col})=LOWER(?)")
            args.append(val)
    if subject:
        where.append("LOWER(subject) LIKE ?")
        args.append(f"%{subject.lower()}%")
    if q:
        for word in q.lower().split()[:5]:
            where.append("(LOWER(title) LIKE ? OR LOWER(subject) LIKE ?)")
            args += [f"%{word}%", f"%{word}%"]
    with _lock, _db() as db:
        rows = db.execute(f"SELECT * FROM materials WHERE {' AND '.join(where)} ORDER BY year DESC, id DESC LIMIT ? OFFSET ?", (*args, limit, offset)).fetchall()
    return [dict(r) for r in rows]


def set_material_status(mid: int, status: str) -> None:
    with _lock, _db() as db:
        db.execute("UPDATE materials SET status=? WHERE id=?", (status, int(mid)))
    mongo.push("material", int(mid))
    if status == "approved":
        _announce(int(mid))


def bump_download(mid: int) -> None:
    with _lock, _db() as db:
        db.execute("UPDATE materials SET downloads=downloads+1 WHERE id=?", (int(mid),))


def count_materials() -> dict:
    with _lock, _db() as db:
        return {r["status"]: r["n"] for r in db.execute("SELECT status, COUNT(*) n FROM materials GROUP BY status")}


# ---- question bank ---------------------------------------------------------------------------------------------------
def add_question(**q) -> int | None:
    import hashlib
    sig = hashlib.sha1((f"{q.get('subject','')}|{q.get('year','')}|{q.get('paper','')}|{q.get('qnum',0)}|" + (q.get('text') or '')[:200]).lower().encode()).hexdigest()
    cols = ("board", "level", "subject", "year", "paper", "qnum", "text", "qtype", "a", "b", "c", "d", "answer", "explanation", "marks", "topic", "source")
    with _lock, _db() as db:
        try:
            qid = db.execute(f"INSERT INTO questions ({', '.join(cols)}, sig) VALUES ({', '.join('?' * len(cols))}, ?)",
                             (*[q.get(c, 0 if c in ("qnum", "marks", "source") else "") for c in cols], sig)).lastrowid
        except sqlite3.IntegrityError:
            return None
    mongo.push("question", qid)
    return qid


def questions(subject: str | None = None, level: str | None = None, board: str | None = None, topic: str | None = None,
              qtype: str | None = None, year: str | None = None, limit: int = 200) -> list[dict]:
    where, args = ["1=1"], []
    if subject:
        where.append("LOWER(subject) LIKE ?")
        args.append(f"%{subject.lower()}%")
    for col, val in (("level", level), ("board", board), ("qtype", qtype), ("year", year)):
        if val:
            where.append(f"LOWER({col})=LOWER(?)")
            args.append(val)
    if topic:
        where.append("(LOWER(topic) LIKE ? OR LOWER(text) LIKE ?)")
        args += [f"%{topic.lower()}%"] * 2
    with _lock, _db() as db:
        rows = db.execute(f"SELECT * FROM questions WHERE {' AND '.join(where)} ORDER BY RANDOM() LIMIT ?", (*args, limit)).fetchall()
    return [dict(r) for r in rows]


def count_questions(subject: str | None = None) -> int:
    with _lock, _db() as db:
        if subject:
            return db.execute("SELECT COUNT(*) FROM questions WHERE LOWER(subject) LIKE ?", (f"%{subject.lower()}%",)).fetchone()[0]
        return db.execute("SELECT COUNT(*) FROM questions").fetchone()[0]


def question(qid: int) -> dict | None:
    with _lock, _db() as db:
        r = db.execute("SELECT * FROM questions WHERE id=?", (int(qid),)).fetchone()
    return dict(r) if r else None


# ---- requests ("I want this book") ------------------------------------------------------------------------------------
def add_request(phone: str, text: str) -> int:
    with _lock, _db() as db:
        return db.execute("INSERT INTO requests (phone, text, ts) VALUES (?,?,?)", (phone, text[:300], time.time())).lastrowid


def requests(status: str = "open", limit: int = 30) -> list[dict]:
    with _lock, _db() as db:
        return [dict(r) for r in db.execute("SELECT * FROM requests WHERE status=? ORDER BY id DESC LIMIT ?", (status, limit)).fetchall()]


def close_request(rid: int) -> dict | None:
    with _lock, _db() as db:
        r = db.execute("SELECT * FROM requests WHERE id=?", (int(rid),)).fetchone()
        db.execute("UPDATE requests SET status='done' WHERE id=?", (int(rid),))
    return dict(r) if r else None


# ---- raw access for the Mongo mirror ---------------------------------------------------------------------------------
def raw(table: str, key_col: str, key) -> dict | None:
    with _lock, _db() as db:
        r = db.execute(f"SELECT * FROM {table} WHERE {key_col}=?", (key,)).fetchone()
    return _row(r) if table == "users" else (dict(r) if r else None)


def count(table: str) -> int:
    with _lock, _db() as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def put_raw(table: str, row: dict) -> None:
    """Insert/replace a whole row (restore from Mongo). Unknown keys are ignored."""
    with _lock, _db() as db:
        cols = [r[1] for r in db.execute(f"PRAGMA table_info({table})")]
        row = {k: (json.dumps(v) if k in _JSON and not isinstance(v, str) else v) for k, v in row.items() if k in cols}
        db.execute(f"INSERT OR REPLACE INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))


def materials_all() -> list[dict]:
    with _lock, _db() as db:
        return [dict(r) for r in db.execute("SELECT * FROM materials").fetchall()]


def material_subjects(category: str | None, level: str | None, grade: str | None = None) -> list[str]:
    """Distinct subjects that have approved files for this category/level/grade (the library browser's subject list)."""
    where, args = ["status='approved'", "subject<>''"], []
    if category:
        where.append("category=?")
        args.append(category)
    if level:
        where.append("level=?")
        args.append(level)
    if grade:
        where.append("(LOWER(grade)=LOWER(?) OR grade='')")
        args.append(grade)
    with _lock, _db() as db:
        rows = db.execute(f"SELECT DISTINCT subject FROM materials WHERE {' AND '.join(where)} ORDER BY subject", args).fetchall()
    seen, out = set(), []
    for r in rows:                                   # collapse "Physics" / "Physics (ZIMSEC)" duplicates by first word set
        k = re.sub(r"\s*\(.*?\)", "", r[0]).strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(re.sub(r"\s*\(.*?\)", "", r[0]).strip())
    return out


def set_material_url(mid: int, url: str) -> None:
    with _lock, _db() as db:
        db.execute("UPDATE materials SET url=? WHERE id=?", (url, int(mid)))
    mongo.push("material", int(mid))
