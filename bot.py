"""Fundo AI on WhatsApp (built on the Tela agent) (official Cloud API): Meta webhook -> ordered per-chat handling -> agent -> WhatsApp messages.

Run:  python bot.py                                   (dev server)
      gunicorn -w 1 --threads 32 -b 0.0.0.0:$PORT "bot:create_app()"   (production: ONE worker, state lives in this process)

What differs from Telegram (see README): no message editing/deleting (progress is sparse new messages + the typing
indicator), no slash-command menu (a tap-able list instead), replies only inside 24 h of the user's last message
(otherwise a template message or a queue), and the user is identified by phone number (or a BSUID).
"""
import atexit
import os
import contextlib
import json
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import wa
import wa_state
from agent import access, ask, browser, clitools, scheduler, shellsession, uploads
from agent.core import agent as run_agent
from commands import basic
from fundo import flows, plans
from commands.gemini import gemini
from context import current_chat_id
from settings import (ALLOWED_NUMBERS, PORT, ROOT, WA_ACCESS_TOKEN, WA_ALLOW_UNSIGNED, WA_APP_SECRET, WA_PHONE_NUMBER_ID, WA_REMINDER_LANG,
                      WA_REMINDER_TEMPLATE, WA_STALE_SECONDS, WA_VERIFY_TOKEN, env, norm_id)
from wa_format import split_text, to_whatsapp
from wa_webhook import MEDIA_KINDS, Inbound, create_app as create_webhook_app

with open(ROOT / "config.json", "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

QUOTE_AFTER = 25.0     # a reply that took longer than this quotes the question it answers
MAX_QUEUED = 20        # messages waiting behind a running turn, per chat

MENU_ROWS = [
    ("cmd:help", "Help", "What I can do"), ("cmd:stop", "Stop", "Interrupt what I'm doing"), ("cmd:plan", "Plan", "My current checklist"),
    ("cmd:projects", "Projects", "Things I've built for you"), ("cmd:ps", "Servers", "Running apps and links"),
    ("cmd:tasks", "Tasks", "Reminders and schedules"), ("cmd:notes", "Notes", "What I remember here"),
    ("cmd:tools", "Tools", "My tools"), ("cmd:skills", "Skills", "My skills"), ("cmd:reset", "Reset chat", "Forget this conversation"),
]


class Status:
    """Progress for a long turn. WhatsApp cannot edit or delete messages, so instead of one live message this sends a few,
    sparse ones: nothing for the first FIRST_DELAY seconds (quick answers stay quiet), then a message when the plan changes
    (at most every MIN_GAP s) or a heartbeat every HEARTBEAT s, at most MAX_MESSAGES per turn. The typing indicator does the rest."""

    FIRST_DELAY = 15.0
    MIN_GAP = 45.0
    HEARTBEAT = 120.0
    MAX_MESSAGES = 6
    TICK = 1.0

    def __init__(self, send):
        self.send, self.plan, self.line, self.dirty = send, "", "", False
        self.t0, self.last, self.count, self.closed = time.monotonic(), None, 0, False
        self.lock = threading.Lock()
        threading.Thread(target=self._ticker, daemon=True).start()

    def __call__(self, text):
        self.line = text

    def set_plan(self, text):
        if text != self.plan:
            self.plan, self.dirty = text, True

    def _ticker(self):
        while not self.closed:
            time.sleep(self.TICK)
            self._maybe()

    def _render(self, now):
        secs = int(now - self.t0)
        return "\n\n".join(p for p in ("⏳ Working on it", self.plan, "\n".join(x for x in (self.line, f"⏱ {secs // 60}:{secs % 60:02d}") if x)) if p)[:3500]

    def _maybe(self):
        now = time.monotonic()
        with self.lock:                                   # held while sending, so clear() can wait for an in-flight message
            if self.closed or self.count >= self.MAX_MESSAGES or not (self.line or self.plan) or now - self.t0 < self.FIRST_DELAY:
                return
            since = None if self.last is None else now - self.last
            if since is not None and not ((self.dirty and since >= self.MIN_GAP) or since >= self.HEARTBEAT):
                return
            self.last, self.count, self.dirty = now, self.count + 1, False
            try:
                self.send(self._render(now))
            except Exception as e:
                print(f"[status] send failed: {e!r}")

    def clear(self):
        with self.lock:
            self.closed = True


@contextlib.contextmanager
def typing(client, message_id):
    """Shows 'typing…' while we work. WhatsApp keeps it up for 25 s at most, so it is renewed; sending any message clears it."""
    if not message_id:
        yield
        return
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                client.mark_read(message_id, typing=True)
            except Exception:
                pass
            stop.wait(20)

    threading.Thread(target=loop, daemon=True).start()
    try:
        yield
    finally:
        stop.set()


class Lanes:
    """One FIFO lane per chat: a person's messages are handled strictly in order, different people run in parallel.
    `now` is a separate small pool for things that must not wait behind a running turn (stop, button taps)."""

    def __init__(self, workers: int = 32):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="wa-chat")
        self.fast = ThreadPoolExecutor(max_workers=8, thread_name_prefix="wa-now")
        self.q: dict[str, deque] = {}
        self.lock = threading.Lock()

    def submit(self, chat, fn) -> bool:
        with self.lock:
            dq = self.q.get(chat)
            if dq is not None:
                if len(dq) >= MAX_QUEUED:
                    return False
                dq.append(fn)
                return True
            self.q[chat] = deque([fn])
        self.pool.submit(self._drain, chat)
        return True

    def _drain(self, chat):
        while True:
            with self.lock:
                dq = self.q[chat]
                if not dq:
                    del self.q[chat]
                    return
                fn = dq.popleft()
            self._safe(fn)

    @staticmethod
    def _safe(fn):
        try:
            fn()
        except Exception as e:
            print(f"[lane] task failed: {e!r}")

    def now(self, fn):
        self.fast.submit(self._safe, fn)


