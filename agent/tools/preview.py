import sys
import time
from pathlib import Path

from agent import procs, sandbox
from agent.workspace import chat_dir, rel, resolve, share_upwards
from context import current_chat_id

from .base import schema

SHOT = Path(__file__).resolve().parents[1] / "shot.py"
SCHEMA = schema(
    "preview",
    "Show the user a running app. action=link: public https URL for a server started with `process` (expires in about an hour; "
    "tell the user it is public). action=screenshot: PNG of the running app (or of a workspace .html file via `file`) so YOU can "
    "check the UI visually (use analyze_file on the PNG) and/or send it to the user (send=true). Also reports JavaScript errors. "
    "action=stop_link: close the public URL.",
    {"action": {"type": "string", "enum": ["link", "screenshot", "stop_link"]},
     "name": {"type": "string", "description": "Process name (from `process`). Default: the newest server."},
     "path": {"type": "string", "description": "URL path to open, e.g. /about (default /)."},
     "file": {"type": "string", "description": "Workspace .html file to screenshot instead of a server."},
     "width": {"type": "integer"}, "height": {"type": "integer"}, "full_page": {"type": "boolean"},
     "send": {"type": "boolean", "description": "Also send the screenshot to the user."}},
    ["action"],
)


def run(args):
    chat_id, a = current_chat_id.get(), args.get("action")
    name = args.get("name")
    if a == "link":
        if not name:
            names = [p["name"] for p in procs.listing(chat_id) if p["running"] and p["port"]]
            if not names:
                return {"error": "No running server. Start one with process(action=start) first."}
            name = names[-1]
        return procs.tunnel(chat_id, chat_dir(), name)
    if a == "stop_link":
        return _stop_link(chat_id, name)
    if a != "screenshot":
        return {"error": "action must be link, screenshot or stop_link"}

    if args.get("file"):
        f = resolve(args["file"])
        if not f.is_file():
            return {"error": f"File not found: {args['file']}"}
        url = f.as_uri()
    else:
        port = procs.port_of(chat_id, name)
        if not port:
            return {"error": "No running server to capture. Start one with `process`, or pass `file` for a static .html."}
        path = "/" + (args.get("path") or "").lstrip("/")
        url = f"http://127.0.0.1:{port}{path}"
    out_dir = chat_dir() / "screenshots"
    out_dir.mkdir(exist_ok=True)
    share_upwards(out_dir)
    out = out_dir / f"shot_{int(time.time())}.png"
    w, h = max(320, min(int(args.get("width") or 1280), 2400)), max(240, min(int(args.get("height") or 800), 2400))
    res = sandbox.run([sys.executable, "-I", str(SHOT), url, str(out), str(w), str(h), "1" if args.get("full_page") else "0"],
                      shell=False, cwd=chat_dir(), timeout=60)
    text = (res["stdout"] + res["stderr"]).strip()
    if res["returncode"] == 3 or "NO_BROWSER" in text:
        return {"error": "No headless browser available (install Playwright+Chromium or chromium). Fall back to the public link "
                         "or an export zip."}
    if res["returncode"] != 0 or not out.is_file():
        return {"error": "Screenshot failed", "detail": text[-500:]}
    out_info = {"ok": True, "screenshot": rel(out), "detail": text[-300:]}
    if args.get("send"):
        from . import send_media

        out_info["sent"] = send_media.run({"media_type": "image", "data": rel(out), "caption": args.get("caption") or ""}).get("ok", False)
    return out_info


def _stop_link(chat_id, name):
    t = procs._tunnels.get(str(chat_id), {})
    for n in ([name] if name else list(t)):
        i = t.pop(n, None)
        if i:
            procs._kill(i["popen"].pid)
    return {"ok": True}


TOOLS = {"preview": (SCHEMA, run)}
