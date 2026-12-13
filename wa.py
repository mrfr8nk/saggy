"""WhatsApp Cloud API client (Meta Graph API). One shared instance so tools never need to import bot.py.

What it covers: text, image/audio/video/document (by upload or link), reply buttons, list messages, templates, reactions,
read receipts + the typing indicator, and media download. Every send to one person is serialised and spaced by WA_MIN_GAP
(WhatsApp rate-limits bursts to a single recipient), and transient failures (HTTP 429/5xx, rate-limit codes) are retried.

Recipients: a chat id made only of digits is a phone number (`to`); anything else (e.g. 'US.1349...') is a business-scoped
user id (BSUID, `recipient`), which Meta sends instead of the phone number for people who enabled a WhatsApp username.
"""
import mimetypes
import re
import threading
import time
from pathlib import Path

import requests

import settings

TEXT_LIMIT = 4096
CAPTION_LIMIT = 1024
BUTTON_TITLE = 20
ROW_TITLE = 24
ROW_DESC = 72
BODY_LIMIT = 1024

ERR_WINDOW_CLOSED = 131047     # free-form message outside the 24 h customer-service window
ERR_PAIR_RATE = 131056         # too many messages to the same recipient too quickly
RETRY_CODES = {ERR_PAIR_RATE, 130429, 80007, 4, 2, 1}   # rate limits / transient server errors


class WAError(Exception):
    def __init__(self, message: str, code: int | None = None, status: int | None = None):
        super().__init__(message)
        self.code, self.status = code, status

    @property
    def window_closed(self) -> bool:
        return self.code == ERR_WINDOW_CLOSED


def is_phone(chat_id) -> bool:
    return bool(re.fullmatch(r"\d{5,16}", str(chat_id)))


def recipient(chat_id) -> dict:
    return {"to": str(chat_id)} if is_phone(chat_id) else {"recipient": str(chat_id)}


