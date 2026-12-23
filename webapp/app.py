"""Sagentic web app — a ChatGPT-style PWA wired into the same agent core as the Telegram bot.

Single owner (Mr Frank). Auth: one-time PIN (set on first visit) -> 30-day bearer token.
Each /api/chat spawns a background run against agent.core.agent (thread-safe, per-chat lock);
the frontend polls /api/run/<id> for events (polling survives proxy buffering better than SSE).
App state lives in the "app" chat id, so memory/workspace are separate from Telegram chats.
"""
import hashlib
import json
import mimetypes
import re
import secrets
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, jsonify, request, send_from_directory  # noqa: E402

from agent import cancel, memory, shellsession, vision  # noqa: E402
from agent.core import agent as run_agent  # noqa: E402
from agent.workspace import chat_dir  # noqa: E402
from context import current_chat_id  # noqa: E402
from settings import DATA_DIR, OWNER_IDS, MAX_UPLOAD_BYTES  # noqa: E402

APP_CHAT = "app"
WEB = Path(__file__).parent / "web"
STATE_FILE = DATA_DIR / "webapp" / "webapp.json"
TOKEN_TTL = 30 * 86400
MAX_EVENT_KEEP = 400
MAX_FILES = 30

app = Flask(__name__, static_folder=None)
OWNER = next(iter(OWNER_IDS))
runs: dict = {}
_runs_lock = threading.Lock()


# ---------------------------------------------------------------- state / auth
def _load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def _save_state(st: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st))
    STATE_FILE.chmod(0o600)


def _pin_hash(pin: str) -> str:
    return hashlib.sha256(("sagentic|" + pin).encode()).hexdigest()


def _tok_hash(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


def require_token():
    """Return (True, None) on success or (None, (resp, code)) on failure."""
    m = re.match(r"^Bearer\s+(\S+)$", request.headers.get("Authorization", ""))
    if not m:
        return None, (jsonify(error="missing token"), 401)
    st = _load_state()
    exp = (st.get("tokens") or {}).get(_tok_hash(m.group(1)))
    if not exp or exp < time.time():
        return None, (jsonify(error="expired - sign in again"), 401)
    return True, None


def public_state():
    st = _load_state()
    chat = [
        {"role": m["role"], "content": m["content"], "ts": m.get("ts")}
        for m in memory.load(APP_CHAT, limit=60)
        if m.get("role") in ("user", "assistant") and not m.get("tool_calls")
    ][-40:]
    return {"pin_set": bool(st.get("pin_hash")), "chat": chat}


# ---------------------------------------------------------------- run engine
def _chat_event(kind: str, data: dict):
    with _runs_lock:
        r = runs.get(APP_CHAT)
        if not r:
            return
        r["events"].append({"i": r["n"], "kind": kind, "data": data, "ts": time.time()})
        r["n"] += 1
        if len(r["events"]) > MAX_EVENT_KEEP:
            del r["events"][: len(r["events"]) - MAX_EVENT_KEEP]
        r["ev"].set()


def _run_thread(run_id: str, message: str):
    with _runs_lock:
        r = runs[run_id]

    def on_event(txt):
        _chat_event("progress", {"text": txt})

    try:
        reply = run_agent(message, APP_CHAT, user_id=OWNER, on_event=on_event, route=True)
        r["done"] = True
        r["error"] = None
        _chat_event("result", {"reply": reply or "Done."})
    except Exception as e:
        r["done"] = True
        r["error"] = f"{type(e).__name__}: {e}"
        _chat_event("error", {"text": str(e)})


def _get_run(run_id: str):
    with _runs_lock:
        return runs.get(run_id)


# ---------------------------------------------------------------- api
@app.get("/api/public")
def api_public():
    return jsonify(public_state())


@app.post("/api/setup")
def api_setup():
    pin = str((request.json or {}).get("pin", ""))
    if not re.fullmatch(r"[0-9]{4,8}", pin):
        return jsonify(error="PIN must be 4-8 digits"), 400
    st = _load_state()
    st["pin_hash"] = _pin_hash(pin)
    st["tokens"] = {}
    _save_state(st)
    return jsonify(ok=True)


@app.post("/api/login")
def api_login():
    st = _load_state()
    if not st.get("pin_hash"):
        return jsonify(error="PIN not set"), 409
    pin = str((request.json or {}).get("pin", ""))
    if _pin_hash(pin) != st["pin_hash"]:
        return jsonify(error="wrong PIN"), 403
    tok = secrets.token_urlsafe(40)
    st["tokens"] = {k: v for k, v in st["tokens"].items() if v > time.time()}
    st["tokens"][_tok_hash(tok)] = time.time() + TOKEN_TTL
    _save_state(st)
    return jsonify(token=tok, expires_in=TOKEN_TTL)


@app.post("/api/logout")
def api_logout():
    ok, err = require_token()
    if not ok:
        return err
    m = re.match(r"^Bearer\s+(\S+)$", request.headers.get("Authorization", ""))
    st = _load_state()
    if m:
        st["tokens"].pop(_tok_hash(m.group(1)), None)
    _save_state(st)
    return jsonify(ok=True)


@app.get("/api/files")
def api_files():
    ok, err = require_token()
    if not ok:
        return err
    tok = current_chat_id.set(APP_CHAT)
    try:
        base = chat_dir()
        files = []
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(base)
            if rel.parts and rel.parts[0] == "uploads":
                continue
            files.append({
                "path": str(rel),
                "name": p.name,
                "size": p.stat().st_size,
                "mime": mimetypes.guess_type(p.name)[0] or "",
            })
            if len(files) >= MAX_FILES:
                break
        return jsonify(files=files)
    finally:
        current_chat_id.reset(tok)


@app.get("/api/file")
def api_file():
    ok, err = require_token()
    if not ok:
        return err
    p = Path(request.args.get("path", ""))
    if ".." in p.parts or p.is_absolute() or not p.parts:
        return jsonify(error="bad path"), 400
    tok = current_chat_id.set(APP_CHAT)
    try:
        from agent.workspace import resolve
        try:
            target = resolve(str(p))
            if not target.is_file():
                return jsonify(error="not found"), 404
            mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            return send_from_directory(str(target.parent), target.name, mimetype=mime)
        except Exception:
            return jsonify(error="outside workspace"), 403
    finally:
        current_chat_id.reset(tok)


@app.post("/api/upload")
def api_upload():
    ok, err = require_token()
    if not ok:
        return err
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="no file"), 400
    data = f.read()
    if len(data) > MAX_UPLOAD_BYTES:
        return jsonify(error="file too big (max 20 MB)"), 400
    tok = current_chat_id.set(APP_CHAT)
    try:
        base = chat_dir()
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f.filename)[:80] or "upload"
        dest = base / "uploads" / f"{int(time.time())}_{secrets.token_hex(4)}_{safe}"
        dest.write_bytes(data)
        extra = ""
        try:
            mime = vision.guess_mime(dest)
            if mime.startswith("image/") or mime in ("application/pdf", "text/plain"):
                extra = vision.analyze(dest)[:3000]
        except Exception as e:
            extra = f"auto-analysis unavailable: {e}"
        return jsonify(path=f"uploads/{dest.name}", size=dest.stat().st_size, analysis=extra)
    finally:
        current_chat_id.reset(tok)


