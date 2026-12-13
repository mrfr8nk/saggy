"""The webhook half of the WhatsApp Cloud API: signature check, payload parsing, and the small Flask app Meta calls.

Meta calls GET /webhook once to verify it (hub.challenge) and then POST /webhook for every incoming message / status.
Every POST is signed with the app secret (X-Hub-Signature-256); unsigned or wrongly signed calls are rejected, because
anything that reaches the agent can run code in the sandbox.
"""
import hashlib
import hmac
import json
from dataclasses import dataclass, field
from types import SimpleNamespace

MEDIA_KINDS = ("image", "audio", "video", "document", "sticker")


@dataclass
class Inbound:
    id: str
    type: str                                 # text | image | audio | video | document | sticker | interactive | location | ... | unsupported
    phone: str | None = None                  # absent when the person uses a WhatsApp username and we have no number for them
    bsuid: str | None = None                  # business-scoped user id (stable per person per business)
    name: str = "User"
    username: str | None = None
    text: str | None = None
    caption: str | None = None
    media: dict | None = None                 # {kind, id, mime, filename, caption, voice}
    reply_to: str | None = None               # id of the message this one quotes
    button_id: str | None = None              # id of a tapped reply button / list row
    timestamp: int = 0
    chat_id: str = ""                         # set by the bot once it has resolved phone / bsuid to one identity
    extra: dict = field(default_factory=dict)

    # The slash-command handlers were written against Telegram's message object; these keep them unchanged.
    @property
    def user_id(self) -> str:
        return self.chat_id

    @property
    def chat(self):
        return SimpleNamespace(id=self.chat_id, type="private", title=None)

    @property
    def from_user(self):
        return SimpleNamespace(id=self.chat_id, first_name=self.name, username=self.username)


def verify_signature(raw: bytes, header: str | None, secret: str) -> bool:
    if not header or not header.startswith("sha256=") or not secret:
        return False
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[len("sha256="):])


def _location_text(loc: dict) -> str:
    bits = [f"{loc.get('latitude')}, {loc.get('longitude')}"] + [loc[k] for k in ("name", "address") if loc.get(k)]
    return "[User shared a location: " + " | ".join(str(b) for b in bits) + "]"


def _contacts_text(items: list) -> str:
    out = []
    for c in items or []:
        name = (c.get("name") or {}).get("formatted_name") or "contact"
        phones = ", ".join(p.get("phone", "") for p in c.get("phones") or [] if p.get("phone"))
        out.append(f"{name}{' (' + phones + ')' if phones else ''}")
    return "[User shared contact(s): " + "; ".join(out) + "]"


def parse(payload: dict, phone_number_id: str | None = None) -> tuple[list[Inbound], list[dict]]:
    """-> (incoming messages, failed-delivery statuses). Ignores payloads meant for other phone numbers of the same app."""
    msgs, failures = [], []
    if payload.get("object") != "whatsapp_business_account":
        return msgs, failures
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            if change.get("field") != "messages":
                continue
            v = change.get("value") or {}
            if phone_number_id and (v.get("metadata") or {}).get("phone_number_id") not in (None, phone_number_id):
                continue
            contacts = v.get("contacts") or []
            for st in v.get("statuses") or []:
                if st.get("status") == "failed":
                    failures.append(st)
            for m in v.get("messages") or []:
                msgs.append(_message(m, contacts))
    return msgs, failures


def _message(m: dict, contacts: list) -> Inbound:
    phone, bsuid = m.get("from"), m.get("from_user_id")
    who = next((c for c in contacts if (phone and c.get("wa_id") == phone) or (bsuid and c.get("user_id") == bsuid)), contacts[0] if len(contacts) == 1 else {})
    profile = who.get("profile") or {}
    t = m.get("type") or "unsupported"
    out = Inbound(id=m.get("id", ""), type=t, phone=phone, bsuid=bsuid, name=profile.get("name") or profile.get("username") or "User",
                  username=profile.get("username"), timestamp=int(m.get("timestamp") or 0),
                  reply_to=(m.get("context") or {}).get("id"))
    if t == "text":
        out.text = (m.get("text") or {}).get("body", "")
    elif t in MEDIA_KINDS:
        o = m.get(t) or {}
        out.media = {"kind": "voice" if t == "audio" and o.get("voice") else t, "id": o.get("id"), "mime": (o.get("mime_type") or "").split(";")[0].strip(),
                     "filename": o.get("filename"), "caption": o.get("caption")}
        out.caption = o.get("caption")
    elif t == "interactive":
        i = m.get("interactive") or {}
        r = i.get("button_reply") or i.get("list_reply") or {}
        out.button_id, out.text = r.get("id"), r.get("title")
    elif t == "button":                                    # tap on a template's quick-reply button
        b = m.get("button") or {}
        out.text, out.button_id = b.get("text") or b.get("payload"), None
        out.type = "text"
    elif t == "location":
        out.text, out.type = _location_text(m.get("location") or {}), "text"
    elif t == "contacts":
        out.text, out.type = _contacts_text(m.get("contacts")), "text"
    return out


def create_app(on_message, *, verify_token: str, app_secret: str, phone_number_id: str | None = None, allow_unsigned: bool = False,
               on_failure=None, health_root=True):
    from flask import Flask, request

    app = Flask(__name__)

    if health_root:                    # when the website is mounted it owns "/"; the health check is then /healthz
        @app.get("/")
        def health():
            return "ok"

    @app.get("/webhook")
    def verify():
        ok = request.args.get("hub.mode") == "subscribe" and hmac.compare_digest(
            (request.args.get("hub.verify_token") or "").encode(), (verify_token or "\0").encode())
        return (request.args.get("hub.challenge", ""), 200, {"Content-Type": "text/plain"}) if ok else ("forbidden", 403)

    @app.post("/webhook")
    def receive():
        raw = request.get_data()
        if not (allow_unsigned or verify_signature(raw, request.headers.get("X-Hub-Signature-256"), app_secret)):
            return "bad signature", 403
        try:
            msgs, failures = parse(json.loads(raw or b"{}"), phone_number_id)
        except (ValueError, AttributeError):
            return "bad request", 400
        for st in failures:
            if on_failure:
                on_failure(st)
        for m in msgs:
            try:
                on_message(m)
            except Exception as e:           # never make Meta retry the whole batch because one message failed
                print(f"[webhook] message {m.id} failed: {e!r}")
        return "ok", 200

    return app
