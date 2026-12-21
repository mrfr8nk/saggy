# Fundo AI for WhatsApp

One bot that combines **Fundo AI** (the Zimbabwean student assistant: plans, credits, ZIMSEC project PDFs, mock exams, library, EcoCash payments)
with the **Tela agent** (tools, app builder, shell, browser, memory, scheduler, Gemini vision) on the **official WhatsApp Business Cloud API**.
Python, one process, SQLite (no MongoDB). the automated tests pass without any API keys or Meta account.

## What students get
| Feature | How |
|---|---|
| Chat with Fundo AI on any subject, Shona/Ndebele/English | just type; fast path for simple questions, full agent for hard ones |
| Photos, PDFs, voice notes, video understood | automatic (Gemini) |
| Full ZIMSEC school-based project PDF (preamble + 6 stages, 50 marks, level rules for Grade 1-4 / 5-7 / Form 1-2 / 3-4 / 5-6, poster on the cover) | Menu > Project PDF |
| AI Notebook (revision notes PDF) | Menu > AI Notebook |
| AI mock exam + marking scheme from 100+ ZIMSEC/Cambridge subject paper structures | Menu > Mock exam |
| Flash quiz with tap-to-answer and scoring | Menu > Flash quiz |
| Image generation, voice replies (text to speech) | Menu > Generate image / Voice reply |
| Library: past papers, syllabuses, marking schemes, textbooks, notes (search, upload, owner approval, rewards) | Menu > Library |
| Welcome + terms, onboarding (name, level, grade, school search over 5,023 schools), profile | automatic on first message |
| Plans FREE / STARTER $1 / BASIC $3 / PRO $10 / PREMIUM $20, credits, daily + 30-day limits, bonus balances | send `plans`, `usage`, `upgrade` |
| Referrals (+5 chats, +2 images, +1 PDF for the referrer), gift codes, support | `invite`, `redeem CODE`, `support text` |
| **Build apps / websites, run code, browse** (the Tela agent) | PRO and PREMIUM (change with `AGENT_BUILDER_MIN_PLAN`) |

Owners (numbers in `OWNER_IDS`) are never limited and get: `/stats /users /broadcast <text> /grant <number> <PLAN> [days] /gift <PLAN> [uses] /block /unblock /unlimited on|off /pending /approve <id> /reject <id>`, plus all Tela commands (`/mode`, `/id`, ...).

## Credits and limits (ported from the original bot)
- FREE: 25 chats, 3 images, 1 PDF, 3 mock exams, 10 voice replies per **day** (resets at midnight Harare time); library 5 downloads a day.
- Paid plans: monthly counters on a rolling 30-day cycle from activation; a plan lasts 30 days then drops to FREE. Activating adds credits (200 / 1,000 / 5,000 / 20,000).
- Bonus balances (referrals, upload rewards: every 3 approved uploads = +1 PDF, +10 chats, +2 images) are used when the plan allowance is spent.
- A failed generation is not counted.

## Secrets to set
Required: `WA_ACCESS_TOKEN`, `WA_PHONE_NUMBER_ID`, `WA_VERIFY_TOKEN`, `WA_APP_SECRET`. Needed for the AI: `AGNES_API_KEYS` (chat, agent) and `GEMINI_API_KEYS` (vision, voice notes, image generation, text to speech).
Recommended: `OWNER_IDS` (your number), `BOT_PHONE` (invite links). Optional: `PAYNOW_ID`, `PAYNOW_KEY` (EcoCash), `ALLOWED_NUMBERS`, `WA_REMINDER_TEMPLATE`. See `.env.example`.


