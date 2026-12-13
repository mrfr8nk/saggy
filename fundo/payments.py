"""Paynow (EcoCash) checkout through Paynow's REST API. NOT tested against the live Paynow service: verify with a $0.01-style test
transaction in Paynow's test mode before taking real money (see README). Without PAYNOW_ID / PAYNOW_KEY it is simply off."""
import hashlib
import threading
import time
from urllib.parse import parse_qsl

import requests

import settings

from . import plans, store

INIT_URL = "https://www.paynow.co.zw/interface/remotetransaction"
POLL_EVERY, POLL_FOR = 6, 300


def enabled() -> bool:
    return bool(settings.PAYNOW_ID and settings.PAYNOW_KEY)


def sign(values: list[str], key: str | None = None) -> str:
    return hashlib.sha512(("".join(values) + (key or settings.PAYNOW_KEY)).encode("utf-8")).hexdigest().upper()


def _parse(text: str) -> dict:
    return {k.lower(): v for k, v in parse_qsl(text, keep_blank_values=True)}


def _verify(d: dict) -> bool:
    got = d.get("hash", "")
    vals = [v for k, v in parse_qsl_ordered(d) if k != "hash"]
    return bool(got) and got.upper() == sign(vals)


def parse_qsl_ordered(d: dict):
    return list(d.items())


def start(phone: str, plan: str, ecocash: str, email: str = "") -> tuple[bool, str, dict]:
    """Ask Paynow to push an EcoCash prompt to the student's phone. -> (ok, message, payment dict)."""
    if not enabled():
        return False, "Online payments are not set up yet. Ask support for a gift code.", {}
    amount = plans.PLANS[plan]["price"]
    ref = f"FUNDO-{phone}-{int(time.time())}"
    fields = {"id": settings.PAYNOW_ID, "reference": ref, "amount": f"{amount:.2f}", "additionalinfo": f"Fundo AI {plan} plan",
              "returnurl": f"https://{settings.env('FUNDO_SITE', 'fundoai.synapex.co.zw')}/paynow/return",
              "resulturl": f"https://{settings.env('FUNDO_SITE', 'fundoai.synapex.co.zw')}/paynow/result",
              "authemail": email or settings.PAYNOW_AUTH_EMAIL or "payments@fundo.ai", "phone": ecocash, "method": "ecocash", "status": "Message"}
    fields["hash"] = sign(list(fields.values()))
    try:
        r = requests.post(INIT_URL, data=fields, timeout=30)
        d = _parse(r.text)
    except requests.RequestException as e:
        return False, f"Could not reach Paynow ({type(e).__name__}). Try again shortly.", {}
    if d.get("status", "").lower() != "ok":
        return False, f"Paynow refused the payment: {d.get('error') or d.get('status') or 'unknown error'}.", {}
    pid = store.add_payment(phone, ref, plan, amount, "ecocash", d.get("pollurl", ""))
    return True, "ok", {"id": pid, "poll_url": d.get("pollurl", ""), "instructions": d.get("instructions", "")}


def poll_once(poll_url: str) -> str:
    try:
        d = _parse(requests.post(poll_url, timeout=20).text)
    except requests.RequestException:
        return "error"
    return d.get("status", "error").lower()


def watch(pid: int, phone: str, plan: str, poll_url: str, notify) -> None:
    """Background: poll Paynow until paid/failed, then activate the plan and tell the student."""
    def run():
        end = time.time() + POLL_FOR
        while time.time() < end:
            time.sleep(POLL_EVERY)
            st = poll_once(poll_url)
            if st in ("paid", "awaiting delivery", "delivered"):
                store.set_payment(pid, "paid")
                u = plans.activate(phone, plan)
                notify(phone, f"✅ *Payment received!* You are now on *{plan}* until {plans.fmt_date(u['plan_expires_at'])}. "
                              f"💳 +{plans.PLAN_CREDITS[plan]:,} credits added. Thank you for supporting {settings.BOT_NAME}! 🔥")
                return
            if st in ("cancelled", "failed", "refunded", "disputed"):
                store.set_payment(pid, st)
                notify(phone, f"❌ The payment was {st}. Nothing was charged. Send *plans* to try again.")
                return
        store.set_payment(pid, "timeout")
        notify(phone, "⌛ I did not see your payment. If you paid, send *support* with your EcoCash reference and we'll activate it.")
    threading.Thread(target=run, daemon=True, name=f"paynow-{pid}").start()