@app.post("/api/chat")
def api_chat():
    ok, err = require_token()
    if not ok:
        return err
    body = request.get_json(silent=True) or {}
    message = str(body.get("message", "")).strip()
    files = [str(f) for f in body.get("files", []) if isinstance(f, str) and not f.startswith("uploads/app_")]
    if files:
        message = (message + "\n\n[Attached files in my workspace: " + ", ".join(files) + " — use these.]"
                   ) if message else ("[Attached files in my workspace: " + ", ".join(files) + " — use these.]"
                   )
    if not message:
        return jsonify(error="empty message"), 400
    with _runs_lock:
        if not runs.get(APP_CHAT, {}).get("done", True):
            return jsonify(error="still working on the previous message - wait or press Stop"), 409
        runs[APP_CHAT] = {"id": APP_CHAT, "done": False, "events": [], "n": 0, "ev": threading.Event(), "error": None}
    threading.Thread(target=_run_thread, args=(APP_CHAT, message), daemon=True).start()
    return jsonify(run_id=APP_CHAT)


@app.get("/api/run/<run_id>")
def api_run(run_id: str):
    ok, err = require_token()
    if not ok:
        return err
    r = _get_run(run_id)
    if r is None:
        return jsonify(error="unknown run"), 404
    r["ev"].wait(timeout=2.5)
    out = r["events"]
    r["events"] = []
    return jsonify(run_id=run_id, done=r["done"], error=r["error"], events=out)


@app.post("/api/stop")
def api_stop():
    ok, err = require_token()
    if not ok:
        return err
    cancel.request(APP_CHAT)
    return jsonify(ok=True, note="stopping after the current step")


@app.post("/api/reset")
def api_reset():
    ok, err = require_token()
    if not ok:
        return err
    memory.clear(APP_CHAT)
    shellsession.reset(APP_CHAT)
    return jsonify(ok=True)


@app.get("/api/health")
def api_health():
    return jsonify(ok=True, ts=time.strftime("%Y-%m-%dT%H:%M:%S"))


# ---------------------------------------------------------------- static / PWA
@app.get("/")
def index():
    return send_from_directory(WEB, "index.html")


@app.get("/manifest.json")
def manifest():
    return send_from_directory(WEB, "manifest.json")


@app.get("/sw.js")
def sw():
    return send_from_directory(WEB, "sw.js", mimetype="application/javascript")


@app.get("/app.js")
def appjs():
    return send_from_directory(WEB, "app.js", mimetype="application/javascript")


@app.get("/icon-192.png")
def icon192():
    return send_from_directory(WEB, "icon-192.png")


@app.get("/icon-512.png")
def icon512():
    return send_from_directory(WEB, "icon-512.png")


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify(error="not found"), 404
    return send_from_directory(WEB, "index.html")


if __name__ == "__main__":
    import os
    port = int(os.getenv("PORT", "5130"))
    app.run(host="127.0.0.1", port=port, threaded=True)
