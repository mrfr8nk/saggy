"""Sign up / log in / profile / plans / referrals / gift codes / schools."""
import json
import time
from pathlib import Path

from flask import Blueprint, g, jsonify, request

from fundo import library, plans, store, study, theme
from .. import auth

bp = Blueprint("account", __name__, url_prefix="/api")
SCHOOLS: list[str] = json.loads((Path(__file__).parents[2] / "fundo" / "data" / "schools.json").read_text(encoding="utf-8"))
GRADES = {k: g_ for k, _, g_ in study.LEVELS}


def _pw_key(phone: str) -> str:
    return f"webpw:{phone}"


def profile(phone: str) -> dict:
    u = plans.refresh(phone)
    p = plans.PLANS[u["plan"]]
    if not u["referral_code"]:
        store.new_referral_code(phone)
        u = store.user(phone)
    owner = plans.is_owner(phone) or plans.unlimited_for_all()
    usage = {}
    for f in ("chat", "image", "pdf", "mock", "voice"):
        n, per = p[f]
        usage[f] = {"limit": None if n == float("inf") else n, "left": None if (owner or n == float("inf")) else max(0, plans.remaining(u, f)), "per": "day" if per == "d" else "month"}
    return {"phone": phone, "name": u["name"], "email": u["email"], "school": u["school"], "level_type": u["level_type"], "level_label": u["level_label"],
            "grade": u["grade"], "plan": u["plan"], "price": p["price"], "expires": plans.fmt_date(u["plan_expires_at"]) if u["plan_expires_at"] else "",
            "credits": u["credits"], "bonus": {"chats": u["extra_messages"], "images": u["extra_images"], "pdfs": u["extra_projects"]}, "usage": usage,
            "referral_code": u["referral_code"], "referrals": u["referral_count"], "builder": plans.builder_allowed(phone), "owner": owner,
            "unlimited": owner, "uploads_approved": u["uploads_approved"]}


@bp.get("/config")
def config():
    from fundo import payments
    import settings
    return jsonify(name=theme.NAME, tagline=theme.TAGLINE, creator=theme.CREATOR, partner=theme.PARTNER, site=theme.SITE, channel=theme.CHANNEL_URL,
                   levels=[{"key": k, "label": lab, "grades": g_} for k, lab, g_ in study.LEVELS], paynow=payments.enabled(),
                   manual={"ecocash": settings.PAY_ECOCASH_NUMBER, "name": settings.PAY_ACCOUNT_NAME},
                   plans=[{"name": n, "price": p["price"], "credits": plans.PLAN_CREDITS[n], "builder": p["builder"],
                           "limits": {f: {"n": None if p[f][0] == float("inf") else p[f][0], "per": "day" if p[f][1] == "d" else "month"} for f in ("chat", "image", "pdf", "mock", "voice")}}
                          for n, p in plans.PLANS.items()])


