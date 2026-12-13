"""The WhatsApp layer: formatting, API client, webhook, per-chat handling, 24 h window, media. No network: Meta is faked."""
import hashlib
import hmac
import json
import threading
import time
import uuid
from types import SimpleNamespace as NS

import pytest

import bot as botmod
import wa
import wa_state
import wa_webhook
from agent import access, ask, uploads
from agent.tools import send_media
from agent.workspace import chat_dir
from context import current_user_id
from settings import norm_id
from wa_format import split_text, to_whatsapp

PHONE = "263771111111"


def uid() -> str:
    return uuid.uuid4().hex[:10]


def wait_for(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        v = cond()
        if v:
            return v
        time.sleep(0.02)
    raise AssertionError("condition not met in time")


# ------------------------------------------------------------------------------------------------- formatting
def test_markdown_becomes_whatsapp():
    md = "# Title\n\nSome **bold**, ~~gone~~ and [site](https://x.com/a).\n\n* one\n+ two\n\n---\n\n[https://x.com](https://x.com)"
    out = to_whatsapp(md)
    assert out.startswith("*Title*\n\nSome *bold*, ~gone~ and site (https://x.com/a).")
    assert "- one\n- two" in out and "---" not in out and out.endswith("https://x.com")


def test_code_is_left_alone_and_tables_become_code():
    out = to_whatsapp("```python\nprint('**not bold**')\n```\nand `a**b**` inline\n\n| a | b |\n|---|---|\n| 1 | 2 |")
    assert out.startswith("```\nprint('**not bold**')\n```")      # language tag dropped, content untouched
    assert "`a**b**`" in out
    assert out.endswith("```\n| a | b |\n| 1 | 2 |\n```")           # separator row removed, columns kept aligned


def test_split_keeps_code_blocks_valid_and_under_limit():
    body = "\n".join(f"line {i} " + "x" * 60 for i in range(200))
    chunks = split_text(to_whatsapp(f"intro\n\n```\n{body}\n```\n\noutro"))
    assert len(chunks) > 2 and all(len(c) < 4096 for c in chunks)
    assert all(c.count("```") % 2 == 0 for c in chunks)             # every message renders its own closed block
    assert split_text("short") == ["short"] and split_text("   ") == []


# ------------------------------------------------------------------------------------------------- API client
class Resp:
    def __init__(self, status=200, body=None, content=b""):
        self.status_code, self._body, self.content = status, body if body is not None else {}, content
        self.text = json.dumps(self._body)

    def json(self):
        return self._body

    def iter_content(self, n):
        for i in range(0, len(self.content), n):
            yield self.content[i:i + n]


class FakeSession:
    def __init__(self, handler=None):
        self.calls, self.handler = [], handler or (lambda m, u, kw: Resp(200, {"messages": [{"id": "wamid.OK"}]}))

    def request(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return self.handler(method, url, kw)


def client(handler=None, **kw):
    s = FakeSession(handler)
    sleeps = []
    c = wa.WhatsApp("TOKEN", "PID", "v23.0", "https://graph.test", min_gap=kw.pop("min_gap", 0), session=s, sleep=sleeps.append, **kw)
    return c, s, sleeps


def test_send_text_payload_and_auth():
    c, s, _ = client()
    assert c.send_text(PHONE, "hi", reply_to="wamid.Q") == "wamid.OK"
    method, url, kw = s.calls[0]
    assert (method, url) == ("POST", "https://graph.test/v23.0/PID/messages")
    assert kw["headers"]["Authorization"] == "Bearer TOKEN"
    assert kw["json"] == {"messaging_product": "whatsapp", "recipient_type": "individual", "to": PHONE, "type": "text",
                          "text": {"body": "hi", "preview_url": True}, "context": {"message_id": "wamid.Q"}}


def test_bsuid_recipient_uses_recipient_field():
    c, s, _ = client()
    c.send_text("US.13491208655302741918", "hi")
    j = s.calls[0][2]["json"]
    assert j["recipient"] == "US.13491208655302741918" and "to" not in j


def test_interactive_limits_are_enforced():
    c, s, _ = client()
    c.send_buttons(PHONE, "Q" * 2000, [("a", "x" * 50), ("b", "No"), ("c", "Maybe"), ("d", "extra")])
    i = s.calls[-1][2]["json"]["interactive"]
    assert i["type"] == "button" and len(i["body"]["text"]) == 1024 and len(i["action"]["buttons"]) == 3
    assert len(i["action"]["buttons"][0]["reply"]["title"]) == 20
    c.send_list(PHONE, "pick", "Choose something long", [(f"id{n}", "T" * 40, "d" * 100) for n in range(15)], title="S" * 40)
    i = s.calls[-1][2]["json"]["interactive"]
    sec = i["action"]["sections"][0]
    assert i["type"] == "list" and len(sec["rows"]) == 10 and len(sec["rows"][0]["title"]) == 24 and len(sec["rows"][0]["description"]) == 72
    assert len(i["action"]["button"]) == 20 and len(sec["title"]) == 24


def test_media_template_reaction_and_typing_payloads():
    c, s, _ = client()
    c.send_media(PHONE, "image", media_id="M1", caption="c" * 2000)
    assert s.calls[-1][2]["json"]["image"] == {"id": "M1", "caption": "c" * 1024}
    c.send_media(PHONE, "audio", media_id="M2", caption="ignored")                # audio has no captions
    assert s.calls[-1][2]["json"]["audio"] == {"id": "M2"}
    c.send_media(PHONE, "document", link="https://x/a.pdf", filename="a.pdf", caption="doc")
    assert s.calls[-1][2]["json"]["document"] == {"link": "https://x/a.pdf", "caption": "doc", "filename": "a.pdf"}
    with pytest.raises(ValueError):
        c.send_media(PHONE, "gif", media_id="x")
    c.send_template(PHONE, "tela_reminder", "en_US", ["line one\n\nline   two"])
    t = s.calls[-1][2]["json"]["template"]
    assert t["name"] == "tela_reminder" and t["components"][0]["parameters"] == [{"type": "text", "text": "line one line two"}]
    c.react(PHONE, "wamid.Z", "👍")
    assert s.calls[-1][2]["json"]["reaction"] == {"message_id": "wamid.Z", "emoji": "👍"}
    c.mark_read("wamid.IN", typing=True)
    assert s.calls[-1][2]["json"] == {"messaging_product": "whatsapp", "status": "read", "message_id": "wamid.IN", "typing_indicator": {"type": "text"}}
    c.mark_read("wamid.IN")
    assert "typing_indicator" not in s.calls[-1][2]["json"]


def err(status, code, msg="x"):
    return Resp(status, {"error": {"message": msg, "code": code}})


def test_retries_transient_errors_but_not_client_errors():
    answers = iter([err(429, 80007), err(400, 131056), Resp(200, {"messages": [{"id": "wamid.LATE"}]})])
    c, s, sleeps = client(lambda m, u, kw: next(answers))
    assert c.send_text(PHONE, "hi") == "wamid.LATE" and len(s.calls) == 3 and sleeps == [1.0, 2.0]     # backoff doubles
    c2, s2, _ = client(lambda m, u, kw: err(400, 100, "Invalid parameter"))
    with pytest.raises(wa.WAError, match="Invalid parameter") as e:
        c2.send_text(PHONE, "hi")
    assert len(s2.calls) == 1 and e.value.code == 100 and not e.value.window_closed
    c3, _, _ = client(lambda m, u, kw: err(400, 131047, "Re-engagement message"))
    with pytest.raises(wa.WAError) as e:
        c3.send_text(PHONE, "hi")
    assert e.value.window_closed


def test_messages_to_one_person_are_spaced_out():
    c, _, sleeps = client(min_gap=1.0)
    c.send_text(PHONE, "one"); c.send_text(PHONE, "two"); c.send_text("263772222222", "other person")
    assert len(sleeps) == 1 and 0.5 < sleeps[0] <= 1.0          # only the 2nd message to the same person waited


def test_download_media_checks_size_before_and_during():
    def handler(m, u, kw):
        if u.startswith("https://graph.test/v23.0/"):
            mid = u.rsplit("/", 1)[1]
            info = {"M1": {"mime_type": "audio/ogg; codecs=opus", "file_size": 5}, "BIG": {"mime_type": "image/png", "file_size": 50 * 1024 * 1024},
                    "NOSIZE": {"mime_type": "image/png"}, "HTTP": {}}[mid]
            info["url"] = "http://insecure.test/f" if mid == "HTTP" else f"https://lookaside.test/{mid}"
            return Resp(200, info)
        return Resp(200, content=b"hello" if u.endswith("/M1") else b"x" * 100)
    c, s, _ = client(handler)
    assert c.download_media("M1", 1024) == (b"hello", "audio/ogg")
    assert all(call[2]["headers"]["Authorization"] == "Bearer TOKEN" for call in s.calls)      # both the lookup and the download
    with pytest.raises(wa.WAError) as e:
        c.download_media("BIG", 20 * 1024 * 1024)
    assert e.value.code == -1
    with pytest.raises(wa.WAError):
        c.download_media("NOSIZE", 3)                            # no size announced: the cap still holds while streaming
    with pytest.raises(wa.WAError, match="https"):
        c.download_media("HTTP", 1024)


def test_upload_media(tmp_path):
    f = tmp_path / "pic.png"
    f.write_bytes(b"\x89PNG")
    c, s, _ = client(lambda m, u, kw: Resp(200, {"id": "MEDIA9"}))
    assert c.upload_media(f, "image/png") == "MEDIA9"
    m, url, kw = s.calls[0]
    assert url.endswith("/v23.0/PID/media") and kw["data"] == {"messaging_product": "whatsapp", "type": "image/png"} and kw["files"]["file"][0] == "pic.png"


# ------------------------------------------------------------------------------------------------- identity
def test_id_normalisation_and_owner_check(monkeypatch):
    assert norm_id("+263 77 123 4567") == "263771234567" and norm_id(111) == "111" and norm_id("US.1349.55") == "US.1349.55"
    monkeypatch.setattr(access, "OWNER_IDS", {"263771234567"})
    assert access.is_owner("+263 77 123 4567") and access.is_owner(263771234567) and not access.is_owner("263770000000")


# ------------------------------------------------------------------------------------------------- webhook parsing
def payload(msgs, contacts=None, phone_id="PID", statuses=None):
    value = {"messaging_product": "whatsapp", "metadata": {"display_phone_number": "1555", "phone_number_id": phone_id},
             "contacts": contacts if contacts is not None else [{"profile": {"name": "Ann"}, "wa_id": PHONE}]}
    if msgs:
        value["messages"] = msgs
    if statuses:
        value["statuses"] = statuses
    return {"object": "whatsapp_business_account", "entry": [{"id": "WABA", "changes": [{"field": "messages", "value": value}]}]}


def text_msg(body, id=None, frm=PHONE, ts=None, **extra):
    return {"from": frm, "id": id or f"wamid.{uid()}", "timestamp": str(int(ts or time.time())), "type": "text", "text": {"body": body}, **extra}


def sign(raw: bytes, secret="sec") -> str:
    return "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def test_parse_text_media_interactive_location_contact():
    msgs, _ = wa_webhook.parse(payload([
        text_msg("hello", id="a", context={"id": "wamid.QUOTED"}),
        {"from": PHONE, "id": "b", "timestamp": "1", "type": "audio", "audio": {"id": "M", "mime_type": "audio/ogg; codecs=opus", "voice": True}},
        {"from": PHONE, "id": "c", "timestamp": "1", "type": "image", "image": {"id": "I", "mime_type": "image/jpeg", "caption": "what is this"}},
        {"from": PHONE, "id": "d", "timestamp": "1", "type": "document", "document": {"id": "D", "mime_type": "application/pdf", "filename": "cv.pdf"}},
        {"from": PHONE, "id": "e", "timestamp": "1", "type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "ask:ab:1", "title": "No"}}},
        {"from": PHONE, "id": "f", "timestamp": "1", "type": "interactive", "interactive": {"type": "list_reply", "list_reply": {"id": "cmd:plan", "title": "Plan"}}},
        {"from": PHONE, "id": "g", "timestamp": "1", "type": "location", "location": {"latitude": -17.8, "longitude": 31.05, "name": "Harare"}},
        {"from": PHONE, "id": "h", "timestamp": "1", "type": "contacts", "contacts": [{"name": {"formatted_name": "Bob"}, "phones": [{"phone": "+263 77 000"}]}]},
        {"from": PHONE, "id": "i", "timestamp": "1", "type": "order"},
    ]))
    by = {m.id: m for m in msgs}
    assert by["a"].text == "hello" and by["a"].reply_to == "wamid.QUOTED" and by["a"].name == "Ann" and by["a"].phone == PHONE
    assert by["b"].media == {"kind": "voice", "id": "M", "mime": "audio/ogg", "filename": None, "caption": None}
    assert by["c"].media["kind"] == "image" and by["c"].caption == "what is this"
    assert by["d"].media["filename"] == "cv.pdf"
    assert (by["e"].button_id, by["e"].text) == ("ask:ab:1", "No") and by["f"].button_id == "cmd:plan"
    assert by["g"].type == "text" and "-17.8, 31.05 | Harare" in by["g"].text
    assert by["h"].type == "text" and "Bob (+263 77 000)" in by["h"].text
    assert by["i"].type == "order"


def test_parse_bsuid_only_and_other_numbers_and_failures():
    msgs, _ = wa_webhook.parse(payload([{"from_user_id": "US.123", "id": "x", "timestamp": "1", "type": "text", "text": {"body": "hi"}}],
                                       contacts=[{"profile": {"name": "Zed", "username": "zed"}, "user_id": "US.123"}]))
    m = msgs[0]
    assert m.phone is None and m.bsuid == "US.123" and m.name == "Zed" and m.username == "zed"
    assert wa_webhook.parse(payload([text_msg("hi")], phone_id="OTHER"), "PID") == ([], [])       # another number of the same app
    assert wa_webhook.parse({"object": "page"}) == ([], [])
    _, failed = wa_webhook.parse(payload(None, statuses=[{"status": "delivered"}, {"status": "failed", "errors": [{"code": 131047}]}]))
    assert len(failed) == 1


def test_signature_and_verification_endpoint():
    got = []
    app = wa_webhook.create_app(got.append, verify_token="vt", app_secret="sec", phone_number_id="PID")
    c = app.test_client()
    ok = c.get("/webhook?hub.mode=subscribe&hub.verify_token=vt&hub.challenge=12345")
    assert ok.status_code == 200 and ok.get_data(as_text=True) == "12345"
    assert c.get("/webhook?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=1").status_code == 403
    assert c.get("/webhook?hub.mode=subscribe&hub.challenge=1").status_code == 403
    raw = json.dumps(payload([text_msg("hi")])).encode()
    assert c.post("/webhook", data=raw).status_code == 403                                                    # unsigned
    assert c.post("/webhook", data=raw, headers={"X-Hub-Signature-256": sign(raw, "other")}).status_code == 403   # wrong secret
    assert got == []
    assert c.post("/webhook", data=raw, headers={"X-Hub-Signature-256": sign(raw)}).status_code == 200 and len(got) == 1
    bad = b"{not json"
    assert c.post("/webhook", data=bad, headers={"X-Hub-Signature-256": sign(bad)}).status_code == 400
    assert c.get("/").get_data(as_text=True) == "ok"


def test_a_failing_handler_never_makes_meta_retry():
    def boom(m):
        raise RuntimeError("bug")
    app = wa_webhook.create_app(boom, verify_token="vt", app_secret="sec")
    raw = json.dumps(payload([text_msg("hi")])).encode()
    assert app.test_client().post("/webhook", data=raw, headers={"X-Hub-Signature-256": sign(raw)}).status_code == 200


# ------------------------------------------------------------------------------------------------- state
def test_state_dedupe_window_outbox_alias():
    mid, chat = uid(), uid()
    assert wa_state.first_seen(mid) is True and wa_state.first_seen(mid) is False
    assert wa_state.window_open(chat) is False
    wa_state.touch(chat, "Ann")
    assert wa_state.window_open(chat) is True
    assert wa_state.queue(chat, "one") == 1 and wa_state.queue(chat, "two") == 2
    assert wa_state.drain(chat) == ["one", "two"] and wa_state.drain(chat) == []
    wa_state.save_media("m1", chat, {"id": "X"})
    assert wa_state.get_media("m1", chat) == {"id": "X"} and wa_state.get_media("m1", "someone-else") is None
    wa_state.set_alias("US.9", PHONE + chat)
    assert wa_state.resolve("US.9") == PHONE + chat and wa_state.resolve("US.unknown") == "US.unknown"


# ------------------------------------------------------------------------------------------------- the bot
class FakeWhatsApp:
    """Stands in for wa.WhatsApp and records everything the bot sends."""

    def __init__(self):
        self.log, self.reads, self.window_closed = [], [], False
        self.lock = threading.Lock()

    def _rec(self, *item):
        with self.lock:
            if self.window_closed and item[0] in ("text", "media"):
                raise wa.WAError("closed", code=wa.ERR_WINDOW_CLOSED, status=400)
            self.log.append(item)
        return "wamid.fake"

    def send_text(self, chat, text, reply_to=None, preview_url=True):
        return self._rec("text", chat, text, reply_to)

    def send_buttons(self, chat, body, buttons, reply_to=None):
        return self._rec("buttons", chat, body, buttons)

    def send_list(self, chat, body, button, rows, title=None, reply_to=None):
        return self._rec("list", chat, body, rows)

    def send_template(self, chat, name, lang, params=None):
        return self._rec("template", chat, name, params)

    def send_media(self, chat, kind, **kw):
        return self._rec("media", chat, kind, kw)

    def mark_read(self, message_id, typing=False):
        self.reads.append((message_id, typing))

    def upload_media(self, path, mime=None):
        return "UP1"

    def texts(self, chat=None):
        return [i[2] for i in self.log if i[0] == "text" and (chat is None or i[1] == chat)]


@pytest.fixture()
def env():
    """(bot, fake WhatsApp, chat id): a bot wired to the fake, with a unique phone number so tests never share state."""
    fake = FakeWhatsApp()
    wa.set_client(fake)
    chat = "2637" + str(int(uuid.uuid4().int % 10 ** 8)).zfill(8)
    yield botmod.WhatsAppBot(), fake, chat
    wa.set_client(None)


def inbound(chat, body="hello", **kw):
    msgs, _ = wa_webhook.parse(payload([text_msg(body, frm=chat, **kw)], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}]))
    return msgs[0]


def fake_agent(monkeypatch, fn=None):
    calls = []

    def agent(text, chat_id, display_name=None, on_event=None, route=True, user_id=None, **kw):
        calls.append({"text": text, "chat": chat_id, "name": display_name, "route": route, "user": user_id})
        tok = current_user_id.set(user_id)
        try:
            return fn(text, chat_id) if fn else f"echo: {text}"
        finally:
            current_user_id.reset(tok)
    monkeypatch.setattr(botmod, "run_agent", agent)
    return calls


def test_text_message_runs_the_agent_and_replies(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch, lambda t, c: "**Done** — see [docs](https://d.io)")
    bot.on_message(inbound(chat, "build me a site"))
    wait_for(lambda: fake.texts(chat))
    assert fake.texts(chat) == ["*Done* — see docs (https://d.io)"]                     # Markdown converted for WhatsApp
    assert calls == [{"text": "build me a site", "chat": chat, "name": "Ann", "route": True, "user": chat}]
    assert wa_state.window_open(chat)
    wait_for(lambda: any(typing for _, typing in fake.reads))                          # typing indicator was shown during the turn


def test_duplicate_delivery_is_handled_once(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    m = inbound(chat, "once only", id="wamid.dup-" + uid())
    bot.on_message(m); bot.on_message(m)
    wait_for(lambda: fake.texts(chat))
    time.sleep(0.3)
    assert len(calls) == 1 and len(fake.texts(chat)) == 1


def test_stale_messages_are_ignored(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    bot.on_message(inbound(chat, "old news", ts=time.time() - 3600))
    time.sleep(0.3)
    assert calls == [] and fake.log == []


def test_messages_in_one_chat_run_in_order(monkeypatch, env):
    bot, fake, chat = env
    order = []

    def slow_first(text, c):
        time.sleep(0.4 if text == "first" else 0.0)
        order.append(text)
        return text
    fake_agent(monkeypatch, slow_first)
    for t in ("first", "second", "third"):
        bot.on_message(inbound(chat, t))
    wait_for(lambda: len(fake.texts(chat)) == 3)
    assert order == ["first", "second", "third"] and fake.texts(chat) == ["first", "second", "third"]


def test_stop_does_not_wait_behind_the_running_turn(monkeypatch, env):
    bot, fake, chat = env
    started, release = threading.Event(), threading.Event()

    def long_turn(text, c):
        started.set()
        release.wait(5)
        return "finished"
    fake_agent(monkeypatch, long_turn)
    bot.on_message(inbound(chat, "do a big build"))
    assert started.wait(3)
    bot.on_message(inbound(chat, "stop"))
    wait_for(lambda: any("Stopping" in t for t in fake.texts(chat)))                   # answered while the turn is still running
    assert "finished" not in fake.texts(chat)
    release.set()
    wait_for(lambda: "finished" in fake.texts(chat))


def test_tapping_a_button_answers_ask_user_while_the_turn_waits(monkeypatch, env):
    bot, fake, chat = env
    fake_agent(monkeypatch, lambda t, c: "deleted" if ask.ask(c, "Delete it?", ["Yes", "No"], timeout=8)["answer"] == "Yes" else "kept")
    bot.on_message(inbound(chat, "delete the project"))
    kind, _, body, buttons = wait_for(lambda: next((i for i in fake.log if i[0] == "buttons"), None))
    assert "Delete it?" in body
    tap = {"from": chat, "id": "wamid.tap" + uid(), "timestamp": str(int(time.time())), "type": "interactive",
           "interactive": {"type": "button_reply", "button_reply": {"id": buttons[0][0], "title": "Yes"}}}
    bot.on_message(wa_webhook.parse(payload([tap], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}]))[0][0])
    wait_for(lambda: "deleted" in fake.texts(chat))


def test_typed_text_answers_a_pending_question_too(monkeypatch, env):
    bot, fake, chat = env
    fake_agent(monkeypatch, lambda t, c: "went with " + ask.ask(c, "Which?", ["Red", "Blue"], timeout=8)["answer"])
    bot.on_message(inbound(chat, "pick a colour"))
    wait_for(lambda: any(i[0] == "buttons" for i in fake.log))
    bot.on_message(inbound(chat, "blue"))
    wait_for(lambda: "went with Blue" in fake.texts(chat))


def test_menu_start_and_list_reply_commands(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    bot.on_message(inbound(chat, "menu"))
    kind, _, body, rows = wait_for(lambda: next((i for i in fake.log if i[0] == "list"), None))
    assert len(rows) == 10 and all(r[0].startswith("fd:") for r in rows) and {"fd:chat", "fd:project", "fd:account"} <= {r[0] for r in rows}
    bot.on_message(inbound(chat, "/start"))
    kind, _, body, buttons = wait_for(lambda: next((i for i in fake.log if i[0] == "buttons"), None))
    assert "Ann" in body and [b[0] for b in buttons] == ["cmd:menu", "cmd:help"]
    pick = {"from": chat, "id": "wamid.l" + uid(), "timestamp": str(int(time.time())), "type": "interactive",
            "interactive": {"type": "list_reply", "list_reply": {"id": "cmd:plan", "title": "Plan"}}}
    bot.on_message(wa_webhook.parse(payload([pick], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}]))[0][0])
    wait_for(lambda: "No plan yet." in fake.texts(chat))
    bot.on_message(inbound(chat, "/id"))
    wait_for(lambda: any("Your WhatsApp id" in t and chat in t for t in fake.texts(chat)))
    assert calls == []                                                                  # commands never reach the model