class WhatsAppBot:
    def __init__(self, client=None):
        self.wa = client or wa.get_client()
        self.lanes = Lanes()
        self._notified: dict[str, float] = {}
        self.commands = {
            "help": basic.help_cmd, "reset": basic.reset, "tools": basic.tools_cmd, "skills": basic.skills_cmd, "plan": basic.plan_cmd,
            "projects": basic.projects_cmd, "ps": basic.ps_cmd, "tasks": basic.tasks_cmd, "stop": basic.stop_cmd,
            "notes": basic.notes_cmd, "mode": basic.mode_cmd, "id": basic.id_cmd,
        }
        self.special = {"menu", "start", "agent", "gemini"}

    # ---- who is talking --------------------------------------------------------------------------------------------
    @staticmethod
    def identify(m: Inbound) -> bool:
        """One stable id per person: the phone number when Meta sends it, else the BSUID (mapped to the number once both were seen)."""
        if m.phone:
            m.chat_id = norm_id(m.phone)
            if m.bsuid:
                wa_state.set_alias(m.bsuid, m.chat_id)
        elif m.bsuid:
            m.chat_id = wa_state.resolve(m.bsuid)
        return bool(m.chat_id)

    def denied(self, m: Inbound) -> bool:
        ok = not ALLOWED_NUMBERS or m.chat_id in ALLOWED_NUMBERS or (m.bsuid or "") in ALLOWED_NUMBERS
        if CONFIG.get("admin_only") and not access.is_owner(m.chat_id):
            ok = False
        if ok:
            return False
        return not ALLOWED_GROUPS or str(message.chat.id) in ALLOWED_GROUPS

    def addressed(self, message, text: str | None) -> tuple[bool, str]:
        """Private chats: always. Groups: mention/all, or owner-only when GROUP_MODE=owner."""
        text = text or ""
        if not self.is_group(message):
            return True, text
        if not self.group_allowed(message):
            return False, text
        if GROUP_MODE == "owner":
            # groups: reply ONLY to the owner's messages, ignore everyone else
            uid = getattr(getattr(message, "from_user", None), "id", None)
            if uid is not None and access.is_owner(uid):
                return True, text
            return False, text
        if GROUP_MODE == "all":
            return True, text
        if self._mention and self._mention.search(text):
            return True, self._mention.sub("", text).strip() or "(mentioned you)"
        rt = getattr(message, "reply_to_message", None)
        if rt is not None and getattr(rt, "from_user", None) is not None and rt.from_user.id == self.bot_id:
            return True, text
        return False, text

    def command_is_for_me(self, message) -> bool:
        head = (message.text or "").split()[0] if message.text else ""
        if "@" in head and self.username:
            return head.split("@", 1)[1].lower() == self.username
        return True

    # ---- sending ---------------------------------------------------------------------------------------------------
    def reply(self, chat_id, text: str, quote: str | None = None) -> None:
        chunks = split_text(to_whatsapp(text or ""))
        for i, chunk in enumerate(chunks):
            try:
                self.wa.send_text(chat_id, chunk, reply_to=quote if i == 0 else None)
            except wa.WAError as e:
                if e.window_closed:                                           # more than 24 h since they wrote: hold the rest
                    for rest in chunks[i:]:
                        self.hold(chat_id, rest)
                    return
                if quote and i == 0:                                          # e.g. the quoted message no longer exists
                    self.wa.send_text(chat_id, chunk)
                else:
                    raise

    def hold(self, chat_id, text: str) -> None:
        """Outside the 24 h window only an approved template may be sent: queue the message and (if configured) nudge the person with
        a template; the queued messages are delivered as soon as they reply."""
        n = wa_state.queue(chat_id, text)
        if n == 1 and WA_REMINDER_TEMPLATE:
            preview = " ".join(text.split())[:150]
            try:
                self.wa.send_template(chat_id, WA_REMINDER_TEMPLATE, WA_REMINDER_LANG, [f"{preview} (reply to read the rest)" if len(text) > 150 else preview])
            except Exception as e:
                print(f"[wa] template nudge failed: {e!r}")

    def deliver(self, chat_id, text: str) -> None:
        """Proactive messages (reminders, scheduled-task results)."""
        if wa_state.window_open(chat_id):
            self.reply(chat_id, text)
        else:
            self.hold(chat_id, text)

    def send_menu(self, chat_id) -> None:
        flows.send_menu(self, chat_id)

    def send_start(self, m: Inbound) -> None:
        self.wa.send_buttons(m.chat_id, basic.start(m), [("cmd:menu", "Menu"), ("cmd:help", "Help")])

    # ---- incoming --------------------------------------------------------------------------------------------------
    def on_message(self, m: Inbound) -> None:
        """Called by the webhook, must return fast: everything slow is handed to a lane."""
        if not m.id or not wa_state.first_seen(m.id):                          # Meta redelivers until it gets a 200
            return
        if not self.identify(m):
            return
        if WA_STALE_SECONDS and m.timestamp and time.time() - m.timestamp > WA_STALE_SECONDS:
            return                                                             # redelivered after downtime: don't replay old requests
        if self.denied(m):
            return
        wa_state.touch(m.chat_id, m.name)
        if m.media:
            wa_state.save_media(m.id, m.chat_id, m.media)
        pending = wa_state.drain(m.chat_id)                                    # window just reopened: deliver what was held
        if pending:
            self.lanes.now(lambda: [self.reply(m.chat_id, t) for t in pending])

        chat = m.chat_id
        if m.type in ("reaction", "system", "ephemeral", "request_welcome"):
            return
        if m.type not in ("text", "interactive") and m.type not in MEDIA_KINDS:
            self.lanes.now(lambda: self.reply(chat, "I can't read that kind of message yet. Send text, a photo, a document, a voice note or a video."))
            return
        if m.type == "interactive":
            bid = m.button_id or ""
            if bid.startswith("ask:"):
                self.lanes.now(lambda: self.on_ask_tap(m, bid))
                return
            m.type, m.text = "text", ("/" + bid[4:] if bid.startswith("cmd:") else "/fd " + bid[3:] if bid.startswith("fd:") else m.text)
        text = (m.text or "").strip()
        if m.type == "text":
            if ask.answer_text(chat, text):                                    # typed answer to a pending ask_user question
                return
            if text.lower() in ("/stop", "stop"):                              # must not wait behind the turn it is stopping
                self.lanes.now(lambda: self.run_command(m, "stop"))
                return
        if not self.lanes.submit(chat, lambda: self.process(m)):
            self.lanes.now(lambda: self.reply(chat, "I have a lot waiting already. Give me a moment, or send *stop*."))

    def on_ask_tap(self, m: Inbound, button_id: str) -> None:
        r = ask.handle_reply(m.chat_id, m.user_id, button_id)
        if r == "expired":
            self.reply(m.chat_id, "That question has expired.")
        elif r == "not_asker":
            self.reply(m.chat_id, "Only the person I asked can answer that.")

    def on_failure(self, st: dict) -> None:
        err = (st.get("errors") or [{}])[0]
        print(f"[wa] delivery failed: {err.get('code')} {err.get('title') or err.get('message')}")

    def process(self, m: Inbound) -> None:
        if m.media:
            return self.on_media(m)
        text = (m.text or "").strip()
        if flows.handle(self, m, text):                   # Fundo: onboarding, menu, study tools, plans, admin
            return
        if text.lower() in ("menu", "help"):
            text = "/" + text.lower()
        if text.startswith("/"):
            cmd, _, arg = text[1:].partition(" ")
            cmd = cmd.lower()
            if cmd in self.commands or cmd in self.special:
                return self.run_command(m, cmd, arg.strip())
        self.on_text(m, text)

    def run_command(self, m: Inbound, cmd: str, arg: str = "") -> None:
        chat = m.chat_id
        if cmd == "menu":
            return self.send_menu(chat)
        if cmd == "start":
            return self.send_start(m)
        if cmd == "agent":
            return self.run_agent_turn(m, arg, route=False) if arg else self.reply(chat, "Usage: /agent <what you want me to do>")
        if cmd == "gemini":
            tok = current_chat_id.set(chat)
            try:
                with typing(self.wa, m.id):
                    return self.reply(chat, gemini(m, arg))
            except Exception as e:
                print(f"GEMINI ERROR: {e!r}")
                return self.reply(chat, "Gemini request failed.")
            finally:
                current_chat_id.reset(tok)
        self.reply(chat, self.commands[cmd](m))

    def ingest(self, m: Inbound, media: dict) -> str | None:
        tok = current_chat_id.set(m.chat_id)
        try:
            with typing(self.wa, m.id):
                return uploads.ingest(media)
        finally:
            current_chat_id.reset(tok)

    def on_media(self, m: Inbound) -> None:
        if flows.needs_welcome(m.chat_id):
            return flows.welcome(self, m, "")
        if flows.handle_media(self, m):
            return
        block = self.ingest(m, m.media)
        if block:
            self.run_agent_turn(m, block)

    def on_text(self, m: Inbound, text: str) -> None:
        if m.reply_to:                                    # replying to an earlier photo/file: bring that file into this turn
            media = wa_state.get_media(m.reply_to, m.chat_id)
            block = self.ingest(m, media) if media else None
            if block:
                text = f"{block}\n\nUser message: {text}"
        self.run_agent_turn(m, text)

    def run_agent_turn(self, m: Inbound, text: str, route: bool = True) -> None:
        chat, t0 = m.chat_id, time.monotonic()

        def say(t):                                       # a status message must never fail the turn
            try:
                self.wa.send_text(chat, t, preview_url=False)
            except Exception as e:
                print(f"[status] {e!r}")

        ok, limit_msg = plans.check(chat, "chat")
        if not ok:
            return flows.limit_reply(self, chat, limit_msg)
        status = Status(say)
        tok = current_chat_id.set(chat)
        try:
            with typing(self.wa, m.id):
                answer = run_agent(text, chat, m.name, on_event=status, route=route, user_id=m.user_id)
            status.clear()
            plans.consume(chat, "chat")
            flows.after_chat(self, chat)
            self.reply(chat, answer, quote=m.id if time.monotonic() - t0 > QUOTE_AFTER else None)
        except Exception as e:
            print(f"AGENT TURN ERROR: {e!r}")
            status.clear()
            try:
                self.wa.send_text(chat, "Something went wrong on my side. Please try again.")   # details stay in the log
            except Exception:
                pass
        finally:
            current_chat_id.reset(tok)

    def run_task(self, chat_id, text: str) -> str:
        token = current_chat_id.set(chat_id)
        try:
            return run_agent(text, chat_id, None, route=False)    # scheduled tasks always run sandboxed (no user_id)
        finally:
            current_chat_id.reset(token)


