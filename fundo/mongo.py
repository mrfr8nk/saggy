"""Optional MongoDB persistence (set MONGODB_URI, or MONGO_URI as in the old Fundo bot).

SQLite stays the working store (fast, no network on the hot path). Every change is queued and mirrored to MongoDB in the background
(coalesced, so a burst of updates to one student is one write). On a fresh server with an empty SQLite file, everything is restored
from MongoDB at startup, so Render/Railway disks can be wiped without losing students, plans, payments or the library.

Collections are the ORIGINAL Fundo ones where they exist, with the original field names, so the old data and any portal that reads it keep working:
  users (profiles, plans, referrals)   materials (library; `url` = CDN link)   examquestions (question bank)
New ones are prefixed fundo_: payments, gifts, flags.   Without pymongo or a URI everything here is a silent no-op.
"""
import os
import queue
import threading
import time
from datetime import datetime, timezone

URI = os.getenv("MONGODB_URI") or os.getenv("MONGO_URI") or ""
_client = None
_q: "queue.Queue[tuple[str, object]]" = queue.Queue()
_worker = None
_pending: dict = {}
_lock = threading.Lock()
LEVELS_OUT = {"primary": "primary", "olevel": "olevel", "o-level": "olevel", "alevel": "alevel", "a-level": "alevel"}
CAT_OUT = {"marking": "marking_scheme", "notes": "textbook"}
CAT_IN = {"marking_scheme": "marking"}


def enabled() -> bool:
    return bool(URI)


def _db():
    """The Mongo database, or None when not configured/unreachable. Replaced by a fake in tests."""
    global _client
    if not URI:
        return None
    if _client is None:
        try:
            import pymongo
            _client = pymongo.MongoClient(URI, serverSelectionTimeoutMS=8000)
        except Exception as e:  # noqa: BLE001
            print(f"[mongo] disabled: {type(e).__name__}: {str(e)[:100]}")
            return None
    try:
        return _client.get_default_database(default=os.getenv("MONGODB_DB", "fundo"))
    except Exception:  # noqa: BLE001
        return _client[os.getenv("MONGODB_DB", "fundo")]


def _ms(ts):
    return int(ts * 1000) if ts else 0


def _date(ts):
    return datetime.fromtimestamp(ts, timezone.utc) if ts else None


def _ts(v):
    if isinstance(v, datetime):
        return v.replace(tzinfo=v.tzinfo or timezone.utc).timestamp()
    return float(v or 0)


# ---- converters: SQLite row <-> Mongo document -------------------------------------------------------------------------
def user_to_doc(u: dict) -> dict:
    usage = u.get("usage") or {}
    d, m = usage.get("d", {}), usage.get("m", {})
    return {"phone": u["phone"], "plan": u["plan"], "credits": u["credits"], "extraProjects": u["extra_projects"], "extraMessages": u["extra_messages"],
            "extraImages": u["extra_images"], "name": u["name"], "email": u["email"], "age": u["age"], "school": u["school"], "levelType": u["level_type"],
            "levelLabel": u["level_label"], "grade": u["grade"], "welcomed": bool(u["welcomed"]), "referralCode": u["referral_code"], "referredBy": u["referred_by"],
            "referralCount": u["referral_count"], "referredUsers": u["referred_users"], "pendingReferral": u["pending_referral"],
            "planActivatedAt": _date(u["plan_activated_at"]), "planExpiresAt": _date(u["plan_expires_at"]), "nextMonthResetAt": _ms(u["next_reset"]),
            "lastActiveAt": _ms(u["last_active"]), "lastReengageAt": _ms(u["last_reengage"]), "uploadCount": u["uploads_approved"],
            "usage": {"chatToday": d.get("chat", 0), "chatMonth": m.get("chat", 0), "imagesToday": d.get("image", 0), "imagesMonth": m.get("image", 0),
                      "pdfToday": d.get("pdf", 0), "pdfMonth": m.get("pdf", 0), "voiceToday": d.get("voice", 0), "mockMonth": m.get("mock", 0),
                      "lastDayReset": usage.get("date", "")},
            "fx": {"usage": usage, "blocked": bool(u["blocked"]), "uploadsRewarded": u["uploads_rewarded"], "joinedAt": u["joined_at"]}}