def test_agent_command_forces_full_agent_and_unknown_slash_goes_to_model(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    bot.on_message(inbound(chat, "/agent write a script"))
    bot.on_message(inbound(chat, "/whatever 12:30 meeting"))
    wait_for(lambda: len(calls) == 2)
    assert calls[0]["text"] == "write a script" and calls[0]["route"] is False
    assert calls[1]["text"] == "/whatever 12:30 meeting" and calls[1]["route"] is True


def test_allow_list_refuses_once(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    monkeypatch.setattr(botmod, "ALLOWED_NUMBERS", {"263770000001"})
    bot.on_message(inbound(chat, "let me in"))
    bot.on_message(inbound(chat, "please"))
    wait_for(lambda: fake.texts(chat))
    time.sleep(0.3)
    assert fake.texts(chat) == ["Sorry, this assistant is private."] and calls == []     # one refusal, never a loop


def test_unsupported_message_types_get_a_hint_and_reactions_are_ignored(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    for t in ("order", "reaction"):
        raw = {"from": chat, "id": "wamid." + uid(), "timestamp": str(int(time.time())), "type": t}
        bot.on_message(wa_webhook.parse(payload([raw], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}]))[0][0])
    wait_for(lambda: fake.texts(chat))
    time.sleep(0.2)
    assert len(fake.texts(chat)) == 1 and "can't read that kind" in fake.texts(chat)[0] and calls == []


def test_person_without_phone_number_keeps_one_identity(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    bsuid = "US." + uid()
    only_bsuid = lambda body: wa_webhook.parse(payload([{"from_user_id": bsuid, "id": "wamid." + uid(), "timestamp": str(int(time.time())), "type": "text",
                                                         "text": {"body": body}}], contacts=[{"profile": {"name": "Zed"}, "user_id": bsuid}]))[0][0]
    bot.on_message(only_bsuid("first"))
    wait_for(lambda: len(calls) == 1)
    assert calls[0]["chat"] == bsuid                                                    # no number known yet: BSUID is the identity
    both = wa_webhook.parse(payload([{"from": chat, "from_user_id": bsuid, "id": "wamid." + uid(), "timestamp": str(int(time.time())), "type": "text",
                                      "text": {"body": "second"}}], contacts=[{"profile": {"name": "Zed"}, "wa_id": chat, "user_id": bsuid}]))[0][0]
    bot.on_message(both)
    wait_for(lambda: len(calls) == 2)
    bot.on_message(only_bsuid("third"))
    wait_for(lambda: len(calls) == 3)
    assert calls[1]["chat"] == chat and calls[2]["chat"] == chat                         # once seen with a number, the BSUID maps to it


def test_media_message_is_ingested_then_given_to_the_agent(monkeypatch, env):
    bot, fake, chat = env
    calls = fake_agent(monkeypatch)
    seen = []
    monkeypatch.setattr(botmod.uploads, "ingest", lambda media: (seen.append(media), f"[block for {media['id']}]")[1])
    img = {"from": chat, "id": "wamid.img" + uid(), "timestamp": str(int(time.time())), "type": "image",
           "image": {"id": "MEDIA-1", "mime_type": "image/jpeg", "caption": "what is this?"}}
    bot.on_message(wa_webhook.parse(payload([img], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}]))[0][0])
    wait_for(lambda: calls)
    assert calls[0]["text"] == "[block for MEDIA-1]" and seen[0]["caption"] == "what is this?"
    # a later text that replies to that image pulls the file back in
    bot.on_message(inbound(chat, "and what colour is it?", context={"id": img["id"]}))
    wait_for(lambda: len(calls) == 2)
    assert calls[1]["text"] == "[block for MEDIA-1]\n\nUser message: and what colour is it?"


