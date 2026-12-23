# Sagentic

A Telegram AI agent that works like a coding assistant: it plans, runs shell commands, builds and previews apps, browses websites, reads
PDFs and images, remembers each chat, runs tasks on a schedule and works in groups. It talks to the Agnes API (OpenAI-compatible) and uses
Gemini for vision and audio.

## Install on a VPS (one command)

Debian/Ubuntu, as a user that can `sudo`:

```bash
curl -fsSL https://raw.githubusercontent.com/mrfr8nk/saggy/main/install.sh | sudo bash
```

It asks for your Telegram bot token, Agnes key(s) and your Telegram id, then installs everything, starts the bot as a systemd service
(restarts on crash and reboot) and tells you the bot's username. To skip the questions:

```bash
curl -fsSL https://raw.githubusercontent.com/mrfr8nk/saggy/main/install.sh | sudo \
  TELEGRAM_TOKEN=123456:ABC AGNES_API_KEYS=key1,key2 OWNER_IDS=5060660223 bash
```

Run the same command again to **update**: it pulls the latest code and keeps your `.env`, memory and workspaces. Day to day:

| command | does |
|---|---|
| `saggy status` | is it running |
| `saggy logs` | live log |
| `saggy restart` / `stop` / `start` | control the service |
| `saggy update` | pull the latest code and restart |
| `saggy env` | edit keys, then restart |

Where things live: code in `/opt/saggy`, your keys in `/opt/saggy/.env` (mode 600), data (memory database, per-chat workspaces, tools the
agent created) in `/var/lib/saggy`. The agent's shell commands run as the unprivileged `sandbox` user, so they cannot read your keys or
databases.

**Coming from the old `/home/ubuntu/sagentic_v2` install?** The installer finds it, imports `.env`, memory, workspaces and custom tools,
drops the leftover WhatsApp/Fundo settings, and stops the old supervisor (two processes on one bot token fight each other with error 409).

## Push this code to `mrfr8nk/saggy` and make it public

The old repo history contains your `.env` (bot token, API keys) and the memory databases. Making a repo public publishes its **entire
history**, so do these in order:

1. **Rotate every secret that was ever committed.** Telegram: `@BotFather` > `/revoke` for the bot token. Create new Agnes and Gemini
   keys and delete the old ones. Treat the CDN key from the old `custom_tools/cdn_upload.py` as burned too.
2. **Replace the history** with one clean commit. From the folder that contains these files (unzipped, no `.git` folder inside):

   ```bash
   git init -b main
   git remote add origin https://github.com/mrfr8nk/saggy.git
   git add -A
   git status          # check: there must be NO .env, *.db, workspace/ or custom_tools/ files in this list
   git commit -m "Sagentic: Telegram-only, faster, MCP tools, one-command deploy"
   git push --force -u origin main
   ```

   `.gitignore` already blocks `.env`, databases, workspaces and custom tools. If you would rather start from zero, delete the GitHub
   repo, create a new empty public `mrfr8nk/saggy`, and run the same commands without `--force`.
3. **Make it public:** GitHub > the repo > Settings > General > Danger Zone > *Change visibility*, or
   `gh repo edit mrfr8nk/saggy --visibility public --accept-visibility-change-consequences`.
4. Check it from a clean machine: `curl -fsSL https://raw.githubusercontent.com/mrfr8nk/saggy/main/install.sh | head -3`.

Later updates are the normal flow: `git add -A && git commit -m "..." && git push`, then `saggy update` on the VPS.

## What it can do

- **Agent loop:** plans (`update_plan`), shell with a persistent session per chat, files, web search and fetch, background processes with
  public preview links, git snapshots and restore, parallel sub-agents (`delegate`), tap-to-answer questions (`ask_user`), reminders and
  schedules, self-made tools (`create_tool`).
- **Builder:** `project(new, template=...)` for static sites, Flask, FastAPI, Express, CLI, Telegram bots and a designed
  **React + Vite + TypeScript + Tailwind v4 + TanStack** starter. Skills for senior-level web design, React/Vite, React Bits animated
  components, and a screenshot **design review** (`preview(action=review)`: mobile/tablet/desktop shots, contrast, tap targets, alt text,
  fonts, JS errors, score).
- **Browser agent:** opens real pages, clicks, fills forms, audits a site (SEO, accessibility, headers, performance). Private addresses are
  blocked unless it is a server the agent started itself.
- **Access modes (owner only):** `/mode unrestricted` lets the agent use the whole machine; `/mode sandboxed` locks it back into its workspace.
- **Groups:** `GROUP_MODE=mention` (answers when @mentioned or replied to), `all`, `owner` (answers only you, no @ needed) or `off`.
- **MCP tools:** put MCP servers in `/var/lib/saggy/mcp.json` and they become extra tools, for the owner only:

  ```json
  {"mcpServers": {"fetch": {"command": "uvx", "args": ["mcp-server-fetch"]},
                  "github": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"], "env": {"GITHUB_TOKEN": "..."}}}}
  ```

  They run outside the sandbox with the bot's rights, so only add servers you trust. `/tools` shows how many are loaded.

## Speed

What was measured before changing anything: the shell tool answers in about 3 ms and building the prompt takes under 1 ms, so the waiting is
the model and the network, not local overhead. So the work went there:

- The volatile part of the prompt (clock, notes, plan) now goes **last**, so `system + tools + history` is an identical prefix on every step. Providers with
  prefix caching skip re-reading it (`AGENT_CTX_TAIL=0` turns this off).
- Streaming with a 35 s idle timeout instead of a 90 s blocking wait; read-only tool calls run in parallel; each request only sends the
  tool schemas it needs; long jobs auto-continue instead of stopping.
- Screenshots and design review wait for the page to be quiet instead of a fixed 500 ms: about 1.0 s to 0.8 s per screenshot and 4.0 s to
  3.0 s per three-viewport review. Server-start and tunnel polling intervals were tightened.

I cannot see whether your Agnes endpoint supports prefix caching, so the benefit of the first point depends on the provider.

## Commands

`/help` `/stop` `/plan` `/projects` `/ps` `/tasks` `/notes` `/tools` `/skills` `/agent <text>` `/gemini <text>` `/mode` (owner) `/id` `/reset`.
In groups, mention the bot or reply to one of its messages.

## Configuration

Everything is in `.env` (see `.env.example`): keys, `OWNER_IDS`, `GROUP_MODE`, model names, step and time budgets, `MCP_PUBLIC`. Edit with
`saggy env`.

## Other ways to run

- **Docker:** `docker build -t saggy . && docker run -d --restart unless-stopped --env-file .env -e DATA_DIR=/data -v saggy-data:/data saggy`
- **Render:** `render.yaml` is a Background Worker with a disk.
- **By hand:** `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python bot.py`
- `webapp/` is an optional browser/PWA front end for the same agent (`python webapp/app.py`, port 5130, behind your own tunnel or proxy).

## Tests

`pip install -r requirements.txt && python -m pytest -q` (about 1 minute; the browser tests are skipped when Playwright is missing).

## Safety notes

- Keep `OWNER_IDS` to yourself only; unrestricted mode and MCP tools are owner-only.
- Public preview links expire after an hour and are public while they last.
- Never commit `.env`. The bot's databases are created with mode 600.
- The installer was exercised here only in a dry run (env, import and permissions logic). The apt, systemd and Chromium steps run for the
  first time on your VPS, so read the output of the first run.
- The React template was checked statically (imports vs `package.json`, tests) but not built with a real `npm install`.

MIT licence.
