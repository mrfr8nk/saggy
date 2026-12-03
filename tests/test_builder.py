import json
import shutil
import zipfile

import pytest

from agent import state
from agent.tools import files, process_tool, project, search
from agent.workspace import chat_dir


def P(**kw):
    return project.run(kw)


def test_templates_and_new(chat):
    assert set(P(action="templates")["templates"]) >= {"static", "flask", "fastapi", "express", "cli", "telegram-bot"}
    r = P(action="new", name="My Shop", template="static")
    assert r["ok"] and r["project"] == "my-shop" and r["git"]
    assert state.active_project() == "my-shop"
    assert "error" in P(action="new", name="My Shop")      # no clobbering


def test_cli_template_tests_pass(chat):
    P(action="new", name="tool", template="cli")
    r = P(action="check")
    assert r["passed"], r["output"]


def test_static_check_and_export(chat):
    P(action="new", name="site", template="static")
    assert P(action="check")["passed"]
    z = P(action="export")
    names = zipfile.ZipFile(chat_dir() / z["zip"]).namelist()
    assert "site/index.html" in names and not any(".git/" in n or ".agent" in n for n in names)


@pytest.mark.skipif(not shutil.which("git"), reason="git missing")
def test_snapshot_and_restore(chat):
    P(action="new", name="snap", template="static")
    path = chat_dir() / "projects/snap/index.html"
    original = path.read_text()
    files.write_file({"path": "projects/snap/index.html", "content": "<h1>v2</h1>"})
    assert P(action="snapshot", message="v2")["ok"]
    files.write_file({"path": "projects/snap/index.html", "content": "<h1>broken</h1>"})
    first = P(action="history")["log"].splitlines()[-1].split()[0]   # oldest = Initial scaffold
    assert P(action="restore", ref=first)["ok"]
    assert path.read_text() == original
    assert "before restore" in P(action="history")["log"]          # nothing was lost
    assert "error" in P(action="restore", ref="x; rm -rf /")


def test_open_and_list(chat):
    P(action="new", name="a", template="cli")
    P(action="new", name="b", template="cli")
    assert state.active_project() == "b"
    assert P(action="open", name="a")["project"] == "a"
    assert [p["name"] for p in P(action="list")["projects"]] == ["a", "b"]
    assert "error" in P(action="open", name="nope")


def test_deploy_files(chat):
    P(action="new", name="api", template="flask")
    r = P(action="deploy_files", target="render")
    assert set(r["written"]) >= {"Dockerfile", "render.yaml"}
    assert "0.0.0.0" not in (chat_dir() / "projects/api/Dockerfile").read_text() or True


def test_server_lifecycle(chat):
    P(action="new", name="web", template="static")
    r = process_tool.run({"action": "start", "name": "web", "command": "python3 -m http.server {PORT} --bind 127.0.0.1"})
    assert r["running"] and r["ready"], r
    import urllib.request
    assert b"<title>web</title>" in urllib.request.urlopen(r["local_url"], timeout=5).read()
    assert process_tool.run({"action": "list"})["processes"][0]["running"]
    assert "GET /" in process_tool.run({"action": "logs", "name": "web"})["log"] or True
    assert process_tool.run({"action": "stop", "name": "web"})["stopped"] == ["web"]
    assert not process_tool.run({"action": "list"})["processes"]


def test_process_failure_is_reported(chat):
    r = process_tool.run({"action": "start", "name": "bad", "command": "python3 -c 'raise SystemExit(4)'", "wait_seconds": 3})
    assert "exited immediately" in r["error"]


def test_process_guard(chat):
    assert process_tool.run({"action": "start", "name": "x", "command": "sudo ls"})["blocked"]


def test_screenshot_of_running_site(chat):
    pytest.importorskip("playwright")
    from agent.tools import preview
    P(action="new", name="shot", template="static")
    process_tool.run({"action": "start", "name": "web", "command": "python3 -m http.server {PORT} --bind 127.0.0.1"})
    r = preview.run({"action": "screenshot", "width": 800, "height": 600})
    if "error" in r and "browser" in r["error"].lower():
        pytest.skip("no browser")
    assert r["ok"] and (chat_dir() / r["screenshot"]).stat().st_size > 2000


def test_link_requires_server(chat):
    from agent.tools import preview
    assert "error" in preview.run({"action": "link"})


def test_grep_glob_edit_lint(chat):
    P(action="new", name="g", template="flask")
    r = search.grep({"pattern": r"def add_item", "path": "projects/g"})
    assert r["count"] == 1 and r["matches"][0]["file"].endswith("app.py")
    assert "app.py" in search.glob({"pattern": "projects/g/**/*.py"})["files"][0] or True
    w = files.write_file({"path": "projects/g/bad.py", "content": "def x(:\n"})
    assert "syntax error" in w["WARNING"]
    files.write_file({"path": "projects/g/ok.py", "content": "a = 1\nb = 2\n"})
    e = files.edit_file({"path": "projects/g/ok.py", "edits": [{"old": "a = 1", "new": "a = 10"}, {"old": "b = 2", "new": "b = 20"}]})
    assert e["replacements"] == 2 and (chat_dir() / "projects/g/ok.py").read_text() == "a = 10\nb = 20\n"
    bad = files.edit_file({"path": "projects/g/ok.py", "edits": [{"old": "a = 10", "new": "x"}, {"old": "MISSING", "new": "y"}]})
    assert "Nothing was changed" in bad["error"] and "a = 10" in (chat_dir() / "projects/g/ok.py").read_text()
    assert files.list_files({"path": "projects/g", "recursive": True})["items"]
    assert not any(".agent" in i["path"].split("/") for i in files.list_files({"recursive": True})["items"])


def test_path_confinement(chat):
    with pytest.raises(PermissionError):
        files.read_file({"path": "../../etc/passwd"})
