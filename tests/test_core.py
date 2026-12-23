import json
import threading
import time
from types import SimpleNamespace as NS

from agent import cancel, core, memory, state


def call(name, **args):
    return NS(id=f"c{time.monotonic_ns()}", function=NS(name=name, arguments=json.dumps(args)))


def msg(content=None, calls=None):
    return NS(content=content, tool_calls=calls or None)


class Script:
    """Replaces core._call_model: returns scripted messages and records what the 'model' saw."""

    def __init__(self, steps):
        self.steps, self.seen = list(steps), []

    def __call__(self, messages, tools, model=None, patient=True, **kw):
        self.seen.append(messages)
        return self.steps.pop(0)


def run(monkeypatch, chat, steps, text="build it", on_event=None):
    s = Script(steps)
    monkeypatch.setattr(core, "_call_model", s)
    monkeypatch.setattr(core, "ROUTER_ENABLED", False)
    return core.agent(text, chat, "Ann", on_event=on_event), s


def test_plain_answer(monkeypatch, chat):
    reply, _ = run(monkeypatch, chat, [msg("hello")])
    assert reply == "hello"
    assert memory.load(chat)[-1]["content"] == "hello"


def test_tool_roundtrip_and_shell_state(monkeypatch, chat):
    reply, s = run(monkeypatch, chat, [msg(calls=[call("shell", command="echo hi")]), msg("done")])
    tool_msg = [m for m in s.seen[1] if m["role"] == "tool"][0]
    assert json.loads(tool_msg["content"])["output"] == "hi"
    assert reply == "done"


def test_parallel_read_only_batch(monkeypatch, chat):
    from agent.tools import files
    files.write_file({"path": "a.txt", "content": "A"})
    seen_threads = set()
    orig = files.TOOLS["read_file"][1]

    def slow_read(args):
        seen_threads.add(threading.current_thread().name)
        time.sleep(0.4)
        return orig(args)

    from agent import tools
    monkeypatch.setitem(tools.BUILTIN, "read_file", (files.TOOLS["read_file"][0], slow_read))
    t = time.time()
    reply, s = run(monkeypatch, chat, [msg(calls=[call("read_file", path="a.txt") for _ in range(4)]), msg("ok")])
    assert time.time() - t < 1.2, "4 x 0.4s reads should overlap"
    assert len(seen_threads) > 1 and core.STATS["parallel_batches"] >= 1
    results = [m for m in s.seen[1] if m["role"] == "tool"]
    assert len(results) == 4 and all('"A"' in m["content"] for m in results)   # every call answered, order kept


def test_shell_calls_stay_ordered(monkeypatch, chat):
    run(monkeypatch, chat, [msg(calls=[call("shell", command="mkdir -p d && cd d"), call("shell", command="pwd > where.txt")]), msg("k")])
    from agent.workspace import chat_dir
    assert (chat_dir() / "d" / "where.txt").exists()


def test_plan_nudge_then_finish(monkeypatch, chat):
    plan = [{"text": "step 1", "status": "doing"}]
    reply, s = run(monkeypatch, chat, [
        msg(calls=[call("update_plan", tasks=plan)]),
        msg("I'm done!"),                                                   # tries to stop with unfinished plan
        msg(calls=[call("update_plan", tasks=[{"text": "step 1", "status": "done"}])]),
        msg("really done")])
    assert reply == "really done"
    nudge = [m for m in s.seen[2] if m["role"] == "user" and m["content"].startswith("[system]")]
    assert nudge and "step 1" in nudge[0]["content"]


def test_old_plan_does_not_nudge_new_turn(monkeypatch, chat):
    state.set_plan([{"text": "old", "status": "pending"}])
    reply, _ = run(monkeypatch, chat, [msg("just an answer")])
    assert reply == "just an answer"


def test_plan_streams_to_status(monkeypatch, chat):
    class Ev:
        def __init__(self):
            self.lines, self.plans = [], []

        def __call__(self, t):
            self.lines.append(t)

        def set_plan(self, t):
            self.plans.append(t)

    ev = Ev()
    run(monkeypatch, chat, [msg(calls=[call("update_plan", tasks=[{"text": "x", "status": "done"}])]), msg("ok")], on_event=ev)
    assert ev.plans and "📋 Plan 1/1" in ev.plans[0]


def test_repeat_call_warning(monkeypatch, chat):
    steps = [msg(calls=[call("shell", command="false")]) for _ in range(3)] + [msg("gave up")]
    _, s = run(monkeypatch, chat, steps)
    last_tool = [m for m in s.seen[-1] if m["role"] == "tool"][-1]
    assert "exact call 3 times" in last_tool["content"]


def test_cancel_stops_turn(monkeypatch, chat):
    def fake(messages, tools, model=None, patient=True, **kw):
        cancel.request(chat)                                   # user hits /stop during the step
        return msg(calls=[call("shell", command="echo x")])
    monkeypatch.setattr(core, "_call_model", fake)
    monkeypatch.setattr(core, "ROUTER_ENABLED", False)
    assert "Stopped" in core.agent("go", chat)


