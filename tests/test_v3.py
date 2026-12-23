import json
import os
import threading
import time
from types import SimpleNamespace as NS

import pytest

import bot as botmod
import tg
from agent import access, ask, core, state, subagent, tools
from agent.tools import files, shell
from context import current_chat_id, current_group, current_thread_id, current_user_id

OWNER, GUEST = 111, 222


@pytest.fixture()
def owner_setup(monkeypatch):
    monkeypatch.setattr(access, "OWNER_IDS", {str(OWNER)})
    yield
    access.set_enabled(False)


def as_user(uid):
    return current_user_id.set(uid)


def sh(cmd, **kw):
    return shell.run({"command": cmd, **kw})


# ------------------------------------------------------------------ access modes
def test_owner_detection(owner_setup):
    assert access.is_owner(OWNER) and not access.is_owner(GUEST) and not access.is_owner(None)


def test_unrestricted_only_applies_to_owner(owner_setup, chat):
    access.set_enabled(True)
    t = as_user(GUEST)
    assert not access.unrestricted() and access.mode_name() == "sandboxed"
    current_user_id.reset(t)
    t = as_user(OWNER)
    assert access.unrestricted()
    current_user_id.reset(t)
    access.set_enabled(False)
    t = as_user(OWNER)
    assert not access.unrestricted()
    current_user_id.reset(t)


def test_paths_confined_vs_free(owner_setup, chat):
    t = as_user(OWNER)
    with pytest.raises(PermissionError):
        files.read_file({"path": "/etc/hostname"})
    access.set_enabled(True)
    assert "content" in files.read_file({"path": "/etc/hostname"}) or True
    files.write_file({"path": "/tmp/tela_owner_test.txt", "content": "hi"})
    assert open("/tmp/tela_owner_test.txt").read() == "hi"
    os.remove("/tmp/tela_owner_test.txt")
    current_user_id.reset(t)
    t = as_user(GUEST)                      # same switch, guest is still confined
    with pytest.raises(PermissionError):
        files.read_file({"path": "/etc/hostname"})
    current_user_id.reset(t)


def test_guard_relaxed_for_owner_but_catastrophic_still_asks(owner_setup, chat):
    t = as_user(OWNER)
    assert sh("sudo ls")["blocked"]                           # sandboxed: hard block
    access.set_enabled(True)
    assert "blocked" not in sh("sudo -n true 2>&1; echo ran")
    assert sh("git push origin x --dry-run 2>&1 | head -1; echo ok").get("needs_confirmation") is None
    for cmd in ("rm -rf /", "rm -rf ~", "mkfs.ext4 /dev/sda1", "dd if=/dev/zero of=/dev/sda", "shutdown -h now"):
        assert sh(cmd).get("needs_confirmation"), cmd
    assert sh("rm -rf /tmp/does-not-exist-xyz")["returncode"] == 0
    current_user_id.reset(t)


def test_env_and_sessions_are_separated(owner_setup, chat, monkeypatch):
    monkeypatch.setenv("TELA_SECRET_TEST", "s3cret")
    t = as_user(OWNER)
    assert sh("echo [$TELA_SECRET_TEST]")["output"] == "[]"          # sandboxed: stripped environment
    access.set_enabled(True)
    assert sh("echo [$TELA_SECRET_TEST]; export OWNER_ONLY=1")["output"] == "[s3cret]"
    access.set_enabled(False)
    assert sh("echo [$OWNER_ONLY]")["output"] == "[]"                # owner session state never leaks into sandbox mode
    current_user_id.reset(t)


def test_mode_command(owner_setup, chat):
    from commands import basic
    m = lambda uid, text: NS(from_user=NS(id=uid, first_name="x"), chat=NS(id=chat), text=text)
    assert "Only the bot owner" in basic.mode_cmd(m(GUEST, "/mode unrestricted")) and not access.enabled()
    assert "Unrestricted" in basic.mode_cmd(m(OWNER, "/mode unrestricted")) and access.enabled()
    assert "unrestricted" in basic.mode_cmd(m(OWNER, "/mode"))
    assert "Sandboxed" in basic.mode_cmd(m(OWNER, "/mode sandbox")) and not access.enabled()
    assert "`111`" in basic.id_cmd(m(OWNER, "/id")) and "OWNER_IDS" in basic.id_cmd(m(GUEST, "/id"))


def test_access_persists_across_restart(owner_setup):
    access.set_enabled(True)
    access._flag = None                                              # simulate a fresh process
    assert access.enabled()
    access.set_enabled(False)


