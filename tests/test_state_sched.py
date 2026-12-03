import time

import pytest

from agent import scheduler, state
from agent.tools import notes_tool, plan_tool, schedule_tool


def test_plan_roundtrip(chat):
    plan_tool.run({"tasks": [{"text": "a", "status": "done"}, {"text": "b", "status": "doing"}, "c", {"text": "", "status": "done"}]})
    assert [t["status"] for t in state.get_plan()] == ["done", "doing", "pending"]
    assert state.render_plan().startswith("📋 Plan 1/3")
    assert len(state.unfinished()) == 2


def test_notes(chat):
    notes_tool.run({"action": "append", "text": "stack: flask"})
    notes_tool.run({"action": "append", "text": "port: $PORT"})
    assert "flask" in notes_tool.run({"action": "read"})["notes"]
    notes_tool.run({"action": "replace", "text": "fresh"})
    assert state.get_notes() == "fresh"


def test_parse_when():
    assert 590 < scheduler.parse_when("in 10m") - time.time() < 610
    assert scheduler.parse_duration("2h") == 7200 and scheduler.parse_duration("nonsense") is None
    assert scheduler.parse_when("2099-01-01 09:00") > time.time()
    with pytest.raises(ValueError):
        scheduler.parse_when("whenever")


def test_schedule_flow(chat):
    r = schedule_tool.run({"action": "add", "when": "in 1m", "text": "stretch", "every": "1h"})
    assert r["id"] and len(schedule_tool.run({"action": "list"})["scheduled"]) == 1
    assert scheduler.due_now(time.time()) == []
    due = scheduler.due_now(time.time() + 120)
    assert due[0][1] == chat and due[0][2] == "stretch"
    assert len(scheduler.listing(chat)) == 1                      # recurring: moved forward, not deleted
    assert schedule_tool.run({"action": "cancel", "id": r["id"]})["ok"]
    assert "error" in schedule_tool.run({"action": "add", "when": "in 1m", "text": "x", "every": "5s"})
    assert "error" in schedule_tool.run({"action": "add", "when": "2001-01-01 00:00", "text": "x"})
    one = schedule_tool.run({"action": "add", "when": "in 1m", "text": "once"})
    scheduler.due_now(time.time() + 120)
    assert scheduler.listing(chat) == []                           # one-off: deleted after firing
    assert one["id"]