class WhatsApp:
    def __init__(self, token: str, phone_number_id: str, version: str = "v23.0", base: str = "https://graph.facebook.com",
                 min_gap: float = 0.8, session=None, sleep=time.sleep):
        self.token, self.phone_id, self.version = token, phone_number_id, version
        self.base = base.rstrip("/")
        self.min_gap, self.session, self._sleep = min_gap, session or requests.Session(), sleep
        self._pace: dict[str, list] = {}          # recipient -> [lock, time of last send]
        self._pace_lock = threading.Lock()

    # ---- plumbing ------------------------------------------------------------------------------------------------
    def _url(self, path: str) -> str:
        return f"{self.base}/{self.version}/{path.lstrip('/')}"

    def _request(self, method: str, url: str, retries: int = 3, **kw):
        headers = {"Authorization": f"Bearer {self.token}", **kw.pop("headers", {})}
        timeout = kw.pop("timeout", 60)
        delay, last = 1.0, None
        for attempt in range(retries + 1):
            try:
                r = self.session.request(method, url, headers=headers, timeout=timeout, **kw)
            except (requests.ConnectionError, requests.Timeout) as e:
                last = WAError(f"network error: {e}")
                if attempt == retries:
                    raise last
                self._sleep(delay)
                delay *= 2
                continue
            if r.status_code < 400:
                return r
            err = self._error(r)
            last = err
            transient = r.status_code in (429, 500, 502, 503, 504) or err.code in RETRY_CODES
            if not transient or attempt == retries:
                raise err
            self._sleep(delay)
            delay *= 2
        raise last or WAError("request failed")

    @staticmethod
    def _error(r) -> WAError:
        try:
            e = r.json().get("error", {})
        except Exception:
            e = {}
        detail = (e.get("error_data") or {}).get("details") or e.get("error_user_msg") or ""
        msg = f"{e.get('message') or (getattr(r, 'text', '') or '')[:200]} {detail}".strip()
        return WAError(f"WhatsApp API {r.status_code}: {msg}", code=e.get("code"), status=r.status_code)

    def _gate(self, chat_id):
        with self._pace_lock:
            slot = self._pace.setdefault(str(chat_id), [threading.Lock(), 0.0])
        return slot

    def _send(self, chat_id, payload: dict, reply_to: str | None = None) -> str:
        body = {"messaging_product": "whatsapp", "recipient_type": "individual", **recipient(chat_id), **payload}
        if reply_to:
            body["context"] = {"message_id": reply_to}
        slot = self._gate(chat_id)
        with slot[0]:                                # keeps the order of messages to one person and spaces them out
            wait = self.min_gap - (time.monotonic() - slot[1])
            if wait > 0:
                self._sleep(wait)
            try:
                r = self._request("POST", self._url(f"{self.phone_id}/messages"), json=body)
            finally:
                slot[1] = time.monotonic()
        try:
            return r.json()["messages"][0]["id"]
        except Exception:
            return ""

    # ---- messages ------------------------------------------------------------------------------------------------
    def send_text(self, chat_id, text: str, reply_to: str | None = None, preview_url: bool = True) -> str:
        return self._send(chat_id, {"type": "text", "text": {"body": text[:TEXT_LIMIT], "preview_url": preview_url}}, reply_to)

    def send_media(self, chat_id, kind: str, *, media_id: str | None = None, link: str | None = None, caption: str | None = None,
                   filename: str | None = None, reply_to: str | None = None) -> str:
        if kind not in ("image", "video", "audio", "document", "sticker"):
            raise ValueError(f"unsupported media kind: {kind}")
        obj: dict = {"id": media_id} if media_id else {"link": link}
        if caption and kind in ("image", "video", "document"):
            obj["caption"] = caption[:CAPTION_LIMIT]
        if filename and kind == "document":
            obj["filename"] = filename
        return self._send(chat_id, {"type": kind, kind: obj}, reply_to)

    def send_buttons(self, chat_id, body: str, buttons: list[tuple[str, str]], reply_to: str | None = None) -> str:
        """Up to 3 quick-reply buttons: [(id, title), ...]. A tap arrives as an interactive button_reply with that id."""
        rows = [{"type": "reply", "reply": {"id": i[:256], "title": t[:BUTTON_TITLE]}} for i, t in buttons[:3]]
        return self._send(chat_id, {"type": "interactive", "interactive": {
            "type": "button", "body": {"text": body[:BODY_LIMIT]}, "action": {"buttons": rows}}}, reply_to)

    def send_list(self, chat_id, body: str, button: str, rows: list[tuple], title: str | None = None, reply_to: str | None = None) -> str:
        """A pop-up list of up to 10 rows: [(id, title, description?), ...]. A pick arrives as an interactive list_reply."""
        out = []
        for r in rows[:10]:
            row = {"id": r[0][:200], "title": r[1][:ROW_TITLE]}
            if len(r) > 2 and r[2]:
                row["description"] = r[2][:ROW_DESC]
            out.append(row)
        section: dict = {"rows": out}
        if title:
            section["title"] = title[:24]
        return self._send(chat_id, {"type": "interactive", "interactive": {
            "type": "list", "body": {"text": body[:BODY_LIMIT]}, "action": {"button": button[:BUTTON_TITLE], "sections": [section]}}}, reply_to)

    def send_template(self, chat_id, name: str, lang: str, params: list[str] | None = None) -> str:
        """Template messages are the only thing WhatsApp lets you send after the 24 h window has closed."""
        tpl: dict = {"name": name, "language": {"code": lang}}
        if params:
            tpl["components"] = [{"type": "body", "parameters": [{"type": "text", "text": clean_param(p)} for p in params]}]
        return self._send(chat_id, {"type": "template", "template": tpl})

    def react(self, chat_id, message_id: str, emoji: str) -> str:
        return self._send(chat_id, {"type": "reaction", "reaction": {"message_id": message_id, "emoji": emoji}})

    def mark_read(self, message_id: str, typing: bool = False) -> None:
        """Blue ticks for an incoming message; with typing=True also shows 'typing…' for up to 25 s (or until we reply)."""
        body: dict = {"messaging_product": "whatsapp", "status": "read", "message_id": message_id}
        if typing:
            body["typing_indicator"] = {"type": "text"}
        self._request("POST", self._url(f"{self.phone_id}/messages"), json=body, retries=1)

    # ---- media ---------------------------------------------------------------------------------------------------
    def upload_media(self, path: Path, mime: str | None = None) -> str:
        mime = mime or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        with open(path, "rb") as f:
            r = self._request("POST", self._url(f"{self.phone_id}/media"), data={"messaging_product": "whatsapp", "type": mime},
                              files={"file": (path.name, f, mime)})
        return r.json()["id"]

    def media_info(self, media_id: str) -> dict:
        return self._request("GET", self._url(media_id)).json()

    def download_media(self, media_id: str, max_bytes: int) -> tuple[bytes, str]:
        """-> (data, mime). Raises WAError if the file is bigger than max_bytes (checked before and while downloading)."""
        info = self.media_info(media_id)
        size = int(info.get("file_size") or 0)
        if size and size > max_bytes:
            raise WAError(f"file is {size // 1024 // 1024} MB, over the {max_bytes // 1024 // 1024} MB limit", code=-1)
        url = info.get("url") or ""
        if not url.startswith("https://"):
            raise WAError("media URL missing or not https")
        r = self._request("GET", url, stream=True)
        data, got = bytearray(), 0
        for chunk in r.iter_content(65536):
            got += len(chunk)
            if got > max_bytes:
                raise WAError(f"file is over the {max_bytes // 1024 // 1024} MB limit", code=-1)
            data += chunk
        return bytes(data), (info.get("mime_type") or "").split(";")[0].strip()

    def whoami(self) -> dict:
        return self._request("GET", self._url(f"{self.phone_id}?fields=display_phone_number,verified_name"), retries=0).json()


def clean_param(text: str) -> str:
    """Template variables may not contain newlines, tabs or runs of 4+ spaces, and are capped at 1024 chars."""
    return re.sub(r"\s{2,}|[\n\t]", " ", str(text)).strip()[:900] or "-"


_client: WhatsApp | None = None
_lock = threading.Lock()


def get_client() -> WhatsApp:
    global _client
    with _lock:
        if _client is None:
            if not settings.WA_ACCESS_TOKEN or not settings.WA_PHONE_NUMBER_ID:
                raise RuntimeError("Missing WA_ACCESS_TOKEN / WA_PHONE_NUMBER_ID (see README: WhatsApp setup)")
            _client = WhatsApp(settings.WA_ACCESS_TOKEN, settings.WA_PHONE_NUMBER_ID, settings.WA_GRAPH_VERSION,
                               settings.WA_API_BASE, settings.WA_MIN_GAP)
        return _client


def set_client(c: WhatsApp | None) -> None:
    """Swap the shared client (tests, or a custom subclass)."""
    global _client
    with _lock:
        _client = c