@bp.post("/auth/signup")
def signup():
    if not auth.throttle("signup", 8):
        return jsonify(error="Too many attempts. Try again in a few minutes."), 429
    d = request.get_json(silent=True) or {}
    phone = auth.norm_phone(d.get("phone"))
    pw = str(d.get("password") or "")
    name = str(d.get("name") or "").strip()[:60]
    if not auth.valid_phone(phone):
        return jsonify(error="Enter your WhatsApp number with country code, e.g. 263771234567."), 400
    if len(pw) < 6:
        return jsonify(error="Password must be at least 6 characters."), 400
    if len(name) < 2:
        return jsonify(error="Please enter your name."), 400
    if store.flag(_pw_key(phone)):
        return jsonify(error="This number already has an account. Log in instead."), 409
    existing = store.find(phone)
    if existing and (existing["welcomed"] or existing["last_active"]):          # a WhatsApp student: prove the number is theirs
        c = store.flag(f"webcode:{phone}") or {}
        if not c or c.get("exp", 0) < time.time() or str(d.get("code", "")).strip() != c.get("code"):
            return jsonify(error="This number already uses Fundo AI on WhatsApp. Send *weblink* to the bot there, then enter the 6-digit code here.", need_code=True), 403
        store.set_flag(f"webcode:{phone}", {})
    lt = d.get("level_type") if d.get("level_type") in GRADES else "olevel"
    grade = d.get("grade") if d.get("grade") in GRADES[lt] else GRADES[lt][0]
    lab = next(lab for k, lab, _ in study.LEVELS if k == lt)
    is_new = existing is None
    store.update(phone, name=name, email=str(d.get("email") or "")[:80], school=str(d.get("school") or "")[:90], level_type=lt, level_label=lab, grade=grade, welcomed=1)
    store.set_flag(_pw_key(phone), auth.hash_password(pw))
    ref_msg = None
    if is_new and d.get("referral"):
        ref_msg = plans.apply_referral(phone, str(d["referral"]))
    store.new_referral_code(phone)
    return jsonify(token=auth.make_token(phone), user=profile(phone), referred=bool(ref_msg))


@bp.post("/auth/login")
def login():
    if not auth.throttle("login", 12):
        return jsonify(error="Too many attempts. Try again in a few minutes."), 429
    d = request.get_json(silent=True) or {}
    phone = auth.norm_phone(d.get("phone"))
    stored = store.flag(_pw_key(phone))
    if not stored or not auth.check_password(str(d.get("password") or ""), stored):
        return jsonify(error="Wrong number or password."), 401
    return jsonify(token=auth.make_token(phone), user=profile(phone))


@bp.post("/auth/reset")
def reset():
    """Forgot password: send *weblink* on WhatsApp, enter the code and a new password."""
    if not auth.throttle("reset", 6):
        return jsonify(error="Too many attempts. Try again in a few minutes."), 429
    d = request.get_json(silent=True) or {}
    phone = auth.norm_phone(d.get("phone"))
    c = store.flag(f"webcode:{phone}") or {}
    if not c or c.get("exp", 0) < time.time() or str(d.get("code", "")).strip() != c.get("code") or len(str(d.get("password") or "")) < 6:
        return jsonify(error="Invalid or expired code. Send *weblink* to Fundo AI on WhatsApp for a new one (password: 6+ characters)."), 400
    store.set_flag(f"webcode:{phone}", {})
    store.set_flag(_pw_key(phone), auth.hash_password(d["password"]))
    return jsonify(token=auth.make_token(phone), user=profile(phone))


@bp.get("/me")
@auth.student_required
def me():
    store.update(g.phone, last_active=time.time())
    return jsonify(user=profile(g.phone), notices=sorted(store.flag("announcements", [])[-5:] + library.personal_notices(g.phone), key=lambda n: n.get("ts", 0)))


@bp.put("/me")
@auth.student_required
def update_me():
    d = request.get_json(silent=True) or {}
    f = {}
    for k, n in (("name", 60), ("email", 80), ("school", 90)):
        if k in d:
            f[k] = str(d[k]).strip()[:n]
    if d.get("level_type") in GRADES:
        f["level_type"] = d["level_type"]
        f["level_label"] = next(lab for k, lab, _ in study.LEVELS if k == d["level_type"])
        f["grade"] = d.get("grade") if d.get("grade") in GRADES[d["level_type"]] else GRADES[d["level_type"]][0]
    elif d.get("grade"):
        f["grade"] = str(d["grade"])[:20]
    store.update(g.phone, **f)
    return jsonify(user=profile(g.phone))


@bp.get("/schools")
def schools():
    q = (request.args.get("q") or "").strip().lower()
    if len(q) < 2:
        return jsonify(schools=[])
    starts = [s for s in SCHOOLS if s.lower().startswith(q)]
    rest = [s for s in SCHOOLS if q in s.lower() and s not in starts]
    return jsonify(schools=(starts + rest)[:12])


