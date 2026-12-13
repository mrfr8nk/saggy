---
name: builder
description: Playbook for building and shipping apps, websites, APIs and bots end to end (scaffold, code, test, run, screenshot, iterate, deliver). Load before any "build/make me an app/site/bot/API" request.
---

# Builder playbook

## 0. Understand (max one question)
Decide: what is it, who uses it, which stack. Defaults: site/landing/portfolio/tool UI -> `static`; needs a database or accounts -> `flask` or `fastapi`; Node requested -> `express`; Telegram bot -> `telegram-bot`; WhatsApp bot -> `whatsapp-bot`; script/utility -> `cli`. State your assumptions in one line and go.

## 1. Plan
`update_plan` with 4-7 steps: scaffold, core feature(s), polish/UX, tests/check, run + visual check, deliver.

## 2. Scaffold
`project(action=new, name=..., template=...)`. Then run the install command it returns using `shell` (cd into projects/<name> first; the shell is persistent). npm installs: `timeout_seconds=300`.

## 3. Build real code
- Replace the template placeholders with real content for THIS request. No lorem ipsum, no TODO stubs.
- Web UI: responsive (mobile first), semantic HTML, accessible contrast, one coherent colour palette + one font stack, visible hover/focus states, empty/loading/error states. Keep CSS in style.css, JS in script.js.
- Backends: validate input, return proper status codes, never trust the client, no secrets in code (use `.env` + `.env.example`).
- Write tests for the core logic (the templates show the pattern). Keep files small and focused.
- Persist data with SQLite (`sqlite3` stdlib) unless the user needs more.

## 4. Verify (never skip)
1. `project(action=check)` -> fix until it passes.
2. `process(action=start, name=web, command=<run command>)` -> read `log_tail`.
3. `shell`: `curl -s localhost:<port>/... | head` for APIs; for UIs `preview(action=screenshot)` then `analyze_file` on the PNG ("is the layout broken, text unreadable, anything overlapping?"). Check mobile too (width=390).
4. Fix what you find. Re-run. Also test one error path (bad input).

## 5. Checkpoint
`project(action=snapshot, message=...)` after each working milestone and before risky edits. If a change breaks things and you can't fix it in 2 attempts: `project(action=history)` then `restore`.

## 6. Deliver
- `preview(action=link)` -> give the user the URL (say it is public and temporary, ~1 hour).
- `project(action=export)` then `send_media(document)` for the zip. Send one screenshot with `preview(action=screenshot, send=true)`.
- If they want to host it permanently: `project(action=deploy_files, target=render)` and explain: push to Git, connect to Render (do not deploy yourself without a yes).
- Update `notes` (stack, ports, what's done, what's next). Final reply: what it is, how to open it, 2-3 things to try, one suggested next improvement.

## Iterating on feedback
`project(open)` -> read the relevant files (grep first) -> small edits -> check -> screenshot -> snapshot. Don't rebuild from scratch unless asked.

## Front-end / design work
For any site or UI: load skills `web-design` (art direction + tokens), `react-vite` (modern stack; `project(new, template=react-vite)`) and `design-review` (`preview(action=review)` loop) before building; add `react-bits` for animated components/backgrounds.

## Pitfalls
- Servers on 127.0.0.1 + `$PORT` only. Don't start servers inside `shell`.
- A port that doesn't answer: `process(action=logs)` first.
- `pip install --user` for Python packages; the app's `requirements.txt` must list everything it imports.
- Don't leave debug code, hardcoded paths, or commented-out blocks in the final version.
