"""Background processes (dev servers, watchers) and public preview tunnels, per chat.

Servers get a free port in $PORT (`{PORT}` in the command is replaced too), logs go to .agent/logs/<name>.log,
and everything is stopped after BG_TTL_SECONDS or when the bot exits. Tunnels use `cloudflared` quick tunnels
(no account needed) and expire after TUNNEL_TTL_SECONDS.
"""
import atexit
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

from agent import sandbox
from settings import BG_MAX_PER_CHAT, BG_TTL_SECONDS, SANDBOX_GID, SANDBOX_UID, TUNNEL_TTL_SECONDS

_procs: dict[str, dict[str, dict]] = {}     # chat -> name -> info
_tunnels: dict[str, dict[str, dict]] = {}   # chat -> process name -> info
_lock = threading.Lock()
_URL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def _kill(pid: int):
    try:
        os.killpg(pid, signal.SIGTERM)
        time.sleep(0.1)
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _alive(info) -> bool:
    return info["popen"].poll() is None


def _tail(path: Path, n: int = 40, max_chars: int = 4000) -> str:
    try:
        lines = path.read_text(errors="replace").splitlines()[-n:]
    except OSError:
        return ""
    return "\n".join(lines)[-max_chars:]


def _reap():
    now = time.time()
    for chat, d in list(_procs.items()):
        for name, info in list(d.items()):
            if not _alive(info):
                continue
            if now - info["started"] > BG_TTL_SECONDS:
                _kill(info["popen"].pid)
    for chat, d in list(_tunnels.items()):
        for name, info in list(d.items()):
            if now - info["started"] > TUNNEL_TTL_SECONDS or not _alive(info):
                _kill(info["popen"].pid)
                d.pop(name, None)


def _spawn(argv_or_cmd, *, shell: bool, cwd: Path, env: dict, log: Path):
    log.parent.mkdir(parents=True, exist_ok=True)
    fh = open(log, "wb")
    drop = {"user": SANDBOX_UID, "group": SANDBOX_GID or SANDBOX_UID, "extra_groups": []} if sandbox.dropping() else {}
    try:
        return subprocess.Popen(argv_or_cmd, shell=shell, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=fh,
                                stderr=subprocess.STDOUT, start_new_session=True, **drop)
    finally:
        fh.close()


def start(chat_id, base: Path, name: str, command: str, cwd: Path, wait: float = 6.0, with_port: bool = True) -> dict:
    chat = str(chat_id)
    with _lock:
        _reap()
        d = _procs.setdefault(chat, {})
        if name in d and _alive(d[name]):
            return {"error": f"'{name}' is already running (pid {d[name]['popen'].pid}). Stop it first or pick another name."}
        if sum(_alive(i) for i in d.values()) >= BG_MAX_PER_CHAT:
            return {"error": f"Limit of {BG_MAX_PER_CHAT} background processes reached; stop one first."}
        port = free_port() if with_port else None
        env = sandbox.clean_env(base)
        if port:
            env["PORT"] = str(port)
            command = command.replace("{PORT}", str(port))
        log = base / ".agent" / "logs" / f"{name}.log"
        p = _spawn(command, shell=True, cwd=cwd, env=env, log=log)
        d[name] = {"popen": p, "command": command, "port": port, "started": time.time(), "log": log, "cwd": str(cwd)}
    deadline, ready = time.time() + wait, False
    while time.time() < deadline:
        if p.poll() is not None:
            break
        if port and port_open(port):
            ready = True
            break
        time.sleep(0.15)
    out = {"name": name, "pid": p.pid, "port": port, "running": p.poll() is None, "log_tail": _tail(log, 25)}
    if port:
        out["ready"] = ready
        out["local_url"] = f"http://127.0.0.1:{port}"
        if not ready and p.poll() is None:
            out["note"] = "Process is running but the port isn't open yet; check logs in a moment."
    if p.poll() is not None:
        out["error"] = f"Process exited immediately with code {p.returncode}. See log_tail."
    return out