## v2 additions
- **MongoDB persistence.** Set `MONGODB_URI` (or the old `MONGO_URI`) with a **new** password. SQLite stays the fast working store; every change is mirrored to MongoDB in the background, and an empty server restores itself from MongoDB at startup. It uses the original Fundo collections and field names (`users`, `materials`, `examquestions`) so your existing students, library and question bank load as they are. Owner commands: `/importmongo` (pull everything in), `/syncmongo` (push everything out).
- **Library with CDN links.** Materials can be a CDN/Mongo `url` (downloaded on first request, then cached) or an uploaded file. Add with `/addurl category|board|level|subject|year|title|url`, `/importjson [...]`, uploads, or `/importmongo`. Students just say *"send me the Form 3 maths textbook"* or *"I want the 2022 physics paper 2"* and get the file; if it isn't there a request goes to the admin (`/requests`, `/fulfil <id>`) and the student is told when it is added.
- **Mock exams from real papers.** Papers in the library are indexed into a question bank (`/index all`, or automatic on approval). A student asks for *"mock exam physics paper 2, electricity, 60 marks"* and gets ONE exam that combines real past-paper questions on those topics, topped up by AI only when the bank is short, plus a marking scheme. The caption says how many questions were real.
- **Pro-style PDFs:** cover, running header, "Page x of y", section banners, exam tip boxes, exam layout with candidate box, instructions, ruled answer space and separate marking scheme. All parts of a project are written in parallel with the poster, so it is much faster.
- **Payments by proof.** If Paynow is off or fails, the student pays to `PAY_ECOCASH_NUMBER`, sends the screenshot, and you get it with `/approvepay <id>` or `/rejectpay <id> <reason>` (`/payments` lists waiting ones).
- **Plans that sell themselves, honestly:** limit messages show what the next plan gives, one nudge after each deliverable for FREE students (max one per 30 min), a warning at 5 chats left, referral and upload rewards.
- **Shell and code for every plan.** Only live preview links, browsing and creating custom tools stay on PRO (`AGENT_BUILDER_MIN_PLAN`). The agent still runs sandboxed unless you switch an owner to unrestricted.
- **Numbered menu** like the old bot (reply 1 to 18) plus the tap list.
- **Fixed:** "Assistant tool call arguments must be valid JSON" (400). Cut-off tool calls are repaired before they are stored or sent, and a chat that was already poisoned drops its history and retries by itself, so no reset is needed.

## v2.1: library, CDN and reliability
- **Library works like Fundo's:** category (syllabus, past papers, marking schemes, textbooks, notes) > level (Primary, O Level, A Level) > grade/form (A Level skips it) > subject > file. Typing also works ("2022 maths paper 1"). A subject with no files becomes a request to the admin instead of a dead end.
- **Old materials load by themselves.** With `MONGODB_URI` set, every start (and every 30 minutes) the bot reads `materials` and `examquestions` from MongoDB and adds anything new; files are fetched from their CDN `url` the first time a student asks for them. Levels are normalised (`olevel`, `O-Level`, `Form 3` all mean the same).
- **CDN:** set `CDN_API_KEY` to copy new uploads to the CDN (same `/upload` API as the old bot). The key is **not** in the code; the old bot had it hard-coded, so treat that key as leaked and replace it.
- **"AI busy" and "unreadable answer" errors:** fewer simultaneous AI calls (scaled to your number of keys, override with `FUNDO_PARALLEL`), retries with backoff, the small model falls back to the main one, cut-off JSON is repaired, and a failed section no longer loses the whole notebook or exam. If the AI is down, an exam is still built from past-paper questions. When it truly fails the message now says why (for example rate limited).

## v2.2
- **Dead CDN domain fixed.** Any library link on `*.gleeze.com` (or hosts in `CDN_OLD_HOSTS`) is rewritten to `CDN_URL` (default `https://mrfranko-cdn.hf.space`) with the same path: when stored, at every startup / Mongo refresh (the corrected link is also written back to MongoDB), and again at download time, where the stored link is kept only as a fallback. A sleeping Hugging Face Space (HTML page or timeout) is retried 3 times with waits before the student sees an error.
- **LaTeX in every PDF** (notes, projects, exams, marking schemes): `$...$`, `$$...$$`, `\(...\)`, `\[...\]` are typeset as images: fractions, roots, powers, sums, integrals, Greek, vectors, `\text{}`, aligned rows, `\ce{H2O}` chemistry. The AI is told to write all maths that way. Rendering uses matplotlib's maths engine (KaTeX itself needs a browser); a formula it cannot parse falls back to readable Unicode instead of breaking the PDF. Plain money like "$5 and $20" is left alone. WhatsApp quizzes use Unicode maths, never raw LaTeX.
- **See every resource for a subject and reply with a number.** Library > category > level > grade > subject shows ALL files, newest first, as a numbered list (split over several messages when long). Reply `3`, or `1 3 5`, to receive them, and keep replying for more. Typed searches ("2022 maths paper 1") use the same numbered list. The subject list is the old Fundo list for the level (primary 14, O Level 26, A Level 33 subjects), subjects with files are marked ✅.
- Upload titles now keep the exam session like the old bot (e.g. "November 2022 P1") when the file name or caption says so.

