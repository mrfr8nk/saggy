"""Plans, credits and limits (ported from the original Fundo AI db.js, minus MongoDB).

Daily counters reset at midnight Harare time (UTC+2). Monthly counters reset on a rolling 30-day cycle from plan activation.
A plan lasts 30 days, then the student drops back to FREE. Owners and the global 'unlimited' flag bypass every limit.
"""
import time
from datetime import datetime, timedelta, timezone

import settings
from . import store

HARARE = timezone(timedelta(hours=2))
MONTH = 30 * 86400
INF = float("inf")
FEATURES = ("chat", "image", "pdf", "mock", "voice", "notebook")  # 'notebook' shares the pdf allowance

# per-plan limits: (chat, image, pdf, mock, voice) and whether the number is per day ('d') or per month ('m')
PLANS = {
    "FREE":    {"price": 0,  "chat": (25, "d"), "image": (3, "d"), "pdf": (1, "d"), "mock": (3, "d"), "voice": (10, "d"), "builder": False},
    "STARTER": {"price": 1,  "chat": (2000, "m"), "image": (200, "m"), "pdf": (3, "m"), "mock": (10, "m"), "voice": (50, "d"), "builder": False},
    "BASIC":   {"price": 3,  "chat": (9000, "m"), "image": (600, "m"), "pdf": (10, "m"), "mock": (20, "m"), "voice": (100, "d"), "builder": False},
    "PRO":     {"price": 10, "chat": (30000, "m"), "image": (1500, "m"), "pdf": (50, "m"), "mock": (50, "m"), "voice": (300, "d"), "builder": True},
    "PREMIUM": {"price": 20, "chat": (INF, "m"), "image": (INF, "m"), "pdf": (INF, "m"), "mock": (INF, "m"), "voice": (INF, "d"), "builder": True},
}
PLAN_CREDITS = {"FREE": 0, "STARTER": 200, "BASIC": 1000, "PRO": 5000, "PREMIUM": 20000}
ORDER = list(PLANS)
LABEL = {"chat": "chats", "image": "images", "pdf": "PDFs", "mock": "mock exams", "voice": "voice replies", "notebook": "PDFs"}
FEATURE_KEY = {"notebook": "pdf"}  # features that draw from another bucket


def now() -> float:
    return time.time()


def today() -> str:
    return datetime.now(HARARE).strftime("%Y-%m-%d")


def is_owner(phone: str) -> bool:
    return settings.norm_id(phone) in {settings.norm_id(o) for o in settings.OWNER_IDS}


def unlimited_for_all() -> bool:
    return bool(store.flag("unlimited_all", False))


def _fresh_usage() -> dict:
    return {"date": today(), "d": {}, "m": {}}


