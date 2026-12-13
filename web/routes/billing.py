"""Paying for a plan: Paynow EcoCash push, or manual proof-of-payment screenshot approved by an admin."""
import re
import time

from flask import Blueprint, g, jsonify, request

from fundo import payments, plans, store
from settings import DATA_DIR
from .. import auth
from .account import profile

bp = Blueprint("billing", __name__, url_prefix="/api/pay")


@bp.post("/paynow")
@auth.student_required
def paynow():
    d = request.get_json(silent=True) or {}
    plan = str(d.get("plan", "")).upper()
    if plan not in plans.PLANS or not plans.PLANS[plan]["price"]:
        return jsonify(error="Choose a paid plan."), 400
    eco = re.sub(r"\D", "", str(d.get("ecocash", "")))
    if not re.fullmatch(r"0?7[1-9]\d{7}|2637[1-9]\d{7}", eco):
        return jsonify(error="Enter a valid EcoCash number, e.g. 0771234567."), 400
    ok, msg, info = payments.start(g.phone, plan, eco, store.user(g.phone)["email"])
    if not ok:
        return jsonify(error=msg, fallback_manual=True), 502
    notify = lambda t: None  # noqa: E731  (the website polls /status instead of being pushed to)
    import threading
    threading.Thread(target=payments.watch, args=(info["id"], g.phone, plan, info["poll_url"], notify), daemon=True).start()
    return jsonify(payment=info["id"], instructions=info.get("instructions") or "Approve the EcoCash prompt on your phone.")


@bp.get("/status/<int:pid>")
@auth.student_required
def status(pid):
    p = store.payment(pid)
    if not p or p["phone"] != g.phone:
        return jsonify(error="Not found."), 404
    return jsonify(status=p["status"], user=profile(g.phone) if p["status"] == "paid" else None)


@bp.post("/proof")
@auth.student_required
def proof():
    plan = str(request.form.get("plan", "")).upper()
    f = request.files.get("file")
    if plan not in plans.PLANS or not plans.PLANS[plan]["price"] or not f:
        return jsonify(error="Choose a plan and attach your payment screenshot."), 400
    raw = f.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        return jsonify(error="Screenshot too big (10 MB max)."), 400
    ext = ".pdf" if raw[:4] == b"%PDF" else ".png" if raw[:4] == b"\x89PNG" else ".jpg" if raw[:2] == b"\xff\xd8" else ""
    if not ext:
        return jsonify(error="Send a PNG, JPG or PDF screenshot."), 400
    d = DATA_DIR / "proofs"
    d.mkdir(parents=True, exist_ok=True)
    name = f"proof_{g.phone}_{int(time.time())}{ext}"
    (d / name).write_bytes(raw)
    pid = store.add_payment(g.phone, f"MANUAL-{g.phone}-{int(time.time())}", plan, plans.PLANS[plan]["price"], "manual", "", status="proof", proof_file=name,
                            note=str(request.form.get("note", ""))[:200])
    try:
        from fundo.flows import notify_owners
        notify_owners(f"💳 Website payment proof #{pid}: {store.user(g.phone)['name']} ({g.phone}) wants {plan} (${plans.PLANS[plan]['price']}). Review it in the admin page or send /approvepay {pid}")
    except Exception as e:  # noqa: BLE001
        print(f"[web] owner notify skipped: {e!r}")
    return jsonify(payment=pid, message="Got it! An admin will check your proof and activate your plan.")