## What changed from the old Fundo bot, and what is NOT verified
- **Dead third-party APIs removed** (bk9, omegatech, pollinations, stacktoy workers, duckai, tmpfiles, nvidia, etc.). Text now uses Agnes, everything multimodal uses Gemini.
- **AI song generator dropped**: it only worked through a dead API and there is no live replacement.
- **Library:** the old CDN host was dead when I checked, so no files came with this zip. If your MongoDB still holds the library, `/importmongo` brings the entries back; their `url`s must still work to be downloadable.
- **Not tested against live services** (no keys or network were available while building): Gemini image generation and text to speech, and **Paynow EcoCash**. The Paynow call follows their documented remote-transaction API, but run a test payment in Paynow test mode before charging real money. Until `PAYNOW_ID`/`PAYNOW_KEY` are set, use gift codes and `/grant`.
- Proactive messages (broadcasts, reminders, approvals) only reach people inside WhatsApp's 24 h window; others get them when they next write (or via `WA_REMINDER_TEMPLATE`). Automatic re-engagement nudges from the old bot were not ported for that reason.
- **Security: the old Fundo zip contained a hard-coded MongoDB password and an admin username/password. None of it was copied here. Rotate the MongoDB password and the admin password now and remove them from that repo.**

## WhatsApp setup (one time, about 15 minutes)
1. Go to **developers.facebook.com > My Apps > Create App**, type *Business*. Add the **WhatsApp** product. Meta gives you a free test number and lets you add up to 5 recipient numbers; for real users add your own number and finish business verification.
2. **API Setup** page: copy the **Phone number ID** -> `WA_PHONE_NUMBER_ID`.
3. **App settings > Basic**: copy the **App secret** -> `WA_APP_SECRET`.
4. **Token**: the temporary token expires in 24 h. For a permanent one: Business Settings > Users > **System users** > add one (Admin) > assign your app and WhatsApp account > Generate token with `whatsapp_business_messaging` and `whatsapp_business_management` -> `WA_ACCESS_TOKEN`.
5. Choose any secret string for `WA_VERIFY_TOKEN`.
6. Deploy the bot (below) so it has a public **https** URL, then in **WhatsApp > Configuration** set Callback URL `https://YOUR-HOST/webhook` and the same verify token, click *Verify and save*, and **subscribe to the `messages` field**.
7. Message the number from WhatsApp. Send `/id`, put the number in `OWNER_IDS` (e.g. `263771234567`), restart.

Locally you can test with `python bot.py` plus a tunnel (`cloudflared tunnel --url http://localhost:8080` or ngrok) for the callback URL.

## Run
```
cp .env.example .env      # fill the WA_* values, AGNES_API_KEYS, GEMINI_API_KEYS
pip install -r requirements.txt
python bot.py             # dev server on $PORT (default 8080)
# production: ONE worker (chat sessions, shells and the scheduler live in the process), threads for concurrency
gunicorn -w 1 --threads 32 -b 0.0.0.0:8080 "bot:create_app()"
```
The bot refuses to start without `WA_ACCESS_TOKEN`, `WA_PHONE_NUMBER_ID`, `WA_VERIFY_TOKEN` and `WA_APP_SECRET`. Every webhook call must carry a valid `X-Hub-Signature-256`; unsigned calls are rejected (the agent can run code, so this matters). `WA_ALLOW_UNSIGNED=1` exists for local tests only.