def test_cancel_kills_running_command(chat):
    from agent.tools import shell
    threading.Timer(0.5, cancel.request, args=(chat,)).start()
    t = time.time()
    r = shell.run({"command": "sleep 30", "timeout_seconds": 60})
    assert r["cancelled"] and time.time() - t < 3 and "Stopped" in r["error"]
    cancel.clear(chat)


def test_unknown_tool_and_bad_json(monkeypatch, chat):
    bad = NS(id="b1", function=NS(name="shell", arguments="{not json"))
    _, s = run(monkeypatch, chat, [msg(calls=[call("nope"), bad]), msg("fine")])
    out = [json.loads(m["content"]) for m in s.seen[1] if m["role"] == "tool"]
    assert "TOOL NOT FOUND" in out[0]["error"] and "error" in out[1]


def test_truncation_keeps_head_and_tail():
    t = core._truncate("H" * 100 + "x" * 50000 + "TAILERR")
    assert t.startswith("HHH") and t.endswith("TAILERR") and len(t) < 8100


def test_step_limit(monkeypatch, chat):
    monkeypatch.setattr(core, "MAX_STEPS", 3)
    monkeypatch.setattr(core, "AGENT_MAX_CONTINUES", 0)   # no auto-continue in this test
    reply, _ = run(monkeypatch, chat, [msg(calls=[call("shell", command=f"echo {i}")]) for i in range(5)])
    assert "limit" in reply


def test_step_limit_auto_continues(monkeypatch, chat):
    # with auto-continue on, hitting the per-segment step budget resumes the job instead of stopping
    monkeypatch.setattr(core, "MAX_STEPS", 2)
    reply, s = run(monkeypatch, chat, [msg(calls=[call("shell", command="echo 1")]), msg("final answer")])
    assert "final answer" in reply
    assert len(s.seen) == 2


def test_notes_and_project_reach_the_prompt(monkeypatch, chat):
    state.set_notes("use flask")
    state.set_active_project("shop")
    _, s = run(monkeypatch, chat, [msg("k")])
    sys_prompt = "\n".join(m["content"] for m in s.seen[0] if isinstance(m.get("content"), str))
    assert "use flask" in sys_prompt and "ACTIVE PROJECT: shop" in sys_prompt and "update_plan" in sys_prompt


def test_prompt_prefix_is_stable_across_steps(monkeypatch, chat):
    """Volatile context (clock/notes/plan) is the LAST message, so system+history is an identical prefix on every step (prefix caching)."""
    state.set_notes("n1")
    _, s = run(monkeypatch, chat, [msg(calls=[call("shell", command="echo 1")]), msg("done")])
    a, b = s.seen[0], s.seen[1]
    assert a[-1]["content"].startswith("[automatic context update")
    assert a[:-1] == b[:len(a) - 1]      # step 2 starts with everything step 1 sent (minus the volatile tail)


def test_in_turn_compaction():
    new = [{"role": "user", "content": "x"}] + [{"role": "tool", "tool_call_id": str(i), "content": "Z" * 5000} for i in range(15)]
    out = core.router.compact_turn(new)
    assert len(out[1]["content"]) < 1600 and len(out[-1]["content"]) == 5000


def test_memory_shrinks_stored_tool_output(chat):
    memory.append_many(chat, [{"role": "user", "content": "u"}, {"role": "assistant", "content": None, "tool_calls": [
        {"id": "1", "type": "function", "function": {"name": "shell", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "1", "content": "Q" * 20000}])
    assert len(memory.load(chat)[-1]["content"]) < 2600


def test_commands_import_and_run(chat):
    from commands import basic
    m = NS(chat=NS(id=chat), from_user=NS(first_name="Ann"))
    assert "No plan" in basic.plan_cmd(m) and "Nothing scheduled" in basic.tasks_cmd(m)
    assert "No projects" in basic.projects_cmd(m) and "No background" in basic.ps_cmd(m)
    assert "Stopping" in basic.stop_cmd(m) and "/stop" in basic.help_cmd(m)
    cancel.clear(chat)
    assert "plan" in basic.tools_cmd(m) and "process" in basic.tools_cmd(m)


def test_status_throttles_and_flushes(monkeypatch):
    import importlib
    import bot as botmod  # noqa: F401  (imports with the stubs from conftest)
    sent = []

    class B:
        def send_message(self, c, t):
            sent.append(("send", t)); return NS(message_id=1)

        def edit_message_text(self, t, c, m):
            sent.append(("edit", t))

        def delete_message(self, c, m):
            sent.append(("del", None))

    monkeypatch.setattr(botmod.Status, "FIRST_DELAY", 0)
    st = botmod.Status(B(), 1)
    st("⚙️ one"); st("⚙️ two"); st.set_plan("📋 Plan 0/1\n🔄 a"); st("⚙️ three")
    time.sleep(1.6)
    assert sent[0] == ("send", "⚙️ one") and "three" in sent[-1][1] and "Plan 0/1" in sent[-1][1] and len(sent) == 2
    st.clear()
    assert sent[-1][0] == "del"
