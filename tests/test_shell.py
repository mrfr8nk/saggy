import time

from agent import guard
from agent.tools import shell


def sh(cmd, **kw):
    return shell.run({"command": cmd, **kw})


def test_state_persists_between_calls(chat):
    sh("mkdir -p sub && cd sub && export FOO=bar")
    r = sh("pwd; echo $FOO")
    assert r["output"].endswith("/sub\nbar")
    assert r["returncode"] == 0


def test_exit_code_and_merged_stderr(chat):
    r = sh("echo out; echo err 1>&2; exit 3")
    assert r["returncode"] == 3 and "out" in r["output"] and "err" in r["output"]
    assert sh("echo still alive")["output"] == "still alive"


def test_heredoc_and_quotes(chat):
    r = sh("cat <<'EOF'\nit's \"fine\" $HOME `x`\nEOF")
    assert r["output"] == "it's \"fine\" $HOME `x`"


def test_timeout_resets_but_keeps_cwd(chat):
    sh("mkdir -p keep && cd keep")
    t = time.time()
    r = sh("sleep 20", timeout_seconds=1)
    assert r["timed_out"] and "timed out" in r["error"] and time.time() - t < 5
    assert sh("pwd")["output"].endswith("/keep")


def test_huge_output_is_head_and_tail(chat):
    r = sh("seq 1 300000")
    assert r["output"].startswith("1\n2") and r["output"].endswith("300000") and "omitted" in r["output"]
    assert len(r["output"]) < 14000


def test_stdin_cannot_eat_sentinel(chat):
    assert sh("cat; echo after")["output"] == "after"


def test_fresh_is_isolated(chat):
    sh("export ZED=1")
    assert sh("echo [$ZED]", fresh=True)["output"] == "[]"


def test_speed(chat):
    sh("true")
    t = time.time()
    for _ in range(30):
        sh("true")
    assert time.time() - t < 2.0   # persistent session: a few ms each


def test_background_is_refused(chat):
    assert "process" in sh("python3 -m http.server 9 &")["error"]
    assert "process" in sh("nohup sleep 100")["error"]
    assert "error" not in sh("true && echo ok 2>&1")


def test_guard_still_blocks(chat):
    assert sh("sudo ls")["blocked"]
    assert sh("git push origin main")["needs_confirmation"]
    assert guard.check("echo hi") is None


def test_say_goes_to_notifier(chat, monkeypatch):
    sent = []
    monkeypatch.setattr("agent.tools.shell.make_notifier", lambda cid: _N(sent))
    r = sh("say 'step one'; echo done")
    assert sent == ["step one"] and r["output"] == "done"


class _N:
    def __init__(self, sent):
        self.sent, self.state = sent, {"sent": sent, "dropped": 0}

    def __call__(self, text):
        self.sent.append(text.strip())