## WhatsApp rules the bot handles for you
- **24-hour window.** Free-form messages are only allowed within 24 h of the user's last message. Outside it, reminders and scheduled-task results are **queued and delivered the moment the user writes again**. To also *reach* them, create a message template in Meta (category Utility, body such as `Reminder: {{1}}`), get it approved and set `WA_REMINDER_TEMPLATE=<name>` (and `WA_REMINDER_LANG`); the bot then sends a short template nudge.
- **Retries and duplicates.** Meta redelivers a webhook until it gets a 200, so every message id is de-duplicated (survives restarts). Messages older than `WA_STALE_SECONDS` (default 15 min), redelivered after downtime, are ignored so old requests are not replayed.
- **Order and interrupts.** Each person's messages run strictly in order; `stop` and button taps are handled immediately even while a long task runs.
- **Rate limits.** Messages to one person are spaced `WA_MIN_GAP` seconds apart; 429/pair-rate-limit/5xx errors are retried with backoff.
- **Formatting.** Markdown is converted (`**bold**` -> `*bold*`, headings -> bold, tables -> code blocks, links -> `text (url)`); answers over ~3500 characters are split without breaking code blocks.
- **Usernames (BSUIDs).** Meta can send a business-scoped user id instead of a phone number for people who use a WhatsApp username. The bot handles both and maps a BSUID to the phone number once both have been seen. If you rely on `OWNER_IDS`/`ALLOWED_NUMBERS` for such a person, list their BSUID too (`/id` shows it).
- **Cost.** Replies inside the window are free of conversation charges; template messages are billed per Meta's current pricing.

`WA_GRAPH_VERSION` defaults to `v23.0`; bump it when Meta retires that version.

## Deploy on Render (Docker + paid Web Service + disk)
1. Push this folder to a Git repo. 2. Render: New > Blueprint > pick the repo (uses `render.yaml`).
3. Fill the secret env vars when prompted. Your webhook URL is `https://<service>.onrender.com/webhook`. The disk is mounted at `/data` (`DATA_DIR`): chat memory, workspaces, the WhatsApp state database and tools made by the agent survive deploys. Free web services sleep and lose files, and would miss webhooks.
- Docker installs the CLI tools (ffmpeg, git, curl, poppler, qpdf, tesseract...) and lets the bot run agent shell commands as an unprivileged user (`SANDBOX_UID`); without that a shell command could read the bot's API keys from `/proc/<pid>/environ`. All chats share that one sandbox user.
- Any host with a public https URL works the same way (Railway, Fly.io, a VPS behind Caddy/nginx).

---


## What's new in v3.1: senior web-design skills

- **3 new skills** the agent loads on UI work: `web-design` (art direction, design tokens, 11 section patterns, motion, accessibility, anti-generic checklist), `react-vite` (Vite + React 19 + TS + Tailwind v4 + TanStack Router/Query/Table/Form, shadcn-style components) and `design-review`.
- **React Bits** (reactbits.dev, 200+ animated components/backgrounds): skill `react-bits` with the exact component catalog, install command (`npx shadcn@latest add https://reactbits.dev/r/<Name>-TS-TW`), pairing by art direction and performance/accessibility rules. The template ships `components.json` so the CLI works.
- **`project(new, template=react-vite)`**: a designed editorial starter (tokens in `src/index.css`, Button/Reveal/Section primitives, hero, bento features, work grid fed by TanStack Query with skeleton/error/empty states, process, CTA, contact form with validation, 404, SEO basics, WhatsApp/tel links). Files live in `agent/template_files/react-vite/`.
- **`preview(action=review)`**: screenshots at 390/820/1440 px + automated checks (horizontal overflow, WCAG contrast, tap targets, alt/labels, h1, fonts, JS errors) + a 0-100 score + a critique prompt for the vision model (`analyze_file`). The agent loops fix -> review, max 3 rounds.
- **Honest limits:** the React template was checked statically (imports vs package.json, tests) but not `npm install`-ed or built where I developed it (no npm access there). First run on your server: ask the bot to build a React site; if `npm install`/`npm run check` reports a version problem, the bot fixes it. The automated score only catches objective issues; taste still comes from the vision critique.