def test_reply_holds_messages_when_the_window_has_closed(monkeypatch, env):
    bot, fake, chat = env
    fake.window_closed = True
    monkeypatch.setattr(botmod, "WA_REMINDER_TEMPLATE", "tela_reminder")
    bot.reply(chat, "Your build finished: everything passed.")
    assert fake.texts(chat) == [] and [i for i in fake.log if i[0] == "template"] == [
        ("template", chat, "tela_reminder", ["Your build finished: everything passed."])]
    bot.reply(chat, "second")                                                           # only the first held message nudges
    assert len([i for i in fake.log if i[0] == "template"]) == 1
    fake.window_closed = False
    calls = fake_agent(monkeypatch)
    bot.on_message(inbound(chat, "I'm back"))                                           # the person writes: held messages arrive
    wait_for(lambda: "second" in fake.texts(chat))
    texts = fake.texts(chat)
    assert texts.index("Your build finished: everything passed.") < texts.index("second")      # held messages keep their order
    wait_for(lambda: calls)


def test_scheduler_delivery_checks_the_window(monkeypatch, env):
    bot, fake, chat = env
    monkeypatch.setattr(botmod, "WA_REMINDER_TEMPLATE", "")
    bot.deliver(chat, "⏰ stand-up in 5 minutes")                                       # never wrote to us: nothing may be sent
    assert fake.log == [] and wa_state.queue(chat, "probe") == 2                        # held (plus the probe we just added)
    wa_state.drain(chat)
    wa_state.touch(chat, "Ann")
    bot.deliver(chat, "⏰ now it is open")
    assert fake.texts(chat) == ["⏰ now it is open"]