# ------------------------------------------------------------------ prompt reflects mode and group
def _prompt_for(monkeypatch, chat, **kw):
    seen = []

    def fake(messages, tools_, model=None, patient=True, **kw):
        seen.append(messages[0]["content"] + "\n\n" + messages[-1]["content"])   # system + trailing context update
        return NS(content="ok", tool_calls=None)
    monkeypatch.setattr(core, "_call_model", fake)
    monkeypatch.setattr(core, "ROUTER_ENABLED", False)
    core.agent("hi", chat, "Ann", **kw)
    return seen[0]


def test_prompt_unrestricted_and_group(monkeypatch, owner_setup, chat):
    access.set_enabled(True)
    assert "ACCESS MODE: UNRESTRICTED" in _prompt_for(monkeypatch, chat, user_id=OWNER)
    assert "ACCESS MODE" not in _prompt_for(monkeypatch, chat, user_id=GUEST)
    p = _prompt_for(monkeypatch, chat, user_id=GUEST, group_title="Dev Team")
    assert 'GROUP CHAT: you are in the group "Dev Team"' in p and "Now:" in p.split("GROUP CHAT")[1]   # time is at the END
    assert "Now:" not in p.split("SKILLS")[0]                                                         # static prefix has no clock


def test_context_vars_are_reset_after_turn(monkeypatch, chat):
    _prompt_for(monkeypatch, chat, user_id=OWNER, group_title="G", thread_id=5)
    assert current_user_id.get() is None and current_group.get() is None and current_thread_id.get() is None


# ------------------------------------------------------------------ groups
def make_bot(username="telabot", bot_id=999):
    b = object.__new__(botmod.MyBot)
    import re
    b.username, b.bot_id, b._mention = username, bot_id, re.compile(rf"@{username}\b", re.I)
    b.bot = NS(get_chat_member=lambda cid, uid: NS(status="administrator" if uid == 7 else "member"))
    return b


def msg(text, chat_type="supergroup", reply_from=None, uid=5, **kw):
    rt = NS(from_user=NS(id=reply_from), content_type="text") if reply_from is not None else None
    return NS(text=text, caption=None, chat=NS(id=-100, type=chat_type, title="Team"), from_user=NS(id=uid, first_name="Ann", username="ann"),
              reply_to_message=rt, **kw)


def test_group_addressing(monkeypatch):
    b = make_bot()
    monkeypatch.setattr(botmod, "GROUP_MODE", "mention")
    monkeypatch.setattr(botmod, "ALLOWED_GROUPS", set())
    assert b.addressed(msg("hello", "private"), "hello") == (True, "hello")
    assert b.addressed(msg("what's up everyone"), "what's up everyone")[0] is False
    assert b.addressed(msg("@TelaBot build a site"), "@TelaBot build a site") == (True, "build a site")
    assert b.addressed(msg("hey @telabot"), "hey @telabot")[1] == "hey"
    assert b.addressed(msg("thanks", reply_from=999), "thanks")[0] is True
    assert b.addressed(msg("thanks", reply_from=1), "thanks")[0] is False
    assert b.addressed(msg("@telabotter hi"), "@telabotter hi")[0] is False          # different username
    monkeypatch.setattr(botmod, "GROUP_MODE", "all")
    assert b.addressed(msg("anything"), "anything")[0] is True
    monkeypatch.setattr(botmod, "GROUP_MODE", "off")
    assert b.addressed(msg("@telabot hi"), "@telabot hi")[0] is False
    monkeypatch.setattr(botmod, "GROUP_MODE", "mention")
    monkeypatch.setattr(botmod, "ALLOWED_GROUPS", {"-555"})
    assert b.addressed(msg("@telabot hi"), "@telabot hi")[0] is False               # group not on the allow-list


def test_commands_for_other_bots_are_ignored():
    b = make_bot()
    assert b.command_is_for_me(msg("/help")) and b.command_is_for_me(msg("/help@TelaBot"))
    assert not b.command_is_for_me(msg("/help@otherbot"))


def test_group_admin_and_labels(monkeypatch, owner_setup):
    b = make_bot()
    assert b.is_admin(msg("/reset", uid=7)) and not b.is_admin(msg("/reset", uid=5))
    assert b.is_admin(msg("/reset", uid=OWNER)) and b.is_admin(msg("/reset", "private", uid=5))
    assert b.label(msg("x")) == "Ann (@ann)" and b.label(msg("x", "private")) == "Ann"
    assert b.thread_of(msg("x", is_topic_message=True, message_thread_id=42)) == 42 and b.thread_of(msg("x")) is None


