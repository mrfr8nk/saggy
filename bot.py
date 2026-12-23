import atexit
import contextlib
import json
import re
import threading
import time

import telegramify_markdown

from agent import access, ask, browser, clitools, mcp, scheduler, shellsession, uploads
from agent.core import agent as run_agent
from commands import basic
from commands.gemini import gemini
from context import current_chat_id, current_thread_id
from settings import ALLOWED_GROUPS, GROUP_MODE, ROOT, env
from tg import get_bot

with open(ROOT / "config.json", "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

CHUNK = 3000  # raw characters per Telegram message (MarkdownV2 escaping adds overhead; hard limit is 4096)


def split_text(text: str, size: int = CHUNK) -> list[str]:
    chunks = []
    while len(text) > size:
        cut = max(text.rfind("\n\n", 0, size), text.rfind("\n", 0, size), text.rfind(" ", 0, size))
        cut = cut if cut > size // 2 else size
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text.strip():
        chunks.append(text)
    return chunks


class Status:
    """One live 'working on it' message: the plan checklist, the current step and elapsed time, edited in place and
    deleted at the end. Appears only if the turn is still running after ~2.5 s (quick answers never flash it).
    Edits are throttled (Telegram rate-limits them) and the latest text is always flushed by a timer."""

    MIN_GAP = 1.2
    FIRST_DELAY = 2.5
    TICK = 5.0

    def __init__(self, bot, chat_id, thread_id=None):
        self.bot, self.chat_id, self.msg = bot, chat_id, None
        self.kw = {"message_thread_id": thread_id} if thread_id else {}
        self.plan, self.line, self.last_text, self.last_at = "", "", None, 0.0
        self.lock, self.timer, self.closed = threading.Lock(), None, False
        self.t0 = time.monotonic()
        threading.Thread(target=self._ticker, daemon=True).start()

    def __call__(self, text):
        self.line = text
        self._push()

    def set_plan(self, text):
        self.plan = text
        self._push()

    def _ticker(self):  # keeps the elapsed time moving so a long step never looks frozen
        while not self.closed:
            time.sleep(self.TICK)
            if self.line or self.plan:
                self._push()

    def _render(self):
        secs = int(time.monotonic() - self.t0)
        clock = f"⏱ {secs // 60}:{secs % 60:02d}" if secs >= 5 else ""
        return "\n\n".join(x for x in (self.plan, "\n".join(y for y in (self.line, clock) if y)) if x)[:3900]

    def _push(self):
        with self.lock:
            if self.closed:
                return
            wait = self.MIN_GAP - (time.monotonic() - self.last_at)
            if self.msg is None:
                wait = max(wait, self.FIRST_DELAY - (time.monotonic() - self.t0))
            if wait > 0:
                if self.timer is None:
                    self.timer = threading.Timer(wait, self._flush)
                    self.timer.daemon = True
                    self.timer.start()
                return
        self._flush()

    def _flush(self):
        with self.lock:
            self.timer = None
            text = self._render()
            if self.closed or not text or text == self.last_text:
                return
            self.last_text, self.last_at = text, time.monotonic()
        try:
            if self.msg is None:
                self.msg = self.bot.send_message(self.chat_id, text, **self.kw)
            else:
                self.bot.edit_message_text(text, self.chat_id, self.msg.message_id)
        except Exception:
            pass

    def clear(self):
        with self.lock:
            self.closed = True
            if self.timer:
                self.timer.cancel()
        if self.msg is not None:
            try:
                self.bot.delete_message(self.chat_id, self.msg.message_id)
            except Exception:
                pass


@contextlib.contextmanager
def typing(bot, chat_id, thread_id=None):
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                bot.send_chat_action(chat_id, "typing", **({"message_thread_id": thread_id} if thread_id else {}))
            except Exception:
                pass
            stop.wait(4)

    threading.Thread(target=loop, daemon=True).start()
    try:
        yield
    finally:
        stop.set()


GROUP_TYPES = ("group", "supergroup")
# commands that change things for everyone in a group: group admins or the owner only
ADMIN_COMMANDS = {"reset", "stop"}


class MyBot:
    def __init__(self):
        self.bot = get_bot()
        try:
            me = self.bot.get_me()
            self.username, self.bot_id = (me.username or "").lower(), me.id
        except Exception as e:
            print(f"[bot] get_me failed ({e!r}); group mentions will not be detected")
            self.username, self.bot_id = "", None
        self._mention = re.compile(rf"@{re.escape(self.username)}\b", re.I) if self.username else None
        self.commands = {
            "start": basic.start, "help": basic.help_cmd, "reset": basic.reset,
            "tools": basic.tools_cmd, "skills": basic.skills_cmd, "plan": basic.plan_cmd,
            "projects": basic.projects_cmd, "ps": basic.ps_cmd, "tasks": basic.tasks_cmd, "stop": basic.stop_cmd,
            "notes": basic.notes_cmd, "mode": basic.mode_cmd, "id": basic.id_cmd,
        }
        self.register()

    # ---- helpers -------------------------------------------------------------------
    @staticmethod
    def is_group(message) -> bool:
        return message.chat.type in GROUP_TYPES

    def group_allowed(self, message) -> bool:
        if not self.is_group(message):
            return True
        if GROUP_MODE == "off":
            return False
        return not ALLOWED_GROUPS or str(message.chat.id) in ALLOWED_GROUPS

    def addressed(self, message, text: str | None) -> tuple[bool, str]:
        """Private chats: always. Groups: only when @mentioned, replying to the bot, or GROUP_MODE=all."""
        text = text or ""
        if not self.is_group(message):
            return True, text
        if not self.group_allowed(message):
            return False, text
        if GROUP_MODE == "all":
            return True, text
        if GROUP_MODE == "owner":   # answer only the owner, no @mention needed; everyone else is ignored
            u = getattr(message, "from_user", None)
            return (u is not None and access.is_owner(u.id)), (self._mention.sub("", text).strip() if self._mention else text) or text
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

    def is_admin(self, message) -> bool:
        uid = message.from_user.id
        if access.is_owner(uid) or not self.is_group(message):
            return True
        try:
            return self.bot.get_chat_member(message.chat.id, uid).status in ("administrator", "creator")
        except Exception:
            return False

    def denied(self, message) -> bool:
        if CONFIG.get("admin_only") and message.from_user.id not in CONFIG.get("admins", []):
            self.bot.reply_to(message, "This bot is restricted to admins.")
            return True
        return False

    @staticmethod
    def label(message) -> str:
        u = message.from_user
        name = u.first_name or u.username or "User"
        return f"{name} (@{u.username})" if message.chat.type in GROUP_TYPES and u.username else name

    @staticmethod
    def thread_of(message):
        return getattr(message, "message_thread_id", None) if getattr(message, "is_topic_message", False) else None

    def reply(self, message, text: str):
        for chunk in split_text(text or ""):
            try:
                self.bot.reply_to(message, telegramify_markdown.markdownify(chunk), parse_mode="MarkdownV2")
            except Exception:  # formatting rejected by Telegram -> plain text
                self.bot.reply_to(message, chunk)

    def run_agent_turn(self, message, text: str, route: bool = True):
        chat_id, thread = message.chat.id, self.thread_of(message)
        status = Status(self.bot, chat_id, thread)
        tokens = [(current_chat_id, current_chat_id.set(chat_id)), (current_thread_id, current_thread_id.set(thread))]
        try:
            with typing(self.bot, chat_id, thread):
                answer = run_agent(text, chat_id, self.label(message), on_event=status, route=route, user_id=message.from_user.id,
                                   group_title=message.chat.title if self.is_group(message) else None, thread_id=thread)
            status.clear()
            self.reply(message, answer)
        except Exception as e:
            print(f"AGENT TURN ERROR: {e!r}")
            status.clear()
            self.bot.reply_to(message, "Something went wrong on my side. Please try again.")  # details stay in the log
        finally:
            for var, tok in tokens:
                var.reset(tok)

    # ---- handlers ------------------------------------------------------------------
    def register(self):
        bot = self.bot

        @bot.message_handler(commands=list(self.commands))
        def on_command(message):
            if self.denied(message) or not self.command_is_for_me(message) or not self.group_allowed(message):
                return
            cmd = message.text.split()[0][1:].split("@")[0].lower()
            if cmd in ADMIN_COMMANDS and not self.is_admin(message):
                return self.reply(message, "Only group admins can do that here.")
            self.reply(message, self.commands[cmd](message))

        @bot.message_handler(commands=["agent"])
        def on_agent(message):
            if self.denied(message) or not self.command_is_for_me(message) or not self.group_allowed(message):
                return
            text = message.text.partition(" ")[2].strip()
            if not text:
                return self.reply(message, "Usage: /agent <what you want me to do>")
            self.run_agent_turn(message, text, route=False)  # explicit /agent = full agent

        @bot.message_handler(commands=["gemini"])
        def on_gemini(message):
            if self.denied(message) or not self.command_is_for_me(message) or not self.group_allowed(message):
                return
            token = current_chat_id.set(message.chat.id)
            try:
                with typing(bot, message.chat.id, self.thread_of(message)):
                    self.reply(message, gemini(message, message.text.partition(" ")[2].strip()))
            except Exception as e:
                print(f"GEMINI ERROR: {e!r}")
                bot.reply_to(message, "Gemini request failed.")
            finally:
                current_chat_id.reset(token)

        @bot.callback_query_handler(func=lambda c: (c.data or "").startswith("ask:"))
        def on_ask_button(call):
            ask.handle_callback(bot, call)

        @bot.message_handler(content_types=["text"])
        def on_text(message):
            if self.denied(message):
                return
            ok, text = self.addressed(message, message.text)
            if not ok:
                return
            # replying to a message that carried a file -> include that file
            quoted = getattr(message, "reply_to_message", None)
            if quoted is not None and quoted.content_type in uploads.MEDIA_TYPES:
                token = current_chat_id.set(message.chat.id)
                try:
                    with typing(bot, message.chat.id, self.thread_of(message)):
                        block = uploads.ingest(quoted)
                finally:
                    current_chat_id.reset(token)
                if block:
                    text = f"{block}\n\nUser message: {text}"
            self.run_agent_turn(message, text)

        @bot.message_handler(content_types=uploads.MEDIA_TYPES)
        def on_media(message):
            if self.denied(message):
                return
            ok, _ = self.addressed(message, getattr(message, "caption", None))   # groups: ignore media nobody addressed to me
            if not ok:
                return
            token = current_chat_id.set(message.chat.id)
            try:
                with typing(bot, message.chat.id, self.thread_of(message)):
                    block = uploads.ingest(message)
            finally:
                current_chat_id.reset(token)
            if block:
                self.run_agent_turn(message, block)

    def run(self):
        def send(chat_id, text):
            self.reply_to_chat(chat_id, text)

        def run_task(chat_id, text):
            token = current_chat_id.set(chat_id)
            try:
                return run_agent(text, chat_id, None, route=False)   # scheduled tasks always run sandboxed (no user_id)
            finally:
                current_chat_id.reset(token)

        scheduler.start(send, run_task)
        self.bot.infinity_polling(skip_pending=True, allowed_updates=["message", "callback_query"])

    def reply_to_chat(self, chat_id, text: str):
        for chunk in split_text(text or ""):
            try:
                self.bot.send_message(chat_id, telegramify_markdown.markdownify(chunk), parse_mode="MarkdownV2")
            except Exception:
                self.bot.send_message(chat_id, chunk)


def _serve_health(port: int):
    """Render *web services* must listen on $PORT. Workers don't need this (it is only started when PORT is set)."""
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Health(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    HTTPServer(("0.0.0.0", port), Health).serve_forever()


def _check_tools():
    try:
        mcp.start()   # optional: MCP servers from <DATA_DIR>/mcp.json become extra tools (owner only)
        clitools.ensure(auto_install=env("AUTO_SETUP_TOOLS", "1") == "1")
        print(clitools.report())
    except Exception as e:
        print(f"[tools] check failed: {e}")


if __name__ == "__main__":
    print("BOT INITIALISED...")
    atexit.register(shellsession.shutdown_all)
    atexit.register(browser.shutdown_all)
    threading.Thread(target=_check_tools, daemon=True).start()  # don't delay startup
    if env("PORT"):
        threading.Thread(target=_serve_health, args=(int(env("PORT")),), daemon=True).start()
    MyBot().run()
