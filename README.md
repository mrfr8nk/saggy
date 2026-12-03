# Tela v3

## What's new in v3

**Why requests took 2 to 10 minutes, and what changed.** The old loop waited up to 90 s for each model reply and retried
up to 4 times, so one stuck step could burn 6+ minutes, and every step re-sent ~4k tokens of tool schemas.
- Responses are **streamed**: a stalled model is detected after 35 s of silence (`MODEL_IDLE_TIMEOUT`), retries are capped at 2, and one
  step can never exceed 100 s (`MODEL_STEP_BUDGET`). If the provider rejects streaming it falls back automatically.
- Each step sends only the **tools the request needs** (browser/builder/schedule groups are added by keyword or once used), so the
  prompt is smaller. The clock moved to the end of the prompt so the static prefix stays cache-friendly.
- **`delegate`** runs up to 4 sub-agents in parallel (research several sites, build independent parts): wall-clock = slowest, not the sum.
- The status message now shows a live **elapsed timer** and the plan, appears only if the turn takes more than 2.5 s, and the turn
  budget is 10 min (`AGENT_MAX_SECONDS`): it checkpoints and "continue" resumes instead of grinding on silently.

**Owner access control: `/mode`.** Owner-only (ids in `OWNER_IDS`, or the `admins` in config.json; send `/id` to see yours).
- `/mode sandbox` (default): workspace-only files, unprivileged user, stripped environment, guarded shell.
- `/mode unrestricted`: any path, any command as the bot's user with the bot's environment, no guard except catastrophic commands
  (`rm -rf /`, mkfs, shutdown...) which still ask for confirmation, browser may reach internal hosts and run JS.
- It applies **only to messages sent by an owner**. Anyone else (including group members while the owner has it on) stays sandboxed,
  scheduled tasks stay sandboxed, and owner shell sessions are kept separate from sandboxed ones. The setting survives restarts.
- Unrestricted means the agent can read the bot's own secrets (`.env`). Use it deliberately, in a private chat.

**Web agent: `browser` tool.** Real headless Chromium (JavaScript, cookies, logins persist per chat) running in an **isolated subprocess**
(unprivileged user, clean env). The agent reads a numbered list of the page's buttons/links/inputs and acts on them: `open`, `click`, `type`,
`fill` (many fields + submit in one call), `select`, `press`, `scroll`, `extract` (links/text/tables/html), `screenshot`, tabs, downloads.
`analyze` is a full site audit: SEO, accessibility, security headers, performance, tech stack, JS errors and broken links.
Safety: private/internal addresses and non-http schemes are blocked (SSRF filter on every request) except servers the agent started itself;
page text is labelled untrusted; the agent is told to confirm irreversible actions with `ask_user`, never solve CAPTCHAs and never store credentials.

**Groups.** Add the bot to a group: it answers when **@mentioned**, when someone **replies to one of its messages**, or to its commands
(`GROUP_MODE=all` answers everything, `off` ignores groups, `ALLOWED_GROUPS` restricts which groups). Works with forum topics, tells people
apart by name, ignores media nobody addressed to it (no wasted vision calls), and `/reset` `/stop` need a group admin. Works with Telegram's
default privacy mode (mentions, replies and commands are delivered). Note: the workspace, memory and browser login are shared by the whole group.

**More agentic.** `ask_user` shows tap-able buttons and waits (in groups only the asker or an owner can answer); `delegate` for parallel
sub-agents; plus everything from v2 (plan, parallel read-only tools, builder, `/stop`, notes, schedule).

Tests: `python -m pytest tests -q` (82 tests; the model is scripted, the browser tests run a local site).

---

# Telegram agent bot

Agent loop (Agnes) + Gemini vision, file/web/shell tools, skills, self-made tools, uploads, and an **app builder**.

## What's new in this version
**Faster, stateful shell.** One persistent bash session per chat. Measured: raw process spawn is ~1.5 ms either way, so the
win is not spawn time. It is fewer model round trips (each one costs seconds): `cd`, `export`, venvs and functions carry over so
the agent stops re-typing setup, steps can be chained, and independent read-only tool calls run in parallel. Also fixed: a command
that left a background child holding the pipe stalled the old shell ~2 s (now 0.3 s, and `&`/`nohup` are refused with a pointer to
the `process` tool). Long output keeps head + tail, and a timeout or `/stop` kills only that command (the session restarts in the
same folder).