def doc_to_user(doc: dict) -> dict:
    fx = doc.get("fx") or {}
    old = doc.get("usage") or {}
    usage = fx.get("usage") or {"date": old.get("lastDayReset", ""), "d": {"chat": old.get("chatToday", 0), "image": old.get("imagesToday", 0), "pdf": old.get("pdfToday", 0),
                                                                          "voice": old.get("voiceToday", 0)},
                                "m": {"chat": old.get("chatMonth", 0), "image": old.get("imagesMonth", 0), "pdf": old.get("pdfMonth", 0), "mock": old.get("mockMonth", 0)}}
    return {"phone": str(doc["phone"]), "plan": doc.get("plan", "FREE"), "credits": doc.get("credits", 0), "extra_projects": doc.get("extraProjects", 0),
            "extra_messages": doc.get("extraMessages", 0), "extra_images": doc.get("extraImages", 0), "name": doc.get("name", ""), "email": doc.get("email", ""),
            "age": doc.get("age", ""), "school": doc.get("school", ""), "level_type": doc.get("levelType", ""), "level_label": doc.get("levelLabel", ""),
            "grade": doc.get("grade", ""), "welcomed": int(bool(doc.get("welcomed"))), "referral_code": doc.get("referralCode", ""), "referred_by": doc.get("referredBy", ""),
            "referral_count": doc.get("referralCount", 0), "referred_users": doc.get("referredUsers", []), "pending_referral": doc.get("pendingReferral", ""),
            "plan_activated_at": _ts(doc.get("planActivatedAt")), "plan_expires_at": _ts(doc.get("planExpiresAt")), "next_reset": _ts(doc.get("nextMonthResetAt")) / 1000,
            "last_active": _ts(doc.get("lastActiveAt")) / 1000, "last_reengage": _ts(doc.get("lastReengageAt")) / 1000, "uploads_approved": doc.get("uploadCount", 0),
            "uploads_rewarded": fx.get("uploadsRewarded", 0), "blocked": int(bool(fx.get("blocked"))), "joined_at": fx.get("joinedAt") or time.time(), "usage": usage}


def material_to_doc(m: dict) -> dict:
    lvl = (m.get("level") or "").lower()
    return {"_fxid": m["id"], "category": CAT_OUT.get(m["category"], m["category"]), "level": LEVELS_OUT.get(lvl, lvl or "olevel"), "grade": m.get("grade", ""),
            "subject": m.get("subject", ""), "title": m.get("title", ""), "url": m.get("url", ""), "mimeType": "application/pdf", "uploadedBy": m.get("uploader", ""),
            "approved": m.get("status") == "approved", "approvedBy": "", "board": m.get("board", ""), "year": m.get("year", ""), "paper": m.get("paper", ""),
            "fx": {"file": m.get("file", ""), "sha256": m.get("sha256"), "status": m.get("status"), "downloads": m.get("downloads", 0)}}


def doc_to_material(d: dict) -> dict:
    fx = d.get("fx") or {}
    cat = CAT_IN.get(d.get("category", ""), d.get("category", "notes"))
    status = fx.get("status") or ("approved" if d.get("approved") else "pending")
    return {"category": cat, "board": d.get("board") or "ZIMSEC", "level": d.get("level", ""), "grade": d.get("grade", ""), "subject": d.get("subject", ""),
            "year": str(d.get("year", "")), "paper": d.get("paper", ""), "title": d.get("title", ""), "file": fx.get("file", ""), "sha256": fx.get("sha256"),
            "uploader": d.get("uploadedBy", ""), "status": status, "url": d.get("url", ""), "ref": str(d["_id"]), "created": _ts(d.get("createdAt")) or time.time(),
            "downloads": fx.get("downloads", 0)}


def question_to_doc(q: dict) -> dict:
    return {"_fxid": q["id"], "subject": q["subject"], "level": q["level"], "board": q["board"], "year": q["year"], "paperNum": q["paper"], "questionNum": q["qnum"],
            "questionText": q["text"], "questionType": q["qtype"], "optA": q["a"], "optB": q["b"], "optC": q["c"], "optD": q["d"], "answer": q["answer"],
            "explanation": q["explanation"], "marks": q["marks"], "topic": q["topic"], "fx": {"sig": q.get("sig"), "source": q.get("source", 0)}}


def doc_to_question(d: dict) -> dict:
    return {"board": d.get("board") or "ZIMSEC", "level": d.get("level", ""), "subject": d.get("subject", ""), "year": str(d.get("year", "")), "paper": str(d.get("paperNum", "")),
            "qnum": int(d.get("questionNum") or 0), "text": d.get("questionText", ""), "qtype": d.get("questionType", "structured"), "a": d.get("optA", ""), "b": d.get("optB", ""),
            "c": d.get("optC", ""), "d": d.get("optD", ""), "answer": d.get("answer", ""), "explanation": d.get("explanation", ""), "marks": int(d.get("marks") or 1),
            "topic": d.get("topic", ""), "source": 0, "sig": (d.get("fx") or {}).get("sig")}


# ---- mirror ------------------------------------------------------------------------------------------------------------
def _flush_one(kind: str, key) -> None:
    from . import store
    db = _db()
    if db is None:
        return
    if kind == "user":
        u = store.raw("users", "phone", key)
        if u:
            db["users"].replace_one({"phone": key}, user_to_doc(u), upsert=True)
    elif kind == "material":
        m = store.raw("materials", "id", key)
        if m:
            doc = material_to_doc(m)
            filt = {"_id": _oid(m["ref"])} if m.get("ref") else {"_fxid": m["id"]}
            db["materials"].replace_one(filt, doc, upsert=True)
    elif kind == "question":
        q = store.raw("questions", "id", key)
        if q:
            db["examquestions"].replace_one({"_fxid": q["id"]}, question_to_doc(q), upsert=True)
    elif kind == "payment":
        p = store.raw("payments", "id", key)
        if p:
            db["fundo_payments"].replace_one({"_id": p["id"]}, {"_id": p["id"], **p}, upsert=True)
    elif kind == "gift":
        g = store.raw("gifts", "code", key)
        if g:
            db["fundo_gifts"].replace_one({"_id": key}, {"_id": key, **g}, upsert=True)
    elif kind == "flag":
        db["fundo_flags"].replace_one({"_id": key}, {"_id": key, "value": store.flag(key)}, upsert=True)