def test_failed_agent_turn_apologises_without_leaking_details(monkeypatch, env):
    bot, fake, chat = env

    def crash(t, c):
        raise RuntimeError("secret internals AGNES_KEY=abc")
    fake_agent(monkeypatch, crash)
    bot.on_message(inbound(chat, "do it"))
    wait_for(lambda: fake.texts(chat))
    assert fake.texts(chat) == ["Something went wrong on my side. Please try again."]


def test_long_answers_are_split_and_slow_ones_quote_the_question(monkeypatch, env):
    bot, fake, chat = env
    bot.reply(chat, "\n\n".join(f"para {i} " + "y" * 900 for i in range(10)))
    assert len(fake.texts(chat)) >= 3 and all(len(t) < 4096 for t in fake.texts(chat))
    monkeypatch.setattr(botmod, "QUOTE_AFTER", 0.0)
    fake_agent(monkeypatch)
    bot.on_message(inbound(chat, "quote me", id="wamid.q-" + uid()))
    wait_for(lambda: any(i[0] == "text" and i[2] == "echo: quote me" for i in fake.log))
    assert [i for i in fake.log if i[2] == "echo: quote me"][0][3].startswith("wamid.q-")


def test_end_to_end_signed_webhook(monkeypatch, env):
    bot, fake, chat = env
    fake_agent(monkeypatch, lambda t, c: f"hello from the agent about: {t}")
    app = botmod.create_webhook_app(bot.on_message, verify_token="vt", app_secret="sec", phone_number_id="PID", on_failure=bot.on_failure)
    raw = json.dumps(payload([text_msg("what time is it", frm=chat)], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}])).encode()
    r = app.test_client().post("/webhook", data=raw, headers={"X-Hub-Signature-256": sign(raw)})
    assert r.status_code == 200
    wait_for(lambda: fake.texts(chat))
    assert fake.texts(chat) == ["hello from the agent about: what time is it"]


