"""Admin portal API (password from ADMIN_PASSWORD; disabled when it is not set)."""
import hmac
import os
import re
import time

from flask import Blueprint, jsonify, request, send_file

from fundo import bank, library, mongo, plans, store
from settings import DATA_DIR
from .. import auth

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@bp.post("/login")
def login():
    if not auth.throttle("admin", 8):
        return jsonify(error="Too many attempts."), 429
    pw = os.getenv("ADMIN_PASSWORD", "")
    d = request.get_json(silent=True) or {}
    if not pw or not hmac.compare_digest(str(d.get("password", "")), pw) or str(d.get("username", "")) != os.getenv("ADMIN_USERNAME", "admin"):
        return jsonify(error="Wrong admin login (or ADMIN_PASSWORD is not set on the server)."), 401
    return jsonify(token=auth.make_token("admin", "admin", days=1))


@bp.get("/stats")
@auth.admin_required
def stats():
    us = store.users()
    by = {}
    for u in us:
        by[u["plan"]] = by.get(u["plan"], 0) + 1
    day = time.time() - 86400
    return jsonify(students=len(us), active24h=sum(1 for u in us if u["last_active"] > day), plans=by, library=store.count_materials(), questions=store.count_questions(),
                   paid=len(store.payments("paid")), proofs=len(store.payments("proof")), requests=len(store.requests("open")), mongo=mongo.enabled(),
                   unlimited=plans.unlimited_for_all(), revenue=sum(p["amount"] for p in store.payments("paid")))


@bp.get("/users")
@auth.admin_required
def users():
    q = (request.args.get("q") or "").lower()
    rows = [u for u in store.users() if not q or q in u["phone"] or q in (u["name"] or "").lower() or q in (u["school"] or "").lower()]
    rows.sort(key=lambda u: -(u["last_active"] or u["joined_at"] or 0))
    return jsonify(users=[{k: u[k] for k in ("phone", "name", "school", "level_label", "grade", "plan", "credits", "blocked", "referral_count", "joined_at", "last_active")} for u in rows[:200]], total=len(rows))


@bp.post("/users/<phone>")
@auth.admin_required
def user_action(phone):
    d = request.get_json(silent=True) or {}
    act = d.get("action")
    if not store.find(phone):
        return jsonify(error="No such student."), 404
    if act == "plan":
        plan = str(d.get("plan", "")).upper()
        if plan not in plans.PLANS:
            return jsonify(error="Unknown plan."), 400
        plans.activate(phone, plan, int(d.get("days") or 30))
    elif act in ("block", "unblock"):
        store.update(phone, blocked=1 if act == "block" else 0)
    elif act == "bonus":
        plans.grant_bonus(phone, chats=int(d.get("chats") or 0), images=int(d.get("images") or 0), projects=int(d.get("projects") or 0))
    else:
        return jsonify(error="Unknown action."), 400
    return jsonify(ok=True)


@bp.get("/payments")
@auth.admin_required
def pay_list():
    rows = [p for p in store.payments() if p["status"] in ("proof", "pending", "paid", "rejected")][-100:][::-1]
    for p in rows:
        p["proof_url"] = f"/api/admin/proof/{p['id']}" if p.get("proof_file") else ""
    return jsonify(payments=rows)


@bp.get("/proof/<int:pid>")
@auth.admin_required
def proof(pid):
    p = store.payment(pid)
    f = (DATA_DIR / "proofs" / re.sub(r"[^\w.\-]", "", p["proof_file"])) if p and p.get("proof_file") else None
    return send_file(f) if f and f.is_file() else (jsonify(error="No proof file."), 404)