## What's new in v3.1: senior web-design skills

- **3 new skills** the agent loads on UI work: `web-design` (art direction, design tokens, 11 section patterns, motion, accessibility, anti-generic checklist), `react-vite` (Vite + React 19 + TS + Tailwind v4 + TanStack Router/Query/Table/Form, shadcn-style components) and `design-review`.
- **React Bits** (reactbits.dev, 200+ animated components/backgrounds): skill `react-bits` with the exact component catalog, install command (`npx shadcn@latest add https://reactbits.dev/r/<Name>-TS-TW`), pairing by art direction and performance/accessibility rules. The template ships `components.json` so the CLI works.
- **`project(new, template=react-vite)`**: a designed editorial starter (tokens in `src/index.css`, Button/Reveal/Section primitives, hero, bento features, work grid fed by TanStack Query with skeleton/error/empty states, process, CTA, contact form with validation, 404, SEO basics, WhatsApp/tel links). Files live in `agent/template_files/react-vite/`.
- **`preview(action=review)`**: screenshots at 390/820/1440 px + automated checks (horizontal overflow, WCAG contrast, tap targets, alt/labels, h1, fonts, JS errors) + a 0-100 score + a critique prompt for the vision model (`analyze_file`). The agent loops fix -> review, max 3 rounds.
- **Honest limits:** the React template was checked statically (imports vs package.json, tests) but not `npm install`-ed or built where I developed it (no npm access there). First run on your server: ask the bot to build a React site; if `npm install`/`npm run check` reports a version problem, the bot fixes it. The automated score only catches objective issues; taste still comes from the vision critique.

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

**More agentic.** `ask_user` shows tap-able buttons and waits (WhatsApp reply buttons, or a pick-list for 4-6 options; typing the option works too); `delegate` for parallel
sub-agents; plus everything from v2 (plan, parallel read-only tools, builder, `/stop`, notes, schedule).

Tests: `python -m pytest tests -q` (125 tests; the model is scripted, the browser tests run a local site).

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
- `notes` (persistent, survives `/reset`) and `schedule` (reminders, one-off or recurring agent tasks).

**Builder.** `project` (templates: static, flask, fastapi, express, cli, telegram-bot; git snapshots + safe restore; check; export zip;
Dockerfile/render.yaml), `process` (dev servers with auto port, logs, stop), `preview` (public https link via cloudflared quick tunnel;
headless-browser screenshots the agent can inspect and send). Playbook: `skills/builder/SKILL.md`.

Commands: /stop /plan /projects /ps /tasks /notes (plus the old ones).

Tests: `python -m pytest tests -q` (no API keys or Telegram needed; the model is scripted).


## Run
1. `cp .env.example .env` and fill `TELEGRAM_TOKEN`, `AGNES_API_KEYS`, `GEMINI_API_KEYS`
2. `pip install -r requirements.txt`
3. `python bot.py`

## CLI tools (ffmpeg, git, curl, ...)
- Replit: `.replit` already lists them under nix packages (nothing to download at runtime).
- Elsewhere: install them with your OS package manager. If `ffmpeg` is missing the bot installs a bundled static
  build via pip (`imageio-ffmpeg`) into `bin/` on startup (disable with `AUTO_SETUP_TOOLS=0`).
- `python scripts/setup_tools.py` prints what is available and what is missing. `bin/` is first on the agent's PATH,
  so you can drop any static binary there.

## Talking to the user from shell scripts
Inside any shell command the agent can run `say "ffmpeg found, converting"` (or `echo "::say:: ..."`;
Python: `print("::say:: ...")`). Those lines are sent to the chat immediately while the command runs
(max 10 per command) and removed from the output the model sees.

## Building apps (how it feels)
"Build me a landing page for a barbershop in Harare" -> plan -> scaffold -> real code -> tests -> run -> screenshot check ->
fix -> snapshot -> you get a temporary public link + a zip. Follow-ups ("make the header darker, add a pricing section") edit the
same project. Public links need `cloudflared` (installed by the Dockerfile) and expire after an hour; screenshots need Chromium
(Dockerfile installs it; skip with `--build-arg WITH_BROWSER=0`). Servers stop when the bot restarts.

