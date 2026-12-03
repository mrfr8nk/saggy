"""Client side of the web agent: one browser worker subprocess per chat (and per access mode), JSON-lines protocol.

The worker is started the same way as shell commands: unprivileged user + clean environment (see sandbox.py), so a
malicious page can't reach the bot's API keys. Idle workers are closed after BROWSER_IDLE_SECONDS. A hung command
or /stop kills the worker; the next call starts a fresh one with the same cookies (storage state is saved on disk).
"""
import atexit
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from agent import access, cancel, procs, sandbox
from agent.workspace import share_upwards
from settings import BROWSER_IDLE_SECONDS, SANDBOX_GID, SANDBOX_UID

WORKER = Path(__file__).with_name("browser_worker.py")


class BrowserSession:
    def __init__(self, chat_id, base: Path):
        self.chat_id, self.base = chat_id, base
        self.proc: subprocess.Popen | None = None
        self.lines: queue.Queue = queue.Queue()
        self.lock = threading.Lock()
        self.last_used = time.time()
        self.unrestricted = access.unrestricted()

    def _dirs(self):
        d = {"state": self.base / ".agent" / "browser" / "state.json", "downloads": self.base / "downloads",
             "shots": self.base / "screenshots"}
        for p in (d["state"].parent, d["downloads"], d["shots"]):
            p.mkdir(parents=True, exist_ok=True)
            share_upwards(p)
        return d

    def _start(self):
        d = self._dirs()
        drop = {"user": SANDBOX_UID, "group": SANDBOX_GID or SANDBOX_UID, "extra_groups": []} if sandbox.dropping() else {}
        self.proc = subprocess.Popen(
            [sys.executable, "-I", str(WORKER), str(d["state"]), str(d["downloads"]), str(d["shots"]), "1" if self.unrestricted else "0"],
            cwd=self.base, env=sandbox.clean_env(self.base), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True, **drop)
        self.lines = queue.Queue()
        threading.Thread(target=self._pump, args=(self.proc, self.lines), daemon=True).start()

    @staticmethod
    def _pump(proc, q):
        for line in iter(proc.stdout.readline, ""):
            q.put(line)
        q.put(None)

    def quit(self):
        """Graceful shutdown: lets the worker save cookies first (falls back to kill)."""
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                p.stdin.write('{"cmd": "quit"}\n')
                p.stdin.flush()
                p.wait(timeout=4)
            except Exception:
                pass
        self.kill()

    def kill(self):
        p, self.proc = self.proc, None
        if p is not None:
            try:
                os.killpg(p.pid, 9)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                p.wait(timeout=2)
            except Exception:
                pass

    def call(self, cmd: dict, timeout: float = 60) -> dict:
        with self.lock:
            self.last_used = time.time()
            if self.proc is None or self.proc.poll() is not None:
                self.kill()
                self._start()
            cmd = {**cmd, "ports": sorted(procs.known_ports(self.chat_id))}
            try:
                self.proc.stdin.write(json.dumps(cmd) + "\n")
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                self.kill()
                return {"ok": False, "error": "Browser crashed; try again (a fresh one will start)."}
            deadline, flag = time.monotonic() + timeout, cancel.flag(self.chat_id)
            while True:
                try:
                    line = self.lines.get(timeout=0.25)
                except queue.Empty:
                    if flag.is_set():
                        self.kill()
                        return {"ok": False, "error": "Stopped by the user (/stop)"}
                    if time.monotonic() > deadline:
                        self.kill()
                        return {"ok": False, "error": f"Browser step timed out after {int(timeout)}s; it was restarted "
                                                      "(cookies kept, current page lost). Re-open the page."}
                    continue
                if line is None:
                    self.kill()
                    return {"ok": False, "error": "Browser process exited (is Playwright + Chromium installed?). "
                                                  "Fix: pip install playwright && playwright install chromium"}
                try:
                    return json.loads(line)
                except ValueError:
                    continue


_sessions: dict[str, BrowserSession] = {}
_guard = threading.Lock()


def get(chat_id, base: Path) -> BrowserSession:
    key = f"{chat_id}:{'u' if access.unrestricted() else 's'}"
    with _guard:
        now = time.time()
        for k, s in list(_sessions.items()):
            if now - s.last_used > BROWSER_IDLE_SECONDS and s.lock.acquire(blocking=False):
                try:
                    s.quit()
                    del _sessions[k]
                finally:
                    s.lock.release()
        s = _sessions.get(key)
        if s is None:
            s = _sessions[key] = BrowserSession(chat_id, base)
        return s


def close(chat_id) -> None:
    with _guard:
        victims = [_sessions.pop(k) for k in (f"{chat_id}:s", f"{chat_id}:u") if k in _sessions]
    for s in victims:
        s.quit()


def shutdown_all():
    for s in list(_sessions.values()):
        s.quit()


atexit.register(shutdown_all)
