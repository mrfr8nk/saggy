"""Project builder: scaffold, inspect, check, snapshot/restore (git), export and deploy files.

Projects live in <chat workspace>/projects/<slug>/ with a small manifest .agent.json (template, install/run/test).
All shell work goes through the chat's persistent shell so cwd/venv/env are shared with the `shell` tool.
"""
import json
import re
import shlex
import time
import zipfile
from pathlib import Path

from agent import cancel, shellsession, state
from agent.templates import DEPLOY, TEMPLATES, render
from agent.workspace import chat_dir, rel, share_upwards
from context import current_chat_id

IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".agent", ".venv", "venv", "dist", ".pytest_cache", ".next", ".cache"}
MANIFEST = ".agent.json"
SLUG = re.compile(r"[^a-z0-9_-]+")


def slug(name: str) -> str:
    s = SLUG.sub("-", (name or "").strip().lower()).strip("-")[:40]
    return s or "project"


def projects_dir() -> Path:
    d = chat_dir() / "projects"
    d.mkdir(exist_ok=True)
    share_upwards(d)
    return d


def project_path(name: str | None = None) -> Path:
    name = slug(name) if name else state.active_project()
    if not name:
        raise ValueError("No active project. Use project(action='new', ...) or project(action='open', name=...).")
    p = projects_dir() / name
    if not p.is_dir():
        raise ValueError(f"No project named '{name}'. Existing: {', '.join(p.name for p in projects_dir().iterdir() if p.is_dir()) or 'none'}")
    return p


def manifest(p: Path) -> dict:
    try:
        return json.loads((p / MANIFEST).read_text())
    except (OSError, ValueError):
        return {}


def sh(command: str, cwd: Path, timeout: int = 120, on_say=None) -> dict:
    chat_id = current_chat_id.get()
    return shellsession.run_command(chat_id, chat_dir(), command, timeout=timeout, cancel=cancel.flag(chat_id),
                                    cwd=str(cwd), on_say=on_say)


def tree(p: Path, depth: int = 3, limit: int = 120) -> list[str]:
    out: list[str] = []

    def walk(d: Path, level: int):
        for c in sorted(d.iterdir(), key=lambda x: (x.is_file(), x.name)):
            if len(out) >= limit:
                return
            if c.name in IGNORE_DIRS or c.name == MANIFEST:
                continue
            out.append("  " * level + c.name + ("/" if c.is_dir() else f"  ({c.stat().st_size}b)"))
            if c.is_dir() and level + 1 < depth:
                walk(c, level + 1)

    walk(p, 0)
    return out


def detect(p: Path) -> dict:
    """Best-effort install/run/test commands for a project that has no (or an old) manifest."""
    m = manifest(p)
    out = {"install": m.get("install"), "run": m.get("run"), "test": m.get("test")}
    pkg = p / "package.json"
    if pkg.is_file():
        try:
            scripts = json.loads(pkg.read_text()).get("scripts", {})
        except ValueError:
            scripts = {}
        out["install"] = out["install"] or "npm install --no-audit --no-fund"
        out["run"] = out["run"] or ("npm start" if "start" in scripts else ("npm run dev -- --host 127.0.0.1 --port {PORT}" if "dev" in scripts else None))
        out["test"] = out["test"] or ("npm test --silent" if "test" in scripts else None)
    if (p / "requirements.txt").is_file():
        out["install"] = out["install"] or "pip install --user -q -r requirements.txt"
    if not out["test"]:
        if (p / "tests").is_dir() or list(p.glob("test_*.py")):
            out["test"] = "python3 -m pytest -q"
        elif list(p.glob("*.py")):
            out["test"] = "python3 -m compileall -q ."
    if not out["run"]:
        if (p / "index.html").is_file():
            out["run"] = "python3 -m http.server {PORT} --bind 127.0.0.1"
        elif (p / "app.py").is_file():
            out["run"] = "python3 app.py"
    return out


# ---- actions --------------------------------------------------------------------------
def new(name: str, template: str = "static", description: str = "") -> dict:
    if template not in TEMPLATES:
        return {"error": f"Unknown template '{template}'", "templates": list(TEMPLATES)}
    s = slug(name)
    p = projects_dir() / s
    if p.exists() and any(p.iterdir()):
        return {"error": f"Project '{s}' already exists. Use action='open' to continue it, or choose another name."}
    t = TEMPLATES[template]
    p.mkdir(parents=True, exist_ok=True)
    for path, content in render(t["files"], name.strip() or s, t.get("token", "{title}")).items():
        f = p / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
    (p / MANIFEST).write_text(json.dumps({"name": s, "template": template, "description": description,
                                          "install": t["install"], "run": t["run"], "test": t["test"],
                                          "created": time.strftime("%Y-%m-%d %H:%M")}, indent=1))
    for f in [p, *p.rglob("*")]:
        share_upwards(f)
    state.set_active_project(s)
    g = sh("git init -q 2>/dev/null && git config user.email agent@local && git config user.name Sagentic && "
           "printf '.agent.json\\nnode_modules/\\n__pycache__/\\n.env\\n.venv/\\n' >> .gitignore && git add -A && "
           "git commit -qm 'Initial scaffold' && echo git-ready", p, 30)
    return {"ok": True, "project": s, "path": rel(p), "template": template, "git": "git-ready" in g["output"],
            "install": t["install"], "run": t["run"], "test": t["test"], "files": tree(p),
            "next": "Run `install` (shell, cwd = project) if set, edit the files, `check`, then process(start) to run it."}