@bp.post("/redeem")
@auth.student_required
def redeem():
    plan, msg = store.redeem_gift(str((request.get_json(silent=True) or {}).get("code", "")), g.phone)
    if not plan:
        return jsonify(error=msg), 400
    plans.activate(g.phone, plan)
    return jsonify(user=profile(g.phone), message=f"Gift accepted. You are now on {plan}.")


@bp.post("/support")
@auth.student_required
def support():
    t = str((request.get_json(silent=True) or {}).get("text", "")).strip()[:1000]
    if len(t) < 3:
        return jsonify(error="Write your message first."), 400
    return jsonify(ref=store.add_report(g.phone, t))


_SUGG_TO = {"/app/chat", "/app/notebook", "/app/project", "/app/mock", "/app/quiz", "/app/library", "/app/image", "/app/voice", "/app/plans"}


def _fallback_suggestions(u: dict) -> list[dict]:
    lv = u.get("level_label") or "your level"
    return [{"icon": "mock", "title": "Sit a mock exam", "text": f"Practise with real past-paper questions for {lv}.", "to": "/app/mock"},
            {"icon": "notebook", "title": "Make revision notes", "text": "Pick a topic you find hard and get a clean PDF with worked examples.", "to": "/app/notebook"},
            {"icon": "quiz", "title": "Quick 5-question quiz", "text": "Five minutes a day builds exam confidence.", "to": "/app/quiz"},
            {"icon": "library", "title": "Browse past papers", "text": "ZIMSEC and Cambridge papers, notes and textbooks.", "to": "/app/library"}]


@bp.get("/suggestions")
@auth.student_required
def suggestions():
    """AI study suggestions for the dashboard: cached per student per day (refresh allowed once a minute), never counted against limits."""
    key, now = f"sugg:{g.phone}", time.time()
    c = store.flag(key, None)
    refresh = request.args.get("refresh") == "1"
    if c and (not refresh and time.strftime("%Y-%m-%d") == c.get("day") or now - c.get("ts", 0) < 60):
        return jsonify(items=c["items"], ai=c.get("ai", False))
    u = store.user(g.phone)
    items, ai = _fallback_suggestions(u), False
    try:
        from fundo import llm
        sysmsg = ("You are Fundo AI's study coach for Zimbabwean students (ZIMSEC and Cambridge). Reply with ONLY a JSON array of exactly 4 objects: "
                  '{"icon":"mock|notebook|quiz|chat|library|project|image|voice","title":"max 5 words","text":"one friendly sentence, max 18 words, specific to the student","to":"/app/mock|/app/notebook|/app/quiz|/app/chat|/app/library|/app/project|/app/image|/app/voice"}. '
                  "Vary the tools. Never invent facts or past-paper content. No markdown.")
        usr = (f"Student: level {u.get('level_label') or 'unknown'}, grade {u.get('grade') or 'unknown'}, plan {u['plan']}, uploads approved {u['uploads_approved']}. "
               f"Today is {time.strftime('%A %d %B %Y')} (exam seasons: ZIMSEC Oct-Nov, Cambridge May-June and Oct-Nov).")
        got = llm.complete_json(sysmsg, usr, fast=True)
        ok = [{"icon": str(x.get("icon", "chat"))[:12], "title": str(x.get("title", ""))[:48], "text": str(x.get("text", ""))[:140], "to": x.get("to")}
              for x in (got if isinstance(got, list) else []) if isinstance(x, dict) and x.get("to") in _SUGG_TO and x.get("title")]
        if len(ok) >= 3:
            items, ai = ok[:4], True
    except Exception as e:  # noqa: BLE001
        print(f"[suggestions] {type(e).__name__}: {str(e)[:100]}")
    store.set_flag(key, {"day": time.strftime("%Y-%m-%d"), "ts": now, "items": items, "ai": ai})
    return jsonify(items=items, ai=ai)
