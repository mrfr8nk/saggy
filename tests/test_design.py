import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from agent import builder, procs, skills as _skills  # noqa: F401
from agent.templates import TEMPLATES
from agent.tools import preview
from agent.workspace import chat_dir

ROOT = Path(__file__).resolve().parents[1]
HAS_PW = subprocess.run([sys.executable, "-c", "import playwright"], capture_output=True).returncode == 0


def test_design_skills_have_frontmatter():
    for n in ("web-design", "react-vite", "design-review", "react-bits"):
        t = (ROOT / "skills" / n / "SKILL.md").read_text()
        m = re.match(r"---\nname: (.+)\ndescription: (.+)\n---", t)
        assert m and m.group(1).strip() == n and len(m.group(2)) > 40


def test_react_template_static_integrity():
    t = TEMPLATES["react-vite"]
    files = t["files"]
    pkg = json.loads(files["package.json"])
    declared = set(pkg["dependencies"]) | set(pkg["devDependencies"])
    for path, src in files.items():
        if not path.startswith("src/") or not path.endswith((".ts", ".tsx")):
            continue
        for spec in re.findall(r"""from\s+['"]([^'"]+)['"]|^import\s+['"]([^'"]+)['"]""", src, re.M):
            spec = spec[0] or spec[1]
            if spec.startswith("@/"):
                base = "src/" + spec[2:]
                assert any(f"{base}{e}" in files for e in (".ts", ".tsx", ".css", "/index.ts")) or base in files, (path, spec)
            elif spec.startswith("."):
                base = (Path(path).parent / spec).as_posix()
                base = re.sub(r"[^/]+/\.\./", "", base)
                assert any(f"{base}{e}" in files for e in (".ts", ".tsx", ".css", "")), (path, spec)
            elif not spec.startswith("node:"):
                parts = spec.split("/")
                name = "/".join(parts[:2]) if spec.startswith("@") else parts[0]
                assert name in declared, (path, spec)
    for path, src in files.items():
        if path.endswith(".json"):
            json.loads(src)
    assert "__TITLE__" in files["index.html"] and t["token"] == "__TITLE__"


def test_new_react_project(chat):
    r = builder.new("Acme Studio", "react-vite")
    assert r["ok"] and r["install"].startswith("npm install")
    p = chat_dir() / "projects" / "acme-studio"
    assert "Acme Studio" in (p / "index.html").read_text()
    assert "__TITLE__" not in (p / "src" / "site.ts").read_text()
    assert "5173" in (p / "vite.config.ts").read_text()


BAD = "<html><body><div style='width:900px;color:#ccc;background:#fff;font-size:10px'>hello<img src=x.png><button></button>" \
      "<input></div><h1>a</h1><h1>b</h1></body></html>"
GOOD = ("<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>Good</title><meta name=description content=d><style>body{font:18px/1.6 system-ui;color:#17140f;background:#faf8f5;margin:0}"
        "h1{font-size:44px}a{display:inline-flex;min-height:48px;min-width:48px;align-items:center}p{max-width:60ch}</style></head>"
        "<body><main><h1>Clear heading</h1><p>Readable paragraph text.</p><a href=#x>Contact us</a></main></body></html>")


@pytest.mark.skipif(not HAS_PW, reason="playwright missing")
def test_design_review_flags_bad_and_passes_good(chat):
    d = chat_dir()
    (d / "bad.html").write_text(BAD)
    (d / "good.html").write_text(GOOD)
    bad = preview.run({"action": "review", "file": "bad.html"})
    good = preview.run({"action": "review", "file": "good.html"})
    assert bad["ok"] and good["ok"], (bad, good)
    text = json.dumps(bad["issues"])
    for needle in ("Horizontal scroll", "contrast", "<h1>", "alt", "tap targets"):
        assert needle in text, (needle, text)
    assert good["automated_score"] >= 90, good["issues"]
    assert good["automated_score"] > bad["automated_score"] + 30
    assert (chat_dir() / bad["screenshots"]["mobile"]).is_file() or Path(bad["screenshots"]["mobile"]).exists()
    assert "critique_prompt" in good


def test_react_bits_ready():
    files = TEMPLATES["react-vite"]["files"]
    cj = json.loads(files["components.json"])
    assert cj["aliases"]["utils"] == "@/lib/cn" and "src/lib/cn.ts" in files
    assert "export function cn" in files["src/lib/cn.ts"]
    body = (ROOT / "skills" / "react-bits" / "SKILL.md").read_text()
    for n in ("SplitText", "Aurora", "SpotlightCard", "reactbits.dev/r/"):
        assert n in body
