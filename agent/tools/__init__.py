"""Tool registry: built-in tools plus agent-created custom tools (reloaded on every model call)."""
from agent import mcp
from . import (analyze_file, ask_tool, browser_tool, delegate, files, meowdl, notes_tool, plan_tool, preview, process_tool, project, schedule_tool, search,
               send_media, shell, skills_tool, tool_builder, web)

BUILTIN: dict = {}
for _m in (plan_tool, ask_tool, delegate, shell, files, search, process_tool, project, preview, browser_tool, notes_tool, schedule_tool, web, send_media,
           analyze_file, skills_tool, tool_builder, meowdl):
    BUILTIN.update(_m.TOOLS)

# Read-only tools with no ordering dependency: when the model asks for several in one step they run concurrently.
PARALLEL_SAFE = {"read_file", "list_files", "grep", "glob", "web_search", "web_fetch", "analyze_file", "download_file"}


# ---- per-request tool selection: fewer schema tokens per model call = faster, cheaper steps -------------------------------
import re as _re

CORE = {"update_plan", "ask_user", "delegate", "shell", "read_file", "write_file", "edit_file", "list_files", "grep", "glob",
        "web_search", "web_fetch", "send_media", "analyze_file", "notes", "load_skill"}
GROUPS = [
    ({"project", "process", "preview"}, _re.compile(r"build|app\b|apps\b|site|page|server|flask|fastapi|express|node|api\b|project|deploy|preview|"
                                                  r"screenshot|html|css|front.?end|back.?end|bot\b|game|dashboard|landing|website|run |localhost|port|"
                                                  r"template|scaffold|zip|export|react|vite|tailwind|tanstack|next\.?js|design|redesign|\bui\b|\bux\b|component|frontend|figma|layout", _re.I)),
    ({"browser"}, _re.compile(r"brows|website|web ?site|site|url|https?:|www\.|\.com|\.co\b|\.org|\.net|\.io|\.zw|click|log ?in|sign ?(in|up)|form|"
                              r"fill|scrape|page|portal|account|checkout|audit|seo|open |visit|go to|navigate|login|web", _re.I)),
    ({"schedule"}, _re.compile(r"remind|schedul|every |daily|weekly|later|tomorrow|tonight|alarm|in \d+ ?(m|min|h|hour)|at \d|recurr|repeat", _re.I)),
    ({"create_tool", "list_custom_tools", "delete_tool", "meowdl_download"}, _re.compile(r"tool|automat|download|meow|custom|capabilit|plugin", _re.I)),
]


def select(text: str, recent_tools=()) -> set[str]:
    """Names of the built-in tools to offer for this request (everything is still executable if the model asks for it)."""
    names = set(CORE) | set(recent_tools)
    for group, rx in GROUPS:
        if rx.search(text or ""):
            names |= group
    return names


def schemas_for(text: str, recent_tools=()) -> list[dict]:
    wanted = select(text, recent_tools)
    custom = tool_builder.custom_schemas()
    return ([s for n, (s, _) in BUILTIN.items() if n in wanted] + [s for n, s in custom.items() if n not in BUILTIN]
            + list(mcp.schemas().values()))


def schemas() -> list[dict]:
    custom = tool_builder.custom_schemas()
    return [s for s, _ in BUILTIN.values()] + [s for n, s in custom.items() if n not in BUILTIN] + list(mcp.schemas().values())


def names() -> dict:
    return {"builtin": list(BUILTIN), "custom": [n for n in tool_builder.custom_schemas() if n not in BUILTIN], "mcp": list(mcp.schemas())}


def execute(name: str, args: dict):
    if mcp.is_mcp(name):
        return mcp.call(name, args)
    if name in BUILTIN:
        return BUILTIN[name][1](args)
    if name in tool_builder.custom_schemas():
        return tool_builder.run_custom(name, args)
    return {"error": f"TOOL NOT FOUND: {name}. Use create_tool if you need this capability."}