def refresh(phone: str) -> dict:
    """Apply plan expiry plus the daily and monthly resets. Returns the up-to-date user row."""
    u = store.user(phone)
    changes: dict = {}
    t = now()
    plan = u["plan"] if u["plan"] in PLANS else "FREE"
    if plan != "FREE" and u["plan_expires_at"] and t >= u["plan_expires_at"]:
        plan = "FREE"
        changes.update(plan="FREE", plan_expires_at=0.0, next_reset=0.0)
    if isinstance(u["usage"], dict) and u["usage"].get("date"):
        usage = u["usage"]
    else:
        usage = _fresh_usage()
        changes["usage"] = usage
    usage.setdefault("d", {})
    usage.setdefault("m", {})
    if usage.get("date") != today():
        usage["date"], usage["d"] = today(), {}
        changes["usage"] = usage
    if plan != "FREE" and u["next_reset"] and t >= u["next_reset"]:
        usage["m"] = {}
        changes["usage"] = usage
        changes["next_reset"] = u["next_reset"] + MONTH * (1 + int((t - u["next_reset"]) // MONTH))
    if plan == "FREE":
        if usage["m"]:
            usage["m"] = {}
            changes["usage"] = usage
    if changes:
        store.update(phone, **changes)
        u = store.user(phone)
    return u


def _bucket(feature: str) -> str:
    return FEATURE_KEY.get(feature, feature)


def limit_of(plan: str, feature: str) -> tuple[float, str]:
    return PLANS[plan][_bucket(feature)]


def used(u: dict, feature: str) -> int:
    n, per = limit_of(u["plan"], feature)
    return int(u["usage"].get(per, {}).get(_bucket(feature), 0))


def remaining(u: dict, feature: str) -> float:
    n, _ = limit_of(u["plan"], feature)
    return n - used(u, feature)


def check(phone: str, feature: str) -> tuple[bool, str]:
    """May this student use `feature` now? -> (ok, message if not)."""
    if is_owner(phone) or unlimited_for_all():
        return True, ""
    u = refresh(phone)
    if u["blocked"]:
        return False, "🚫 Your account has been restricted. Contact support if you think this is a mistake."
    b = _bucket(feature)
    if remaining(u, feature) > 0:
        return True, ""
    # bonus balances from referrals / uploads / credits
    if b == "chat" and u["extra_messages"] > 0:
        return True, ""
    if b == "image" and u["extra_images"] > 0:
        return True, ""
    if b == "pdf" and u["extra_projects"] > 0:
        return True, ""
    return False, limit_message(u, feature)


def consume(phone: str, feature: str, n: int = 1) -> None:
    """Count one use. Plan allowance first, then bonus balances. Owners are not counted."""
    if is_owner(phone) or unlimited_for_all():
        return
    u = refresh(phone)
    b = _bucket(feature)
    lim, per = limit_of(u["plan"], feature)
    usage = u["usage"]
    cur = int(usage.get(per, {}).get(b, 0))
    if lim - cur >= n:
        usage.setdefault(per, {})[b] = cur + n
        store.update(phone, usage=usage)
        return
    field = {"chat": "extra_messages", "image": "extra_images", "pdf": "extra_projects"}.get(b)
    if field and u[field] > 0:
        store.update(phone, **{field: max(0, u[field] - n)})
        return
    usage.setdefault(per, {})[b] = cur + n  # over the line (a race): still record it
    store.update(phone, usage=usage)


def limit_message(u: dict, feature: str) -> str:
    n, per = limit_of(u["plan"], feature)
    when = "today" if per == "d" else "this month"
    reset = "Resets at midnight (Harare time)." if per == "d" else f"Resets {fmt_date(u['next_reset'])}." if u["next_reset"] else ""
    nxt = next_plan(u["plan"])
    up = ""
    if nxt:
        np_ = PLANS[nxt]
        up = (f"\n\n💎 *{nxt}* (${np_['price']}/month) gives you {_fmt(np_['chat'][0])} chats, {_fmt(np_['image'][0])} images, "
              f"{_fmt(np_['pdf'][0])} PDFs and {_fmt(np_['mock'][0])} mock exams. Tap *Upgrade* below, it takes a minute with EcoCash.")
    return (f"⚠️ You have used all your *{LABEL.get(feature, feature)}* for {when} on the *{u['plan']}* plan ({int(n)}). {reset}"
            f"\n\n🎁 Tip: invite friends with *invite* to earn bonus chats, images and PDFs.{up}")


def next_plan(plan: str) -> str | None:
    i = ORDER.index(plan) if plan in ORDER else 0
    return ORDER[i + 1] if i + 1 < len(ORDER) else None


def fmt_date(ts: float) -> str:
    return datetime.fromtimestamp(ts, HARARE).strftime("%d %b %Y") if ts else "—"


def builder_allowed(phone: str) -> bool:
    """May this student use the agent's heavy tools (shell, projects, previews, browser)?"""
    if is_owner(phone) or unlimited_for_all():
        return True
    u = refresh(phone)
    need = (settings.AGENT_BUILDER_MIN_PLAN if hasattr(settings, "AGENT_BUILDER_MIN_PLAN") else "PRO").upper()
    if need not in PLANS:
        need = "PRO"
    return ORDER.index(u["plan"]) >= ORDER.index(need)


# ---- changing plans ------------------------------------------------------------------------------------------------
def activate(phone: str, plan: str, days: int = 30) -> dict:
    """Start (or renew) a paid plan, add its credits, reset the counters."""
    plan = plan.upper()
    if plan not in PLANS:
        raise ValueError(f"unknown plan {plan}")
    t = now()
    u = store.user(phone)
    base = u["plan_expires_at"] if u["plan"] == plan and u["plan_expires_at"] > t else t  # renewing early keeps the time left
    fields = dict(plan=plan, credits=u["credits"] + PLAN_CREDITS[plan], plan_activated_at=t,
                  plan_expires_at=0.0 if plan == "FREE" else base + days * 86400,
                  next_reset=0.0 if plan == "FREE" else t + MONTH)
    usage = _fresh_usage()
    fields["usage"] = usage
    store.update(phone, **fields)
    return store.user(phone)


def grant_bonus(phone: str, chats: int = 0, images: int = 0, projects: int = 0) -> None:
    store.add(phone, extra_messages=chats, extra_images=images, extra_projects=projects)


# ---- referrals -----------------------------------------------------------------------------------------------------
REFERRER_BONUS = dict(chats=5, images=2, projects=1)


def apply_referral(new_phone: str, code: str) -> str | None:
    """Credit the referrer when a *new* student signs up with their code. -> referrer's phone, or None."""
    code = (code or "").strip().upper()
    me = store.user(new_phone)
    if not code or me["referred_by"]:
        return None
    ref = store.by_referral_code(code)
    if not ref or ref["phone"] == str(new_phone):
        return None
    store.update(new_phone, referred_by=ref["phone"])
    users = list(ref["referred_users"])
    if str(new_phone) not in users:
        users.append(str(new_phone))
    store.update(ref["phone"], referred_users=users)
    store.add(ref["phone"], referral_count=1)
    grant_bonus(ref["phone"], **REFERRER_BONUS)
    return ref["phone"]


# ---- upload rewards ------------------------------------------------------------------------------------------------
def reward_upload(phone: str) -> str | None:
    """Every 3rd approved upload earns +1 PDF, +10 chats and +2 images. -> message when a reward was given."""
    store.add(phone, uploads_approved=1)
    u = store.user(phone)
    earned = u["uploads_approved"] // 3
    if earned > u["uploads_rewarded"]:
        store.update(phone, uploads_rewarded=earned)
        grant_bonus(phone, chats=10, images=2, projects=1)
        return "🎉 *Reward unlocked!* 3 approved uploads = +1 bonus PDF, +10 chats and +2 images."
    return None


# ---- display -------------------------------------------------------------------------------------------------------
def _fmt(n) -> str:
    return "Unlimited" if n == INF else f"{int(n):,}"


def usage_text(phone: str) -> str:
    u = refresh(phone)
    if is_owner(phone) or unlimited_for_all():
        return "👑 *Usage:* unlimited."
    p = PLANS[u["plan"]]
    lines = [f"📊 *Your plan: {u['plan']}*" + (f" (${p['price']}/month)" if p["price"] else " (free)")]
    if u["plan_expires_at"]:
        lines.append(f"⏳ Expires: {fmt_date(u['plan_expires_at'])}")
    if u["next_reset"]:
        lines.append(f"🔄 Monthly counters reset: {fmt_date(u['next_reset'])}")
    lines.append("")
    for f, icon in (("chat", "💬"), ("image", "🖼️"), ("pdf", "📄"), ("mock", "🎓"), ("voice", "🎧")):
        n, per = p[f]
        left = remaining(u, f)
        lines.append(f"{icon} {LABEL[f].capitalize()}: {_fmt(max(0, left))} / {_fmt(n)} left {'today' if per == 'd' else 'this month'}")
    lines.append("")
    lines.append(f"🎁 Bonus: {u['extra_messages']} chats · {u['extra_images']} images · {u['extra_projects']} PDFs")
    if PLAN_CREDITS[u["plan"]] or u["credits"]:
        lines.append(f"💳 Credits: {u['credits']:,}")
    lines.append(f"👨‍🎓 Referrals: {u['referral_count']}")
    if p["builder"]:
        lines.append("💻 App builder: unlocked")
    return "\n".join(lines)


def plans_text() -> str:
    out = ["⭐ *Fundo AI plans*", ""]
    for name, p in PLANS.items():
        c, cp = p["chat"]
        i, ip = p["image"]
        d = "/day" if cp == "d" else "/mo"
        di = "/day" if ip == "d" else "/mo"
        price = "Free" if not p["price"] else f"${p['price']}/mo"
        out.append(f"*{name}* — {price}")
        out.append(f"  💬 {_fmt(c)}{d} · 🖼️ {_fmt(i)}{di} · 📄 {_fmt(p['pdf'][0])}{'/day' if p['pdf'][1] == 'd' else '/mo'} · 🎓 {_fmt(p['mock'][0])} mocks"
                   + (" · 💻 App builder" if p["builder"] else ""))
        out.append("")
    return "\n".join(out).strip()


PERKS = {"STARTER": "2,000 chats a month, 200 images, 3 project PDFs and 10 mock exams", "BASIC": "9,000 chats, 600 images, 10 project PDFs and 20 mock exams a month",
         "PRO": "30,000 chats, 1,500 images, 50 PDFs, 50 mock exams, live app previews and web browsing", "PREMIUM": "everything unlimited"}


def upsell_text(u: dict, after: str = "") -> str | None:
    """Short, honest 'what you'd get' nudge for FREE students (None for paid plans). Rate-limited to once per 30 minutes."""
    if u["plan"] != "FREE" or now() - (u["last_reengage"] or 0) < 1800:
        return None
    store.update(u["phone"], last_reengage=now())
    pick = "STARTER" if after in ("pdf", "mock") else "BASIC"
    return (f"💎 *Want more of this?* {pick} (${PLANS[pick]['price']}/month) gives {PERKS[pick]}. "
            "PRO ($10) adds live app previews and browsing. Free students get 25 chats, 3 images and 1 PDF a day.")


def low_usage_warning(phone: str) -> str | None:
    """On FREE, warn once a day when 5 chats or fewer are left."""
    u = refresh(phone)
    if u["plan"] != "FREE" or is_owner(phone) or unlimited_for_all():
        return None
    left = remaining(u, "chat")
    usage = u["usage"]
    if 0 < left <= 5 and not usage["d"].get("warned"):
        usage["d"]["warned"] = 1
        store.update(phone, usage=usage)
        return f"⚠️ Only *{int(left)} chats* left today on the FREE plan. STARTER ($1) gives you 2,000 a month."
    return None