def _check_tools():
    try:
        clitools.ensure(auto_install=env("AUTO_SETUP_TOOLS", "1") == "1")
        print(clitools.report())
    except Exception as e:
        print(f"[tools] check failed: {e}")


_CURRENT: dict = {}


def current_bot():
    return _CURRENT["bot"]


def create_app():
    """Builds the Flask app Meta calls (and starts the scheduler). Importing this module starts nothing."""
    missing = [n for n, v in (("WA_ACCESS_TOKEN", WA_ACCESS_TOKEN), ("WA_PHONE_NUMBER_ID", WA_PHONE_NUMBER_ID),
                              ("WA_VERIFY_TOKEN", WA_VERIFY_TOKEN)) if not v]
    if not WA_APP_SECRET and not WA_ALLOW_UNSIGNED:
        missing.append("WA_APP_SECRET")
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing) + " (see README: WhatsApp setup)")
    print("BOT INITIALISED...")
    atexit.register(shellsession.shutdown_all)
    atexit.register(browser.shutdown_all)
    threading.Thread(target=_check_tools, daemon=True).start()    # don't delay startup
    wa_state.purge()
    bot = WhatsAppBot()
    _CURRENT["bot"] = bot
    try:
        print(f"[wa] connected as {bot.wa.whoami()}")
    except Exception as e:
        print(f"[wa] could not read the phone number ({e!r}); check WA_ACCESS_TOKEN and WA_PHONE_NUMBER_ID")
    scheduler.start(bot.deliver, bot.run_task)
    app = create_webhook_app(bot.on_message, verify_token=WA_VERIFY_TOKEN, app_secret=WA_APP_SECRET, phone_number_id=WA_PHONE_NUMBER_ID,
                             allow_unsigned=WA_ALLOW_UNSIGNED, on_failure=bot.on_failure,
                             health_root=os.getenv("FUNDO_WEB", "1") == "0")
    if os.getenv("FUNDO_WEB", "1") != "0":            # the Fundo AI website lives in the same service (same database, same plans)
        from web.app import mount
        mount(app)
    app.bot = bot
    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=PORT, threaded=True)