def test_create_app_refuses_to_start_without_credentials(monkeypatch):
    monkeypatch.setattr(botmod, "WA_VERIFY_TOKEN", "")
    monkeypatch.setattr(botmod, "WA_APP_SECRET", "")
    monkeypatch.setattr(botmod, "WA_ALLOW_UNSIGNED", False)
    with pytest.raises(RuntimeError) as e:
        botmod.create_app()
    assert "WA_VERIFY_TOKEN" in str(e.value) and "WA_APP_SECRET" in str(e.value)


def test_create_app_boots_and_serves_a_signed_webhook(monkeypatch, env):
    """The real production entry point (what gunicorn "bot:create_app()" calls), wired to the fake WhatsApp client."""
    _, fake, chat = env
    for name, value in (("WA_ACCESS_TOKEN", "t"), ("WA_PHONE_NUMBER_ID", "PID"), ("WA_VERIFY_TOKEN", "vt"), ("WA_APP_SECRET", "sec")):
        monkeypatch.setattr(botmod, name, value)
    monkeypatch.setattr(botmod, "_check_tools", lambda: None)
    app = botmod.create_app()
    c = app.test_client()
    assert c.get("/webhook?hub.mode=subscribe&hub.verify_token=vt&hub.challenge=777").get_data(as_text=True) == "777"
    raw = json.dumps(payload([text_msg("/id", frm=chat)], contacts=[{"profile": {"name": "Ann"}, "wa_id": chat}])).encode()
    assert c.post("/webhook", data=raw).status_code == 403
    assert c.post("/webhook", data=raw, headers={"X-Hub-Signature-256": sign(raw)}).status_code == 200
    wait_for(lambda: any("Your WhatsApp id" in t for t in fake.texts(chat)))


