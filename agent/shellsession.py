"""Persistent bash session per chat: the fast path for the `shell` tool.

Why: spawning a new shell + pipes + reader threads for every command is slow, and it forgets `cd`, `export`,
activated virtualenvs and shell functions between calls. Here one bash process lives per chat. Each command is
shipped as base64 and `eval`ed (so heredocs, quotes and multi-line scripts survive untouched); a unique sentinel
line marks the end, carrying the exit code and the new working directory. A timeout or /stop kills the process
group and the next call transparently starts a fresh session in the same directory.

Output is captured head+tail (a command that prints 500 MB can't blow up memory), `::say::` lines are forwarded to
the user while the command is still running, and stdin is /dev/null so a command can never swallow the sentinel.
Not for servers: use the `process` tool (a backgrounded child would keep the session's pipe open).
"""
import base64
import os
import secrets
import shlex
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

from agent import access, sandbox
from settings import SANDBOX_GID, SANDBOX_UID, SHELL_IDLE_SECONDS

HEAD_CHARS = 2500
TAIL_CHARS = 9000
AVAILABLE = os.name == "posix" and bool(shutil.which("bash")) and bool(shutil.which("base64"))


class _Capture:
    """Collects one command's output: first HEAD_CHARS and last TAIL_CHARS, the middle is counted and dropped."""

    def __init__(self, on_say):
        self.on_say = on_say
        self.head, self.head_n = [], 0
        self.tail, self.tail_n = deque(), 0
        self.dropped = 0
        self.rc: int | None = None
        self.cwd: str | None = None
        self.eof = False
        self.done = threading.Event()

    def add(self, line: str):
        if self.head_n < HEAD_CHARS:
            self.head.append(line)
            self.head_n += len(line)
            return
        self.tail.append(line)
        self.tail_n += len(line)
        while self.tail_n > TAIL_CHARS and self.tail:
            old = self.tail.popleft()
            self.tail_n -= len(old)
            self.dropped += len(old)

    def text(self) -> str:
        out = "".join(self.head)
        if self.dropped:
            out += f"\n…[{self.dropped} chars omitted]…\n"
        return (out + "".join(self.tail)).rstrip("\n")


