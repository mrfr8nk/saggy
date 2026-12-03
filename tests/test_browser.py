import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from agent import browser, procs
from agent.tools import browser_tool
from agent.workspace import chat_dir

SITE = Path(__file__).parent / "fixtures" / "site.py"

pytestmark = pytest.mark.skipif(
    subprocess.run([sys.executable, "-c", "import playwright"], capture_output=True).returncode != 0, reason="playwright missing")


@pytest.fixture()
def site(chat):
    r = procs.start(chat, chat_dir(), "site", f"python3 {SITE} {{PORT}}", chat_dir(), wait=5)
    assert r["ready"], r
    yield r["local_url"]
    browser.close(chat)


def B(**kw):
    return browser_tool.run(kw)


def ref(snapshot: str, label: str) -> int:
    for line in snapshot.splitlines():
        if label in line and line.startswith("["):
            return int(line[1:line.index("]")])
    raise AssertionError(f"{label!r} not in snapshot:\n{snapshot}")


def test_open_and_snapshot(site):
    r = B(action="open", url=site)
    assert r["title"] == "Test Shop" and "link \"About us\"" in r["snapshot"]
    assert 'input(email) "Email"' in r["snapshot"] and "untrusted" in r["snapshot"]
    assert "boom from test page" in " ".join(r["js_errors"])


def test_click_runs_javascript(site):
    s = B(action="open", url=site)["snapshot"]
    r = B(action="click", ref=ref(s, "Say hi"))
    assert "Hello from JS" in r["snapshot"]


def test_login_flow_and_cookie_persistence(site, chat):
    s = B(action="open", url=site)["snapshot"]
    bad = B(action="fill", fields=[{"ref": ref(s, "Email"), "value": "a@b.co"}, {"ref": ref(s, "Password"), "value": "nope"}],
            submit_ref=ref(s, "Sign in"))
    assert "Wrong password" in bad["snapshot"]
    s = B(action="open", url=site)["snapshot"]
    ok = B(action="fill", fields=[{"ref": ref(s, "Email"), "value": "a@b.co"}, {"ref": ref(s, "Password"), "value": "secret"},
                                 {"ref": ref(s, "Remember me"), "value": True}, {"ref": ref(s, "Free"), "choose": "pro"}],
           submit_ref=ref(s, "Sign in"))
    assert "Welcome back" in ok["snapshot"] and ok["url"].endswith("/dash")
    browser.close(chat)                                           # worker dies, cookies are on disk
    assert "Welcome back" in B(action="open", url=site + "/dash")["snapshot"]


def test_type_submit_and_text_click(site):
    s = B(action="open", url=site)["snapshot"]
    B(action="type", ref=ref(s, "Password"), text="secret")
    r = B(action="click", text="Sign in")
    assert "Welcome back" in r["snapshot"]


def test_bad_ref_returns_page_state_not_crash(site):
    B(action="open", url=site)
    r = B(action="click", ref=999)
    assert "error" in r and "ELEMENTS" in r["snapshot"]


def test_extract(site):
    B(action="open", url=site)
    assert any(l["h"].endswith("/about") for l in B(action="extract", what="links")["links"])
    assert "Test Shop" in B(action="extract", what="text")["text"]


def test_analyze_reports_issues_and_broken_links(site):
    r = B(action="analyze", url=site + "/about")
    issues = " | ".join(r["issues"])
    assert "missing <title>" in issues and "images without alt" in issues and "not served over HTTPS" in issues
    assert any(b["url"].endswith("/missing") and b["status"] == 404 for b in r["links"]["broken"])
    good = B(action="analyze", url=site)
    assert "missing <title>" not in " ".join(good["issues"]) and good["page"]["title"] == "Test Shop"


def test_screenshot(site, chat):
    B(action="open", url=site)
    r = B(action="screenshot")
    assert (chat_dir() / r["screenshot"]).stat().st_size > 1500


def test_ssrf_blocked_in_sandbox(site):
    for url in ("http://169.254.169.254/latest/meta-data", "http://127.0.0.1:9/", "http://localhost:1/", "file:///etc/passwd",
                "http://[::1]:80/", "http://10.0.0.1/"):
        r = B(action="open", url=url)
        assert "Blocked" in r.get("error", "") or "ERR" in r.get("error", "") or "error" in r, (url, r)
    assert B(action="open", url=site)["title"] == "Test Shop"        # but the agent's own server is fine


def test_js_requires_unrestricted(site):
    B(action="open", url=site)
    assert "owner" in B(action="js", code="1+1")["error"]


def test_hung_step_recovers(site, chat):
    B(action="open", url=site)
    s = browser.get(chat, chat_dir())
    r = s.call({"cmd": "wait", "ms": 15000}, timeout=1)
    assert "timed out" in r["error"]
    assert B(action="open", url=site)["title"] == "Test Shop"


def test_unrestricted_browser_allows_js_and_internal_hosts(site, chat, monkeypatch):
    from agent import access
    from context import current_user_id
    monkeypatch.setattr(access, "OWNER_IDS", {"1"})
    access.set_enabled(True)
    tok = current_user_id.set(1)
    try:
        B(action="open", url=site)
        assert B(action="js", code="1+1")["result"] == "2"
        r = B(action="open", url="http://127.0.0.1:9/")            # not blocked by policy: it just fails to connect
        assert "Blocked" not in r.get("error", "")
    finally:
        browser.close(chat)
        current_user_id.reset(tok)
        access.set_enabled(False)