## Safety
Shell commands run as an unprivileged user in Docker; dev servers, screenshots and tunnels do too. `agent/guard.py` blocks sudo, system package managers, curl|sh, scanners, etc., and requires `confirmed=true`
for `git push` / risky `rm -r`. It is a seatbelt, not a sandbox: run the bot in a container for real isolation.
The prompt rules live in `agent/prompt.py`.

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
## Deploy on a fresh VPS (clone & run)

Everything you need to re-run the *exact* instance is in this repo (it is **private**, so secrets and
memory are committed on purpose). Fresh box, same result:

### 1. Prerequisites
- Ubuntu 22.04+ (Debian 12 works too), `git`, `python3` (3.10+; `python3-venv` optional).
- Create the service user (the bot was built for `ubuntu`): `sudo useradd -m ubuntu`.
- CLI tools the agent shells out to (`ffmpeg`, `git`, `curl`, `ffmpeg`/`poppler`/`tesseract` are optional).
  They are NOT in `requirements.txt` — install what the features you use need.

### 2. Get the code
```bash
sudo -u ubuntu git clone https://github.com/mrfr8nk/Sagentic.git /home/ubuntu/sagentic_v2
sudo -u ubuntu cd /home/ubuntu/sagentic_v2
```

### 3. Secrets & memory (already in the repo)
- `.env` is **committed** (private repo). It holds `TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY` /
  `GEMINI_API_KEYS`, `AGNES_API_KEY(S)`, `ADMIN_*` and the optional `PORT`/`DATA_DIR`/`SUBAGENT_MAX`
  etc. `settings.py` auto-loads it via `load_dotenv(ROOT/".env")` — no export needed.
  Edit the values for this VPS if you don't want to reuse the old token/keys.
- `agent_memory.db` (chat/agent memory) and `gemini_memory.db` (vision cache) are committed at the repo
  root (`DATA_DIR`, which defaults to the repo root). They restore the bot's "remembered" state.
- `custom_tools/` (e.g. `cdn_upload.py`, `gpt.py`) is committed too, so the custom tools load on boot.

> If you'd rather start with blank memory, delete `agent_memory.db` before first start; it re-creates on use.

### 4. Dependencies
```bash
sudo -u ubuntu python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
Optional external binaries (skip if you don't use those features):
- `deno` (agent JS tooling) — download to `bin/deno` (it is intentionally *not* committed, 92 MB).
- `cloudflared` (`webapp/bin/cloudflared`) for the temporary PWA public URL — also not committed.

### 5. Run
Pick one:
```bash
# a) one-shot, self-managed pid
sudo -u ubuntu /home/ubuntu/sagentic_v2/bot.sh          # start
sudo -u ubuntu /home/ubuntu/sagentic_v2/bot.sh stop     # stop

# b) self-healing supervisor (restarts on crash, e.g. Telegram 409 clears)
sudo -u ubuntu /home/ubuntu/sagentic_v2/supervisor.sh

# c) systemd (recommended for a VPS)
#    units: sagentic.service (runs supervisor.sh) and sagentic-bot.service (runs bot.py directly)
sudo systemctl enable --now sagentic.service
```
The bot binds nothing by default (Telegram is outbound-only). If you also want the Flask PWA web app:
`python3 webapp/app.py` (reads `PORT`) + `webapp/bin/cloudflared tunnel --url http://127.0.0.1:$PORT`.

### 6. Verify
- `sudo -u ubuntu tail -f /home/ubuntu/sagentic_v2/bot.log` → look for the "bot started" line.
- Message the Telegram bot `/start`; memory + custom tools should already be loaded.
- `systemctl status sagentic.service` if using systemd.

### Rollback / safety notes
- The repo tags a `pre-v3.1 snapshot` commit (`7a702e4`) — `git checkout 7a702e4` restores the older tree.
- `.env` and the memory DBs are the only "live" state; back those two up separately for instant restore.