# ------------------------------------------------------------------------------------------------- uploads
def test_ingest_image_voice_and_failures(monkeypatch, chat):
    class DL:
        def __init__(self, data=b"\x89PNG....", mime="image/png", fail=None):
            self.data, self.mime, self.fail = data, mime, fail

        def download_media(self, media_id, max_bytes):
            if self.fail:
                raise self.fail
            return self.data, self.mime

    monkeypatch.setattr(uploads.vision, "analyze", lambda path, q=None: f"analysis(q={q})")
    monkeypatch.setattr(wa, "get_client", lambda: DL())
    block = uploads.ingest({"kind": "image", "id": "M", "mime": "image/png", "filename": None, "caption": "what is it?"})
    assert block.startswith("[User uploaded image: uploads/") and block.count(".png") >= 1 and "analysis(q=what is it?)" in block and "caption question" in block
    monkeypatch.setattr(wa, "get_client", lambda: DL(b"OggS", "audio/ogg"))
    voice = uploads.ingest({"kind": "voice", "id": "V", "mime": "audio/ogg", "filename": None, "caption": None})
    assert "[Transcript]" in voice and ".ogg" in voice
    monkeypatch.setattr(wa, "get_client", lambda: DL(b"%PDF", "application/pdf"))
    assert "pdf" in uploads.ingest({"kind": "document", "id": "D", "mime": "application/pdf", "filename": "my cv (final).pdf", "caption": "read it"}).lower()
    monkeypatch.setattr(wa, "get_client", lambda: DL(fail=wa.WAError("too big", code=-1)))
    assert "over the 20 MB limit" in uploads.ingest({"kind": "video", "id": "B", "mime": "video/mp4"})
    monkeypatch.setattr(wa, "get_client", lambda: DL(fail=wa.WAError("expired", code=100)))
    assert "downloading it failed" in uploads.ingest({"kind": "image", "id": "E", "mime": "image/jpeg"})
    assert uploads.ingest(None) is None and uploads.ingest({"kind": "image"}) is None