@bp.post("/payments/<int:pid>")
@auth.admin_required
def pay_action(pid):
    d = request.get_json(silent=True) or {}
    p = store.payment(pid)
    if not p or p["status"] not in ("proof", "pending"):
        return jsonify(error="No waiting payment with that id."), 400
    if d.get("action") == "approve":
        store.set_payment(pid, "paid")
        plans.activate(p["phone"], p["plan"])
    else:
        store.set_payment(pid, "rejected")
    _tell(p["phone"], f"✅ Payment confirmed! You're on {p['plan']}." if d.get("action") == "approve" else "❌ We couldn't confirm your payment. Please try again or contact support.")
    return jsonify(ok=True)


def _tell(phone: str, text: str) -> None:
    try:
        from bot import current_bot
        current_bot().deliver(phone, text)
    except Exception:  # noqa: BLE001  (web-only deployment: no WhatsApp bot in this process)
        pass


@bp.get("/materials")
@auth.admin_required
def mats():
    status = request.args.get("status", "pending")
    return jsonify(items=[{**{k: m[k] for k in ("id", "title", "category", "level", "grade", "subject", "year", "paper", "uploader", "status", "downloads", "url")}} for m in store.materials(status, limit=200)])


@bp.post("/materials/<int:mid>")
@auth.admin_required
def mat_action(mid):
    d = request.get_json(silent=True) or {}
    act = d.get("action")
    m = store.material(mid)
    if not m:
        return jsonify(error="Not found."), 404
    if act == "approve":
        library.approve(mid)
        if m["category"] == "paper":
            bank.index_in_background(mid)
        if m["uploader"] and m["uploader"].isdigit():
            r = plans.reward_upload(m["uploader"])
            _tell(m["uploader"], f"✅ Your upload '{m['title']}' was approved. {r or ''}")
    elif act == "reject":
        library.reject(mid)
    else:
        return jsonify(error="Unknown action."), 400
    return jsonify(ok=True)


@bp.post("/materials/add-url")
@auth.admin_required
def add_url():
    d = request.get_json(silent=True) or {}
    meta = {k: str(d.get(k, "")).strip() for k in ("category", "board", "level", "grade", "subject", "year", "paper", "title")}
    if not d.get("url") or not meta["title"] or meta["category"] not in library.CATEGORIES:
        return jsonify(error="Category, title and URL are required."), 400
    mid = library.add_url(meta, str(d["url"]).strip())
    if mid and meta["category"] == "paper":
        bank.index_in_background(mid)
    return jsonify(id=mid) if mid else (jsonify(error="Already in the library."), 400)


@bp.get("/requests")
@auth.admin_required
def reqs():
    return jsonify(requests=store.requests("open", 100))


@bp.post("/requests/<int:rid>/close")
@auth.admin_required
def close_req(rid):
    r = store.close_request(rid)
    if r:
        _tell(r["phone"], "📚 The material you asked for may now be in the library. Check it out!")
    return jsonify(ok=True)


@bp.post("/gift")
@auth.admin_required
def gift():
    d = request.get_json(silent=True) or {}
    plan = str(d.get("plan", "")).upper()
    if plan not in plans.PLANS:
        return jsonify(error="Unknown plan."), 400
    return jsonify(code=store.make_gift(plan, int(d.get("uses") or 1)))


@bp.post("/announce")
@auth.admin_required
def announce():
    t = str((request.get_json(silent=True) or {}).get("text", "")).strip()[:400]
    if not t:
        return jsonify(error="Write the announcement."), 400
    a = (store.flag("announcements", []) + [{"text": t, "ts": time.time()}])[-20:]
    store.set_flag("announcements", a)
    return jsonify(ok=True)


@bp.post("/settings")
@auth.admin_required
def settings_():
    d = request.get_json(silent=True) or {}
    if "unlimited" in d:
        store.set_flag("unlimited_all", bool(d["unlimited"]))
    return jsonify(ok=True, unlimited=plans.unlimited_for_all())


@bp.post("/mongo/<act>")
@auth.admin_required
def mongo_act(act):
    if not mongo.enabled():
        return jsonify(error="Set MONGODB_URI first."), 400
    return jsonify(count=mongo.pull() if act == "pull" else mongo.push_all())
