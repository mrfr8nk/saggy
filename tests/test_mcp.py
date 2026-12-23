import json
import sys
import time
from pathlib import Path

from agent import mcp, tools
from context import current_user_id

FAKE = Path(__file__).parent / "fixtures" / "mcp_server.py"


def _boot(monkeypatch, tmp_path):
    cfg = tmp_path / "mcp.json"
    cfg.write_text(json.dumps({"mcpServers": {"fake": {"command": sys.executable, "args": [str(FAKE)]}}}))
    monkeypatch.setattr(mcp, "CONFIG", cfg)
    monkeypatch.setattr(mcp, "_started", False)
    monkeypatch.setattr(mcp, "_servers", {})
    mcp.start()
    for _ in range(100):
        if mcp._servers.get("fake") and mcp._servers["fake"].tools:
            break
        time.sleep(0.1)


def test_mcp_tools_for_owner_only(monkeypatch, tmp_path):
    monkeypatch.setattr("agent.access.is_owner", lambda uid: uid == 1)
    _boot(monkeypatch, tmp_path)
    current_user_id.set(1)
    names = [s["function"]["name"] for s in tools.schemas_for("hello")]
    assert "mcp__fake__echo" in names
    assert tools.execute("mcp__fake__echo", {"text": "hi"})["result"] == "echo: hi"
    current_user_id.set(2)                                              # a regular user never sees or runs MCP tools
    assert "mcp__fake__echo" not in [s["function"]["name"] for s in tools.schemas_for("hello")]
    assert "owner" in tools.execute("mcp__fake__echo", {"text": "x"})["error"]
    current_user_id.set(None)
    mcp._servers["fake"].stop()


def test_bad_server_is_skipped(monkeypatch, tmp_path):
    cfg = tmp_path / "mcp.json"
    cfg.write_text(json.dumps({"mcpServers": {"nope": {"command": "/nonexistent/binary"}}}))
    monkeypatch.setattr(mcp, "CONFIG", cfg)
    monkeypatch.setattr(mcp, "_started", False)
    monkeypatch.setattr(mcp, "_servers", {})
    mcp.start()
    time.sleep(1)
    assert mcp.status() and mcp.status()[0]["running"] is False and mcp.status()[0]["error"]
