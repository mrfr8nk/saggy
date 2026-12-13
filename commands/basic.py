from agent import access, browser as browser_mod, builder, cancel, clitools, core, memory, procs, scheduler, shellsession, skills, state, tools
from agent.workspace import chat_dir
from context import current_chat_id
from settings import BOT_NAME

HELP = f"""**{BOT_NAME}**: an AI agent and app builder, on WhatsApp.

Just talk to me, or send photos, documents, PDFs or voice notes. I plan the work, run code, test it and send you the result.

**Build things:** "build me a landing page for my bakery", "make a Flask API for todos", "create a WhatsApp bot that ...". I write the code, run it, check it with a screenshot, and give you a live link or a zip.

Send **menu** for a tap-able list of everything below. Commands:
/help: this message
/menu: tap-able list of commands
/stop (or just "stop"): interrupt what I'm doing right now
/plan: my current checklist
/projects: your projects
/ps: running servers and links
/tasks: reminders and scheduled tasks
/notes: what I remember about this chat's work
/mode: owner only: switch between sandboxed and unrestricted access
/id: show your WhatsApp id
/reset: forget this chat's conversation (files, projects and notes are kept)
/tools: my tools   /skills: my skills
/agent <text>: force the full agent
/gemini <text>: chat with Gemini directly"""


def start(message):
    return f"Hi {message.from_user.first_name}! I'm {BOT_NAME}. Send a task, a photo, a file or a voice note. Tap *Menu* to see what I can do."


def help_cmd(message):
    return HELP


def reset(message):
    memory.clear(message.chat.id)
    shellsession.reset(message.chat.id)
    browser_mod.close(message.chat.id)
    return "Conversation cleared. (Files, projects and notes were kept.)"


def _in_chat(message, fn):
    token = current_chat_id.set(message.chat.id)
    try:
        return fn()
    finally:
        current_chat_id.reset(token)


def stop_cmd(message):
    cancel.request(message.chat.id)
    return "🛑 Stopping. I'll halt after the current step."


def plan_cmd(message):
    return _in_chat(message, lambda: state.render_plan() or "No plan yet.")


def notes_cmd(message):
    return _in_chat(message, lambda: state.get_notes() or "No notes yet.")


def projects_cmd(message):
    def go():
        rows = builder.list_()["projects"]
        return "\n".join(f"- **{p['name']}** ({p['template'] or 'custom'}){' ← active' if p['active'] else ''}, edited {p['modified']}"
                         for p in rows) or "No projects yet. Ask me to build something."
    return _in_chat(message, go)


def ps_cmd(message):
    rows = procs.listing(message.chat.id)
    return "\n".join(f"- **{r['name']}**: {'running' if r['running'] else 'stopped'}, port {r['port']}, {r['uptime_s'] // 60} min"
                     + (f"\n  {r['public_url']}" if r['public_url'] else "") for r in rows) or "No background processes."


def tasks_cmd(message):
    rows = scheduler.listing(message.chat.id)
    return "\n".join(f"- #{r['id']} {r['when']} [{r['mode']}]{' every ' + str(int(r['every_s'])) + 's' if r['every_s'] else ''}: {r['text']}"
                     for r in rows) or "Nothing scheduled."


def tools_cmd(message):
    t = tools.names()
    custom = ", ".join(f"`{n}`" for n in t["custom"]) or "none yet"
    have, missing = clitools.summary()
    cli = f"\n**CLI:** {', '.join(have)}" + (f"\n**Missing CLI:** {', '.join(missing)}" if missing else "")
    return "**Built-in:** " + ", ".join(f"`{n}`" for n in t["builtin"]) + f"\n**Created by me:** {custom}" + cli + f"\n**Routing:** {core.STATS['fast']} quick, {core.STATS['escalated']} escalated, {core.STATS['full']} full agent; {core.STATS['tool_calls']} tool calls, {core.STATS['parallel_batches']} parallel batches (since restart)"


def skills_cmd(message):
    s = skills.list_skills()
    return "\n".join(f"- **{x['name']}**: {x['description'][:140]}" for x in s) or "No skills installed."


def id_cmd(message):
    u = message.from_user
    role = "owner" if access.is_owner(u.id) else "regular user"
    out = f"Your WhatsApp id: `{u.id}` ({role})"
    if not access.is_owner(u.id):
        out += "\nTo make yourself the owner, put this id in the OWNER_IDS environment variable (digits only, with country code) and restart."
    return out


def mode_cmd(message):
    """Owner only. /mode -> status, /mode sandbox, /mode unrestricted."""
    uid = message.from_user.id
    if not access.is_owner(uid):
        return ("Only the bot owner can use /mode. " + (f"Your id is `{uid}`; add it to OWNER_IDS to become the owner."
                                                          if not __import__("settings").OWNER_IDS else ""))
    arg = (message.text or "").partition(" ")[2].strip().lower()
    if arg in ("sandbox", "sandboxed", "safe", "off"):
        access.set_enabled(False)
        shellsession.reset(message.chat.id)
        return "🔒 **Sandboxed**: workspace-only files, unprivileged commands, guarded shell."
    if arg in ("unrestricted", "full", "on", "unsafe"):
        access.set_enabled(True)
        shellsession.reset(message.chat.id)
        return ("🔓 **Unrestricted** for your messages: any path, any command as the bot's user with the bot's environment, "
                "browser may reach internal addresses and run JS. Other people (e.g. in groups) stay sandboxed. "
                "Catastrophic commands (wiping the disk, formatting, shutdown) still ask for confirmation. `/mode sandbox` to lock again.")
    now = "🔓 unrestricted" if access.enabled() else "🔒 sandboxed"
    return f"Access mode: {now}\nUsage: `/mode sandbox` or `/mode unrestricted` (applies to the owner's messages only)."
