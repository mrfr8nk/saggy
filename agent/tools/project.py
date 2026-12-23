from agent import builder
from agent.templates import TEMPLATES

from .base import schema

SCHEMA = schema(
    "project",
    "App builder workspace. Projects live in projects/<name>/ with git history. Actions: "
    "templates (list) | new (name, template, description: scaffolds files, git init, becomes active) | open (name) | list | "
    "info (tree + commands + git) | check (runs the tests/syntax check) | snapshot (git commit checkpoint; do it before risky edits "
    "and after each working milestone) | history | restore (ref: roll files back to a snapshot, safe) | export (zip for delivery) | "
    f"deploy_files (target docker|render: writes Dockerfile/render.yaml). Templates: {', '.join(TEMPLATES)}. "
    "Edit files with write_file/edit_file using paths like projects/<name>/app.py, run commands with `shell`, servers with `process`.",
    {"action": {"type": "string", "enum": ["templates", "new", "open", "list", "info", "check", "snapshot", "history", "restore",
                                           "export", "deploy_files"]},
     "name": {"type": "string", "description": "Project name (default: the active project for actions other than new/open)."},
     "template": {"type": "string", "enum": list(TEMPLATES)},
     "description": {"type": "string"},
     "message": {"type": "string", "description": "Snapshot message."},
     "ref": {"type": "string", "description": "Git ref/hash for restore."},
     "target": {"type": "string", "enum": ["docker", "render"]}},
    ["action"],
)


def run(args):
    a, name = args.get("action"), args.get("name")
    try:
        if a == "templates":
            return {"templates": {k: v["description"] for k, v in TEMPLATES.items()}}
        if a == "new":
            if not name:
                return {"error": "new needs a name"}
            return builder.new(name, args.get("template") or "static", args.get("description") or "")
        if a == "open":
            return builder.open_(name or "")
        if a == "list":
            return builder.list_()
        if a == "info":
            return builder.info(name)
        if a == "check":
            return builder.check(name)
        if a == "snapshot":
            return builder.snapshot(args.get("message") or "checkpoint", name)
        if a == "history":
            return builder.history(name)
        if a == "restore":
            return builder.restore(args.get("ref") or "", name)
        if a == "export":
            return builder.export(name)
        if a == "deploy_files":
            return builder.deploy_files(args.get("target") or "docker", name)
    except ValueError as e:
        return {"error": str(e)}
    return {"error": f"Unknown action '{a}'"}


TOOLS = {"project": (SCHEMA, run)}