# ------------------------------------------------------------------------------------------------- send_media tool
@pytest.fixture()
def media_env(chat):
    fake = FakeWhatsApp()
    wa.set_client(fake)
    yield fake, chat
    wa.set_client(None)


def _file(name, size=10):
    p = chat_dir() / name
    p.write_bytes(b"x" * size)
    return name


def test_send_media_picks_the_type_whatsapp_accepts(media_env):
    fake, chat = media_env
    r = send_media.run({"media_type": "image", "data": _file("chart.png"), "caption": "here"})
    assert r["ok"] and r["as"] == "image" and fake.log[-1] == ("media", chat, "image", {"media_id": "UP1", "caption": "here", "filename": None})
    assert send_media.run({"media_type": "image", "data": _file("anim.webp")})["as"] == "document"          # not JPEG/PNG
    assert send_media.run({"media_type": "image", "data": _file("huge.png", 5 * 1024 * 1024 + 1)})["as"] == "document"
    assert send_media.run({"media_type": "video", "data": _file("clip.mp4")})["as"] == "video"
    assert send_media.run({"media_type": "video", "data": _file("clip.mkv")})["as"] == "document"
    r = send_media.run({"media_type": "document", "data": _file("report.pdf"), "caption": "the report"})
    assert fake.log[-1][3] == {"media_id": "UP1", "caption": "the report", "filename": "report.pdf"}
    n = len(fake.log)
    send_media.run({"media_type": "audio", "data": _file("note.mp3"), "caption": "listen"})
    assert fake.log[n][2] == "audio" and fake.log[n + 1] == ("text", chat, "listen", None)                   # audio can't carry a caption


def test_send_media_urls_errors_and_closed_window(media_env):
    fake, chat = media_env
    assert send_media.run({"media_type": "document", "data": "https://x.io/files/a.pdf"})["ok"]
    assert fake.log[-1][3]["link"] == "https://x.io/files/a.pdf" and fake.log[-1][3]["filename"] == "a.pdf"
    assert "https" in send_media.run({"media_type": "image", "data": "http://x.io/a.png"})["error"]
    assert "not found" in send_media.run({"media_type": "image", "data": "nope.png"})["error"].lower()
    assert "outside your workspace" in send_media.run({"media_type": "image", "data": "../../etc/passwd"})["error"]   # no exfiltration
    fake.window_closed = True
    assert "24 hours" in send_media.run({"media_type": "image", "data": _file("late.png")})["error"]


def test_send_media_tool_is_registered_with_a_whatsapp_description():
    from agent import tools
    assert "WhatsApp" in tools.BUILTIN["send_media"][0]["function"]["description"]
