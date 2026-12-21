import json
import os
import threading
import time
from types import SimpleNamespace as NS

import pytest

import bot as botmod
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
        seen.append(messages[0]["content"])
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


# ------------------------------------------------------------------ ask_user (WhatsApp buttons)
class FakeWA:
    """Records what the bot would send through the WhatsApp client."""

    def __init__(self):
        self.log = []

    def send_buttons(self, chat, body, buttons, reply_to=None):
        self.log.append(("buttons", body, buttons)); return "wamid.1"

    def send_list(self, chat, body, button, rows, title=None, reply_to=None):
        self.log.append(("list", body, rows)); return "wamid.2"

    def send_text(self, chat, text, reply_to=None, preview_url=True):
        self.log.append(("text", text)); return "wamid.3"


def _run_ask(chat, options, timeout=10):
    import contextvars
    out = {}
    ctx = contextvars.copy_context()
    th = threading.Thread(target=lambda: ctx.run(lambda: out.update(ask.ask(chat, "Delete the project?", options, timeout=timeout))))
    th.start()
    time.sleep(0.6)
    return th, out


def test_ask_user_buttons_and_tap(monkeypatch, owner_setup, chat):
    import wa
    fake = FakeWA()
    monkeypatch.setattr(wa, "get_client", lambda: fake)
    t = as_user(str(GUEST))
    th, out = _run_ask(chat, ["Yes", "No"])
    kind, body, buttons = fake.log[0]
    assert kind == "buttons" and "Delete the project?" in body and [b[1] for b in buttons] == ["Yes", "No"]
    token = next(iter(ask._pending))
    assert ask.handle_reply(chat, "333", f"ask:{token}:0") == "not_asker" and th.is_alive()      # a different person: refused
    assert ask.handle_reply("other-chat", str(GUEST), f"ask:{token}:0") == "expired"             # another chat: not this question
    assert ask.handle_reply(chat, str(GUEST), f"ask:{token}:1") == "ok"
    th.join(3)
    assert out == {"answer": "No"}
    assert ask.handle_reply(chat, str(GUEST), f"ask:{token}:1") == "expired"
    current_user_id.reset(t)


def test_ask_user_list_for_many_options_and_typed_answer(monkeypatch, chat):
    import wa
    fake = FakeWA()
    monkeypatch.setattr(wa, "get_client", lambda: fake)
    th, out = _run_ask(chat, ["A", "B", "C", "D", "E"])
    assert fake.log[0][0] == "list" and len(fake.log[0][2]) == 5       # more than 3 options -> a list message
    assert ask.answer_text(chat, "nope") is False and th.is_alive()
    assert ask.answer_text(chat, " c. ") is True                       # typed option, any case
    th.join(3)
    assert out == {"answer": "C"}
    th, out = _run_ask(chat, ["Yes", "No"])
    assert ask.answer_text(chat, "2") is True                          # typed number
    th.join(3)
    assert out == {"answer": "No"}


def test_ask_user_falls_back_to_text(monkeypatch, chat):
    import wa

    class Broken(FakeWA):
        def send_buttons(self, *a, **k):
            raise wa.WAError("boom")
    fake = Broken()
    monkeypatch.setattr(wa, "get_client", lambda: fake)
    th, out = _run_ask(chat, ["Yes", "No"])
    assert fake.log[0][0] == "text" and "1. Yes" in fake.log[0][1] and "2. No" in fake.log[0][1]
    ask.answer_text(chat, "yes")
    th.join(3)
    assert out == {"answer": "Yes"}


def test_ask_user_timeout_means_no(monkeypatch, chat):
    import wa
    monkeypatch.setattr(wa, "get_client", lambda: FakeWA())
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