def _oid(ref: str):
    try:
        from bson import ObjectId
        return ObjectId(ref)
    except Exception:  # noqa: BLE001
        return ref


def _run() -> None:
    while True:
        kind, key = _q.get()
        with _lock:
            _pending.pop((kind, key), None)
        for attempt in range(3):
            try:
                _flush_one(kind, key)
                break
            except Exception as e:  # noqa: BLE001
                print(f"[mongo] write {kind} {key} failed ({type(e).__name__}: {str(e)[:80]}), try {attempt + 1}/3")
                time.sleep(2 * (attempt + 1))


def push(kind: str, key) -> None:
    """Queue a mirror write (coalesced). Never blocks or raises."""
    global _worker
    if not URI and _db is _real_db:
        return
    with _lock:
        if (kind, key) in _pending:
            return
        _pending[(kind, key)] = True
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_run, daemon=True, name="mongo-mirror")
            _worker.start()
    _q.put((kind, key))


_real_db = _db


def flush(timeout: float = 10) -> None:
    """Wait until queued writes are done (tests, shutdown)."""
    end = time.time() + timeout
    while time.time() < end and (_pending or not _q.empty()):
        time.sleep(0.02)
    time.sleep(0.05)


# ---- restore / import --------------------------------------------------------------------------------------------------
def restore_if_empty() -> None:
    """Startup: an empty server restores everything; a running one still picks up library files and questions added in MongoDB
    (by the old portal or another instance), now and every SYNC_EVERY seconds."""
    from . import store
    if _db is _real_db and not URI:
        return
    try:
        if store.count("users") or store.count("materials"):
            n = pull(("materials", "questions"))
        else:
            n = pull()
        if n:
            print(f"[mongo] loaded {n} records from MongoDB")
    except Exception as e:  # noqa: BLE001
        print(f"[mongo] restore skipped: {type(e).__name__}: {str(e)[:120]}")
    _start_refresher()


SYNC_EVERY = int(os.getenv("MONGO_SYNC_SECONDS", "1800"))
_refresher = None


def _start_refresher() -> None:
    global _refresher
    if SYNC_EVERY <= 0 or (_refresher and _refresher.is_alive()):
        return

    def loop():
        while True:
            time.sleep(SYNC_EVERY)
            try:
                pull(("materials", "questions"))
            except Exception as e:  # noqa: BLE001
                print(f"[mongo] refresh failed: {type(e).__name__}: {str(e)[:100]}")
    _refresher = threading.Thread(target=loop, daemon=True, name="mongo-refresh")
    _refresher.start()


def pull(only: tuple[str, ...] = ("users", "materials", "questions", "payments", "gifts", "flags")) -> int:
    """Copy MongoDB -> SQLite, never overwriting rows that already exist locally. Returns the number of rows added."""
    from . import store
    db = _db()
    if db is None:
        return 0
    n = 0
    if "users" in only:
        for d in db["users"].find({}):
            if d.get("phone") and not store.find(str(d["phone"])):
                store.put_raw("users", doc_to_user(d))
                n += 1
    if "materials" in only:
        have = {m["ref"] for m in store.materials_all() if m["ref"]}
        for d in db["materials"].find({}):
            if str(d["_id"]) in have or not d.get("url") and not (d.get("fx") or {}).get("file"):
                continue
            if store.add_material(**{k: v for k, v in doc_to_material(d).items() if k not in ("created", "downloads")}) is not None:
                n += 1
    if "questions" in only:
        for d in db["examquestions"].find({}):
            if d.get("questionText") and store.add_question(**{k: v for k, v in doc_to_question(d).items() if k != "sig"}) is not None:
                n += 1
    if "payments" in only:
        for d in db["fundo_payments"].find({}):
            d = dict(d)
            d["id"] = d.pop("_id")
            store.put_raw("payments", d)
            n += 1
    if "gifts" in only:
        for d in db["fundo_gifts"].find({}):
            d = dict(d)
            d["code"] = d.pop("_id")
            store.put_raw("gifts", d)
            n += 1
    if "flags" in only:
        for d in db["fundo_flags"].find({}):
            store.set_flag(d["_id"], d.get("value"))
    if "materials" in only:
        store.migrate_urls()
    return n


def push_all() -> int:
    """Mirror everything SQLite -> MongoDB (use once after switching it on)."""
    from . import store
    n = 0
    for u in store.users():
        push("user", u["phone"])
        n += 1
    for m in store.materials_all():
        push("material", m["id"])
        n += 1
    for p in store.payments():
        push("payment", p["id"])
        n += 1
    return n