**More agentic loop.**
- `update_plan`: a live checklist shown in the status message; the agent is nudged if it tries to stop with its plan unfinished.
- Parallel tool calls: consecutive read-only calls (read_file, grep, glob, web_*, analyze_file) run concurrently.
- Repeat-call detection, 40 steps and a 25 min budget per message, `/stop` to interrupt, in-turn output compaction so long builds stay cheap.
- `grep` / `glob` for code search; `edit_file` takes several edits atomically; `write_file`/`edit_file` report Python/JSON syntax errors at once.
- `notes` (persistent, survives `/reset`) and `schedule` (reminders and recurring tasks, stored in SQLite).

**Self-made tools.** A tool is just a Python file under `custom_tools/`; it becomes available to you immediately — no redeploy needed. Your
skills can also register their own tools with richer schemas than the built-in ones (`meowdl_download`, `cdn_upload` etc).

**The app builder.** Run `project(new)` and I scaffold a project (static site, Flask, FastAPI, Express, CLI...). Every time I make a change
I take a *snapshot* (a git commit) so we can roll back mistakes without losing progress. After a working milestone I snapshot again; before
something risky I snapshot once more. The `project(check)` command compiles and/or tests the project; `project(snapshot)` commits a checkpoint;
`project(history)` shows the commit log. Projects live under `projects/<name>/`.

## Cost control (Agnes has no auto model switching, so the bot does it)
Agnes picks the model strictly by ID and limits are per *request* (free: ~30 RPM public / ~20 effective), and every agent
step is a request that re-sends the system prompt + all tool schemas + history. So:
- Simple messages (short, no URL/file/search/action words) go to `AGNES_FAST_MODEL` (default `agnes-1.5-flash`) with
  no tools and a tiny prompt: 1 request. If it needs tools it replies `ESCALATE` and the full agent (`AGNES_MODEL`)
  takes over. If the fast model errors, routing pauses for 10 minutes and everything uses the full agent.
- `/agent <text>` always uses the full agent. `AGNES_ROUTER=0` turns routing off. `/tools` shows routing counters.
- Tool outputs from earlier turns are shortened before being re-sent (stored history stays intact).

## Several API keys / fewer 429s
- `AGNES_API_KEYS=k1,k2,k3`: keys are used round-robin. A 429 puts that key on cooldown (Retry-After if given) and the
  request moves to the next key; 401/403 disables a key; 5xx is retried; if every key is briefly cooling it waits.
- Gemini vision: `GEMINI_VISION_MODELS` is a fallback chain (default `gemini-2.5-flash, gemini-3.5-flash-lite,
  gemini-3.1-flash-lite`). A model that returns 429 / 404 / 5xx is skipped for a while; every model has its own quota.
  Identical file+question pairs are cached so they are never sent twice. Google counts limits per *project*, so
  extra `GEMINI_API_KEYS` only help if they come from different Google Cloud projects.

## Deploy on Render (recommended: Docker + paid Background Worker + disk)
1. Push this folder to a Git repo. 2. Render: New > Blueprint > pick the repo (uses `render.yaml`).
3. Fill the secret env vars when prompted. The disk is mounted at `/data` (`DATA_DIR`): chat memory, workspaces and
   tools made by the agent survive deploys. Free web services lose all local files when they spin down/redeploy.
- Docker is used so the CLI tools (ffmpeg, git, curl, poppler, qpdf, tesseract...) are installed, and so the bot can run
  agent shell commands as an unprivileged user (`SANDBOX_UID`). Without that, a shell command can read the bot's API keys
  from `/proc/<pid>/environ`. All chats share that one sandbox user.
- Set `PORT` only if you deploy as a *web service*; a tiny health endpoint is then started.

---

## Contributors

Thanks to everyone who makes Sagentic better! 🙌

- **[mrfr8nk](https://github.com/mrfr8nk)** — Creator & main developer
- **[cortexinvader001](https://github.com/cortexinvader001)** — Contributor