def open_(name: str) -> dict:
    p = project_path(name)
    state.set_active_project(p.name)
    cmds = detect(p)
    return {"ok": True, "project": p.name, "path": rel(p), **cmds, "files": tree(p), "notes": state.get_notes()[:800]}


def list_() -> dict:
    rows = []
    for p in sorted(projects_dir().iterdir()):
        if p.is_dir():
            m = manifest(p)
            rows.append({"name": p.name, "template": m.get("template"), "description": m.get("description", ""),
                         "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime)),
                         "active": p.name == state.active_project()})
    return {"projects": rows, "templates": {k: v["description"] for k, v in TEMPLATES.items()}}


def info(name: str | None = None) -> dict:
    p = project_path(name)
    git = sh("git status --short 2>/dev/null | head -20; echo ---; git log --oneline -n 5 2>/dev/null", p, 15)["output"]
    return {"project": p.name, "path": rel(p), **detect(p), "files": tree(p), "git": git}


def check(name: str | None = None, timeout: int = 180) -> dict:
    p = project_path(name)
    cmd = detect(p)["test"]
    if not cmd:
        return {"error": "No test/check command known. Add tests, or run the code with `shell`."}
    r = sh(cmd, p, timeout)
    return {"passed": r["returncode"] == 0, "command": cmd, "returncode": r["returncode"], "output": r["output"][-5000:],
            "timed_out": r["timed_out"]}


def snapshot(message: str = "checkpoint", name: str | None = None) -> dict:
    p = project_path(name)
    r = sh(f"git rev-parse --git-dir >/dev/null 2>&1 || {{ git init -q && git config user.email agent@local && git config user.name Sagentic; }}; "
           f"git add -A && (git diff --cached --quiet && echo NOCHANGE || git commit -qm {shlex.quote(message[:100])}) && git log --oneline -n 1", p, 30)
    return {"ok": r["returncode"] == 0, "output": r["output"]}


def history(name: str | None = None) -> dict:
    p = project_path(name)
    return {"log": sh("git log --oneline -n 15 2>&1", p, 15)["output"]}


def restore(ref: str, name: str | None = None) -> dict:
    """Roll files back to a snapshot. A safety snapshot is taken first, so nothing is lost."""
    p = project_path(name)
    if not re.fullmatch(r"[A-Za-z0-9_./~^-]{1,60}", ref or ""):
        return {"error": "Invalid ref. Use a hash from action='history'."}
    snapshot("auto: before restore", name)
    r = sh(f"git checkout {ref} -- . && git status --short | head -20", p, 30)
    return {"ok": r["returncode"] == 0, "output": r["output"], "note": "Files match the snapshot; the previous state is still in history."}


def export(name: str | None = None) -> dict:
    p = project_path(name)
    out_dir = chat_dir() / "exports"
    out_dir.mkdir(exist_ok=True)
    share_upwards(out_dir)
    zpath = out_dir / f"{p.name}-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    n = 0
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in p.rglob("*"):
            if f.is_file() and not (set(f.relative_to(p).parts) & IGNORE_DIRS) and f.name != MANIFEST and f.name != ".env":
                z.write(f, Path(p.name) / f.relative_to(p))
                n += 1
    share_upwards(zpath)
    return {"ok": True, "zip": rel(zpath), "files": n, "bytes": zpath.stat().st_size,
            "note": "Send it with send_media(media_type='document', data=<zip>)."}


def deploy_files(target: str, name: str | None = None) -> dict:
    p = project_path(name)
    m = detect(p)
    node = (p / "package.json").is_file()
    written = []
    if target in ("docker", "render"):
        key = "docker-node" if node else "docker-python"
        files = dict(DEPLOY[key])
        if target == "render":
            files.update({k: v.replace("{name}", p.name) for k, v in DEPLOY["render"].items()})
        start = (m.get("run") or "python3 app.py").replace("{PORT}", "$PORT").replace("127.0.0.1", "0.0.0.0")
        for fname, content in files.items():
            f = p / fname
            if f.exists():
                continue
            f.write_text(content.replace("{start}", start), encoding="utf-8")
            share_upwards(f)
            written.append(fname)
        return {"ok": True, "written": written, "note": "Server must bind 0.0.0.0:$PORT in production (adjust code if it hardcodes 127.0.0.1). "
                                                       "Deploying is up to the user: tell them to push to Git and connect it (e.g. Render)."}
    return {"error": "target must be 'docker' or 'render'"}