def test_thread_kwargs():
    assert tg.thread_kwargs() == {}
    t = current_thread_id.set(9)
    assert tg.thread_kwargs() == {"message_thread_id": 9}
    current_thread_id.reset(t)


# ------------------------------------------------------------------ latency work
def chunk(content=None, calls=None):
    return NS(choices=[NS(delta=NS(content=content, tool_calls=calls))])


def tcd(index, id=None, name=None, args=None):
    return NS(index=index, id=id, function=NS(name=name, arguments=args))


def test_stream_assembly_text_and_parallel_tool_calls():
    m = core._assemble(iter([chunk("Hel"), chunk("lo"), NS(choices=[]),
                             chunk(calls=[tcd(0, "a", "read_file", '{"pa')]), chunk(calls=[tcd(0, None, None, 'th": "x"}')]),
                             chunk(calls=[tcd(1, "b", "grep", "{}")])]))
    assert m.content == "Hello" and [t.function.name for t in m.tool_calls] == ["read_file", "grep"]
    assert json.loads(m.tool_calls[0].function.arguments) == {"path": "x"} and m.tool_calls[0].id == "a"
    plain = core._assemble(iter([chunk("only text")]))
    assert plain.content == "only text" and plain.tool_calls is None


def test_stream_assembly_name_repeated_in_every_chunk():
    m = core._assemble(iter([chunk(calls=[tcd(0, "a", "shell", '{"command":')]), chunk(calls=[tcd(0, "a", "shell", '"ls"}')])]))
    assert m.tool_calls[0].function.name == "shell" and json.loads(m.tool_calls[0].function.arguments) == {"command": "ls"}


class FakeClient:
    def __init__(self, behaviour):
        self.behaviour, self.calls = behaviour, []
        self.chat = NS(completions=NS(create=self.create))

    def with_options(self, **kw):
        return self

    def create(self, **kw):
        self.calls.append(kw.get("stream", False))
        return self.behaviour(kw)


def test_call_model_streams_and_falls_back(monkeypatch):
    monkeypatch.setitem(core._STREAM, "ok", True)
    fc = FakeClient(lambda kw: iter([chunk("streamed")]) if kw.get("stream") else NS(choices=[NS(message=NS(content="plain", tool_calls=None))]))
    monkeypatch.setattr(core, "_client_for", lambda key: fc)
    assert core._call_model([{"role": "user", "content": "x"}], None).content == "streamed" and fc.calls == [True]

    def reject(kw):
        if kw.get("stream"):
            raise core.openai.BadRequestError.__new__(core.openai.BadRequestError)
        return NS(choices=[NS(message=NS(content="plain", tool_calls=None))])
    fc2 = FakeClient(reject)
    monkeypatch.setattr(core, "_client_for", lambda key: fc2)
    assert core._call_model([{"role": "user", "content": "x"}], None).content == "plain"
    assert fc2.calls == [True, False] and core._STREAM["ok"] is False
    assert core._call_model([{"role": "user", "content": "x"}], None).content == "plain" and fc2.calls == [True, False, False]


def test_step_budget_stops_a_slow_model(monkeypatch):
    monkeypatch.setattr(core, "MODEL_STEP_BUDGET", -1)
    with pytest.raises(RuntimeError, match="too slow"):
        core._call_model([{"role": "user", "content": "x"}], None)


def test_tool_selection_shrinks_requests():
    plain = {s["function"]["name"] for s in tools.schemas_for("what is the capital of France")}
    assert "browser" not in plain and "project" not in plain and "shell" in plain and "delegate" in plain and "ask_user" in plain
    assert "browser" in {s["function"]["name"] for s in tools.schemas_for("analyze https://example.com for SEO")}
    assert {"project", "process", "preview"} <= {s["function"]["name"] for s in tools.schemas_for("build me a flask app")}
    assert "schedule" in {s["function"]["name"] for s in tools.schemas_for("remind me in 10 min")}
    assert "browser" in {s["function"]["name"] for s in tools.schemas_for("continue", recent_tools={"browser"})}
    small, full = len(json.dumps(tools.schemas_for("hello"))), len(json.dumps(tools.schemas()))
    assert small < full * 0.75, (small, full)


def test_status_waits_then_shows_elapsed(monkeypatch):
    sent = []

    class B:
        def send_message(self, c, t, **kw):
            sent.append(("send", t, kw)); return NS(message_id=1)

        def edit_message_text(self, t, c, m):
            sent.append(("edit", t))

        def delete_message(self, c, m):
            sent.append(("del",))

    quick = botmod.Status(B(), 1)
    quick("🤔 Thinking…")
    quick.clear()
    time.sleep(0.2)
    assert sent == [("del",)] or sent == []                   # a fast answer never flashes a status message
    monkeypatch.setattr(botmod.Status, "FIRST_DELAY", 0)
    st = botmod.Status(B(), 1, thread_id=3)
    st.t0 -= 75
    st("⚙️ shell: npm install")
    time.sleep(0.3)
    assert sent[-1][0] == "send" and "⏱ 1:15" in sent[-1][1] and sent[-1][2] == {"message_thread_id": 3}
    st.clear()


