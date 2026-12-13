"""Accounts for the website: phone number + password, signed tokens (no JWT library needed), admin login."""
import base64
import functools
import hashlib
import hmac
import json
import os
import secrets
import time

from flask import g, jsonify, request

from fundo import store
import settings

TOKEN_DAYS = 30


def _secret() -> bytes:
    s = os.getenv("WEB_SECRET", "")
    if not s:                                              # no env secret: make one once and keep it with the data
        s = store.flag("web_secret")
        if not s:
            s = secrets.token_hex(32)
            store.set_flag("web_secret", s)
    return s.encode()


def make_token(sub: str, role: str = "student", days: int = TOKEN_DAYS) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"s": sub, "r": role, "e": int(time.time() + days * 86400)}).encode()).decode().rstrip("=")
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_token(tok: str) -> dict | None:
    try:
        body, sig = tok.rsplit(".", 1)
        if not hmac.compare_digest(sig, hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()):
            return None
        d = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return d if d["e"] > time.time() else None
    except (ValueError, KeyError, TypeError):
        return None


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + "$" + hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


def check_password(pw: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$")
        return hmac.compare_digest(hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1).hex(), h)
    except (ValueError, TypeError):
        return False


def norm_phone(p: str) -> str:
    return settings.norm_id(p or "")


def valid_phone(p: str) -> bool:
    return p.isdigit() and 9 <= len(p) <= 15


def _bearer() -> str:
    h = request.headers.get("Authorization", "")
    return h[7:].strip() if h.lower().startswith("bearer ") else request.args.get("t", "")


def student_required(fn):
    @functools.wraps(fn)
    def inner(*a, **k):
        d = read_token(_bearer())
        if not d or d["r"] != "student":
            return jsonify(error="Please log in again."), 401
        g.phone = d["s"]
        if (store.find(g.phone) or {}).get("blocked"):
            return jsonify(error="This account is restricted."), 403
        return fn(*a, **k)
    return inner


def admin_required(fn):
    @functools.wraps(fn)
    def inner(*a, **k):
        d = read_token(_bearer())
        if not d or d["r"] != "admin":
            return jsonify(error="Admin login required."), 401
        return fn(*a, **k)
    return inner


# crude per-IP throttle for login/signup (memory only, fine for one process)
_hits: dict[str, list[float]] = {}


def throttle(key: str, limit: int = 10, window: int = 300) -> bool:
    """Schools share one IP, so limits are generous; WEB_THROTTLE=0 switches this off (tests)."""
    if os.getenv("WEB_THROTTLE") == "0":
        return True
    limit *= 4
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()
    k = f"{key}:{ip}"
    now = time.time()
    arr = [t for t in _hits.get(k, []) if now - t < window]
    arr.append(now)
    _hits[k] = arr
    return len(arr) <= limit