def listing(chat_id) -> list[dict]:
    chat = str(chat_id)
    rows = []
    for name, i in _procs.get(chat, {}).items():
        t = _tunnels.get(chat, {}).get(name)
        rows.append({"name": name, "pid": i["popen"].pid, "running": _alive(i), "port": i["port"],
                     "command": i["command"][:120], "uptime_s": int(time.time() - i["started"]),
                     "public_url": t["url"] if t else None})
    return rows


def logs(chat_id, name: str, lines: int = 60) -> dict:
    i = _procs.get(str(chat_id), {}).get(name)
    if not i:
        return {"error": f"No process named '{name}'", "known": list(_procs.get(str(chat_id), {}))}
    return {"name": name, "running": _alive(i), "returncode": i["popen"].poll(), "log": _tail(i["log"], lines, 8000)}


def stop(chat_id, name: str | None = None) -> dict:
    chat = str(chat_id)
    names = [name] if name else list(_procs.get(chat, {}))
    stopped = []
    for n in names:
        i = _procs.get(chat, {}).pop(n, None)
        if i and _alive(i):
            _kill(i["popen"].pid)
            stopped.append(n)
        t = _tunnels.get(chat, {}).pop(n, None)
        if t:
            _kill(t["popen"].pid)
    return {"stopped": stopped} if stopped or not name else {"error": f"No process named '{name}'"}


def tunnel(chat_id, base: Path, name: str, wait: float = 30.0) -> dict:
    """Public https URL for the server `name` (must be running with a port)."""
    chat = str(chat_id)
    info = _procs.get(chat, {}).get(name)
    if not info or not _alive(info) or not info["port"]:
        return {"error": f"'{name}' is not a running server with a port. Start it with process(action=start) first."}
    old = _tunnels.get(chat, {}).get(name)
    if old and _alive(old):
        return {"url": old["url"], "reused": True, "expires_in_min": max(1, int((TUNNEL_TTL_SECONDS - (time.time() - old["started"])) / 60))}
    exe = shutil.which("cloudflared", path=sandbox.tool_path())
    if not exe:
        return {"error": "cloudflared is not installed here, so no public link is possible. Alternatives: send a screenshot "
                         "(preview action=screenshot) or export the project as a zip (project action=export)."}
    log = base / ".agent" / "logs" / f"tunnel_{name}.log"
    p = _spawn([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{info['port']}"], shell=False, cwd=base,
               env=sandbox.clean_env(base), log=log)
    deadline, url = time.time() + wait, None
    while time.time() < deadline and p.poll() is None:
        m = _URL.search(_tail(log, 200, 20000))
        if m:
            url = m.group(0)
            break
        time.sleep(0.25)
    if not url:
        _kill(p.pid)
        return {"error": "Tunnel did not come up in time.", "log_tail": _tail(log, 10)}
    _tunnels.setdefault(chat, {})[name] = {"popen": p, "url": url, "started": time.time()}
    return {"url": url, "expires_in_min": TUNNEL_TTL_SECONDS // 60,
            "note": "Public link: anyone with it can open the app until it expires. Say so to the user."}


def port_of(chat_id, name: str | None = None) -> int | None:
    d = _procs.get(str(chat_id), {})
    if name:
        i = d.get(name)
        return i["port"] if i and _alive(i) else None
    ports = [i["port"] for i in d.values() if _alive(i) and i["port"]]
    return ports[-1] if ports else None


def known_ports(chat_id) -> set[int]:
    return {i["port"] for i in _procs.get(str(chat_id), {}).values() if _alive(i) and i["port"]}


def shutdown_all():
    for d in list(_procs.values()) + list(_tunnels.values()):
        for i in list(d.values()):
            try:
                _kill(i["popen"].pid)
            except Exception:
                pass


atexit.register(shutdown_all)


def _reaper_loop():
    while True:
        time.sleep(60)
        try:
            with _lock:
                _reap()
        except Exception as e:
            print(f"[procs] reaper error: {e!r}")


threading.Thread(target=_reaper_loop, daemon=True).start()