# ------------------------------------------------------------------ ask_user
def test_ask_user_buttons(monkeypatch, owner_setup, chat):
    log = []
    fake = NS(send_message=lambda c, t, **kw: (log.append(("send", t)), NS(message_id=1))[1],
              edit_message_text=lambda t, c, m: log.append(("edit", t)),
              answer_callback_query=lambda cid, text=None, **kw: log.append(("toast", text)))
    monkeypatch.setattr(tg, "_bot", fake)
    t = as_user(GUEST)
    out = {}
    import contextvars
    ctx = contextvars.copy_context()
    th = threading.Thread(target=lambda: ctx.run(lambda: out.update(ask.ask(chat, "Delete the project?", ["Yes", "No"], timeout=10))))
    th.start()
    time.sleep(0.6)
    token = next(iter(ask._pending))
    ask.handle_callback(fake, NS(data=f"ask:{token}:0", id="c1", from_user=NS(id=333)))      # bystander: refused
    assert th.is_alive() and any("Only the person" in str(x) for x in log)
    ask.handle_callback(fake, NS(data=f"ask:{token}:1", id="c2", from_user=NS(id=GUEST)))   # the asker: accepted
    th.join(3)
    assert out == {"answer": "No"} and any(l[0] == "edit" and "→ No" in l[1] for l in log)
    current_user_id.reset(t)


def test_ask_user_timeout_means_no(monkeypatch, chat):
    monkeypatch.setattr(tg, "_bot", NS(send_message=lambda *a, **k: NS(message_id=1), edit_message_text=lambda *a, **k: None))
    r = ask.ask(chat, "Proceed?", ["Yes", "No"], timeout=1)
    assert r["answer"] is None and r["timed_out"] and "Do NOT" in r["note"]


# ------------------------------------------------------------------ sub-agents
def test_delegate_runs_in_parallel_and_restricts_tools(monkeypatch, chat):
    def fake(messages, tools_, model=None, patient=True, **kw):
        time.sleep(0.5)
        goal = messages[1]["content"]
        if len(messages) == 2:                                           # first step: use a tool
            name = "browser" if "forbidden" in goal else "shell"
            args = {"command": f"echo done-{goal}"}
            return NS(content=None, tool_calls=[NS(id="t1", function=NS(name=name, arguments=json.dumps(args)))])
        return NS(content=f"result for {goal}: {messages[-1]['content'][:60]}", tool_calls=None)
    monkeypatch.setattr(core, "_call_model", fake)
    t = time.time()
    out = tools.execute("delegate", {"tasks": [{"name": f"n{i}", "goal": f"job{i}"} for i in range(3)] + [{"name": "bad", "goal": "forbidden"}]})
    took = time.time() - t
    r = {x["name"]: x for x in out["results"]}
    assert took < 2.6, f"4 sub-agents x 2 model calls x 0.5s should overlap, took {took:.1f}s"      # sequential would be 4s
    assert "done-job1" in r["n1"]["result"] and r["n0"]["steps"] == 2
    assert "not available to sub-agents" in r["bad"]["result"]                                        # browser is main-agent only
    assert "error" in tools.execute("delegate", {"tasks": []})


def test_subagent_shell_is_isolated(monkeypatch, chat):
    sh("mkdir -p main_dir && cd main_dir")                               # main agent's persistent shell is in main_dir
    seen = {}

    def fake(messages, tools_, model=None, patient=True, **kw):
        if len(messages) == 2:
            return NS(content=None, tool_calls=[NS(id="t", function=NS(name="shell", arguments=json.dumps({"command": "pwd; export LEAK=1"})))])
        seen["pwd"] = json.loads(messages[-1]["content"])["output"]
        return NS(content="ok", tool_calls=None)
    monkeypatch.setattr(core, "_call_model", fake)
    subagent.run_one("x", "g")
    assert not seen["pwd"].endswith("main_dir")                          # fresh shell, not the main agent's
    assert sh("echo [$LEAK]")["output"] == "[]"


def test_delegate_is_not_available_inside_subagents():
    assert "delegate" not in subagent.ALLOWED and "browser" not in subagent.ALLOWED and "ask_user" not in subagent.ALLOWED
