"""Fast code search: grep (regex, rg when available) and glob."""
import fnmatch
import os
import re
import shutil
import subprocess
from pathlib import Path

from agent import sandbox
from agent.workspace import chat_dir, rel, resolve

from .base import schema

SKIP = {".git", "node_modules", "__pycache__", ".agent", ".venv", "venv", ".cache", ".next", "dist"}
MAX_FILE = 1_000_000


def _walk(root: Path):
    if root.is_file():
        yield root
        return
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            yield Path(dp) / f


def grep(args):
    pattern = args.get("pattern") or ""
    root = resolve(args.get("path") or ".", read_only_ok=True)
    limit = max(1, min(int(args.get("max_results") or 80), 300))
    flags = re.I if args.get("ignore_case") else 0
    try:
        rx = re.compile(pattern, flags)
    except re.error as e:
        return {"error": f"Bad regex: {e}"}
    inc = args.get("include")
    rg = shutil.which("rg", path=sandbox.tool_path())
    results, truncated = [], False
    if rg:
        cmd = [rg, "--line-number", "--no-heading", "--color", "never", "--max-columns", "200", "-m", "20"]
        cmd += (["-i"] if args.get("ignore_case") else []) + sum((["-g", g] for g in ([inc] if inc else [])), [])
        cmd += sum((["-g", f"!{d}"] for d in SKIP), []) + ["-e", pattern, "--", str(root)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, errors="replace")
        for line in r.stdout.splitlines():
            m = re.match(r"(.+?):(\d+):(.*)", line)
            if m:
                results.append({"file": rel(Path(m.group(1))), "line": int(m.group(2)), "text": m.group(3).strip()[:200]})
            if len(results) >= limit:
                truncated = True
                break
    else:
        for f in _walk(root):
            if inc and not fnmatch.fnmatch(f.name, inc):
                continue
            try:
                if f.stat().st_size > MAX_FILE:
                    continue
                with open(f, "rb") as fh:
                    if b"\x00" in fh.read(2048):
                        continue
                for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
                    if rx.search(line):
                        results.append({"file": rel(f), "line": n, "text": line.strip()[:200]})
                        if len(results) >= limit:
                            truncated = True
                            break
            except OSError:
                continue
            if truncated:
                break
    return {"matches": results, "count": len(results), "truncated": truncated}


def glob(args):
    root = resolve(args.get("path") or ".", read_only_ok=True)
    pat = args.get("pattern") or "**/*"
    hits = [p for p in root.glob(pat) if p.is_file() and not (set(p.relative_to(root).parts) & SKIP)]
    hits.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    base = chat_dir()
    return {"files": [rel(p) if base in p.parents else str(p) for p in hits[:300]], "count": len(hits), "truncated": len(hits) > 300}


TOOLS = {
    "grep": (schema("grep", "Regex search across workspace files (fast, skips node_modules/.git). Returns file:line:text. "
                    "Use it to find definitions/usages before editing instead of reading whole files.",
                    {"pattern": {"type": "string"}, "path": {"type": "string", "description": "Dir or file (default workspace root)."},
                     "include": {"type": "string", "description": "Filename glob like *.py"}, "ignore_case": {"type": "boolean"},
                     "max_results": {"type": "integer"}}, ["pattern"]), grep),
    "glob": (schema("glob", "Find files by glob pattern (e.g. projects/app/**/*.js), newest first.",
                    {"pattern": {"type": "string"}, "path": {"type": "string"}}, ["pattern"]), glob),
}