class Session:
    def __init__(self, base: Path):
        self.base = base                 # chat workspace: HOME and the starting directory
        self.cwd = str(base)
        self.lock = threading.RLock()
        self.proc: subprocess.Popen | None = None
        self.token = ""
        self.cur: _Capture | None = None
        self.last_used = time.time()
        self.restarted = False

    # ---- process management -------------------------------------------------------------
    def _spawn(self):
        drop = {"user": SANDBOX_UID, "group": SANDBOX_GID or SANDBOX_UID, "extra_groups": []} if sandbox.dropping() else {}
        cwd = self.cwd if Path(self.cwd).is_dir() else str(self.base)
        self.token = secrets.token_hex(6)
        self.proc = subprocess.Popen(
            ["bash", "--noprofile", "--norc"], cwd=cwd, env=sandbox.clean_env(self.base),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, errors="replace", bufsize=1, start_new_session=True, **drop)
        threading.Thread(target=self._reader, args=(self.proc, self.token), daemon=True).start()
        self.proc.stdin.write("set +H +o history 2>/dev/null; unset HISTFILE; PS1=''; PS2=''\n"
                              "say() { printf '%s %s\\n' '::say::' \"$*\"; }\n")
        self.proc.stdin.flush()

    def _alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def kill(self):
        p, self.proc = self.proc, None
        if p is not None:
            try:
                os.killpg(p.pid, 9)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=2)
            except Exception:
                pass

    def _reader(self, proc, token):
        done = f"::done:{token}:"
        for line in iter(proc.stdout.readline, ""):
            cur = self.cur
            if cur is None:
                continue
            if line.startswith(done):
                rc, _, cwd = line[len(done):].rstrip("\n").partition(" ")
                try:
                    cur.rc = int(rc)
                except ValueError:
                    cur.rc = -1
                cur.cwd = cwd or None
                cur.done.set()
                continue
            s = line.lstrip()
            if s.startswith(sandbox.MARKER):
                if cur.on_say:
                    cur.on_say(s[len(sandbox.MARKER):])
                continue
            cur.add(line)
        if self.proc is proc:  # shell exited (user ran `exit`, was OOM-killed...)
            cur = self.cur
            if cur is not None:
                cur.eof = True
                cur.done.set()

    # ---- running commands ---------------------------------------------------------------
    def run(self, command: str, timeout: int, on_say=None, cancel: threading.Event | None = None,
            cwd: str | None = None) -> dict:
        with self.lock:
            self.last_used = time.time()
            self.restarted = False
            if not self._alive():
                self._spawn()
                self.restarted = True
            if cwd and cwd != self.cwd:
                command = f"cd {shlex.quote(cwd)} || {{ echo 'cd failed: {cwd}'; false; }}\n" + command
            cap = _Capture(on_say)
            self.cur = cap
            b64 = base64.b64encode(command.encode()).decode()
            script = (f"eval \"$(printf %s '{b64}' | base64 -d)\" </dev/null; __rc=$?; "
                      f"printf '\\n::done:{self.token}:%s %s\\n' \"$__rc\" \"$PWD\"\n")
            t0 = time.monotonic()
            try:
                self.proc.stdin.write(script)
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                self.kill()
                self._spawn()
                self.restarted = True
                self.cur = cap
                self.proc.stdin.write(script)
                self.proc.stdin.flush()
            deadline = t0 + timeout
            timed_out = cancelled = False
            while not cap.done.wait(0.1):
                if cancel is not None and cancel.is_set():
                    cancelled = True
                    break
                if time.monotonic() > deadline:
                    timed_out = True
                    break
            self.cur = None
            if timed_out or cancelled or cap.eof:
                rc = None if (timed_out or cancelled) else (self.proc.poll() if self.proc else None)
                self.kill()
                self.restarted = True  # next call starts clean in the last known directory
            else:
                rc = cap.rc
                if cap.cwd:
                    self.cwd = cap.cwd
            return {"output": cap.text(), "returncode": rc, "cwd": self.cwd, "timed_out": timed_out,
                    "cancelled": cancelled, "shell_exited": cap.eof, "seconds": round(time.monotonic() - t0, 2)}


_sessions: dict[str, Session] = {}
_guard = threading.Lock()


def _key(chat_id) -> str:
    return f"{chat_id}:{'u' if access.unrestricted() else 's'}"


def get(chat_id, base: Path) -> Session:
    key = _key(chat_id)
    with _guard:
        _reap_locked()
        s = _sessions.get(key)
        if s is None or s.base != base:
            s = _sessions[key] = Session(base)
        return s


def _reap_locked():
    now = time.time()
    for key, s in list(_sessions.items()):
        if now - s.last_used > SHELL_IDLE_SECONDS and s.lock.acquire(blocking=False):
            try:
                s.kill()
                del _sessions[key]
            finally:
                s.lock.release()


def reset(chat_id) -> None:
    with _guard:
        victims = [_sessions.pop(k) for k in (f"{chat_id}:s", f"{chat_id}:u") if k in _sessions]
    for s in victims:
        s.kill()


def shutdown_all() -> None:
    with _guard:
        sessions = list(_sessions.values())
        _sessions.clear()
    for s in sessions:
        s.kill()


def run_command(chat_id, base: Path, command: str, timeout: int = 60, on_say=None, cancel=None, cwd=None) -> dict:
    """Helper for tools that need a shell result (project checks, git...). Falls back to a one-shot process."""
    if AVAILABLE:
        return get(chat_id, base).run(command, timeout, on_say=on_say, cancel=cancel, cwd=cwd)
    res = sandbox.run(command, shell=True, cwd=Path(cwd) if cwd else base, timeout=timeout, on_say=on_say)
    return {"output": (res["stdout"] + res["stderr"]).strip(), "returncode": res["returncode"], "cwd": str(cwd or base),
            "timed_out": res["timed_out"], "cancelled": False, "shell_exited": False, "seconds": None}
