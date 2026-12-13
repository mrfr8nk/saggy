# Fundo AI website (liquid glass)

A rebuild of the old BookLoad / `admin-portal` site. It runs **inside the same service as the WhatsApp bot** and shares its engine, so the
website and WhatsApp have the same accounts, plans, credits, library and question bank.

```
web/
  app.py            Flask factory: create_app() (stand-alone) or mount(app) (inside the WhatsApp service)
  auth.py           phone + password accounts, signed tokens, admin login, throttling
  jobs.py           background jobs for long tasks (PDF projects, notes, exams, images, voice)
  routes/
    account.py      sign up / log in / reset / profile / plans config / schools / gift codes / support
    study.py        chat, images, project PDF, AI Notebook, mock exams, quiz, voice
    library.py      browser (category > level > grade > subject > numbered list), downloads, uploads, requests
    billing.py      Paynow EcoCash + proof-of-payment screenshot
    admin.py        stats, students, payments, uploads, library links, requests, gift codes, notices, Mongo sync
  static/           no-build front end (HTML + CSS + vanilla JS)
    index.html  css/style.css  js/{core,pages,tools,admin}.js  img/logo.png
```

## Run it
* **With the bot (default):** nothing to do. `gunicorn 'bot:create_app()'` serves the site at `/` and the webhook at `/webhook`. `FUNDO_WEB=0` turns the site off.
* **Website only (no WhatsApp credentials):** `python -m web.app` (dev) or `gunicorn -w 1 --threads 16 'web.app:create_app()'`. **Deploy just this site on Render:** `web/Dockerfile` + `render-web.yaml` (Blueprint → `mrfr8nk/Sagentic`, branch `main`, file `render-web.yaml`; set `AGNES_API_KEYS`, `ADMIN_PASSWORD`, and `DATA_DIR=/data` on the attached disk; the site serves at `/`, health check at `/healthz`).

Set `AGNES_API_KEYS` (and `GEMINI_API_KEYS` for images/voice), `ADMIN_PASSWORD`, optionally `MONGODB_URI`, `CDN_API_KEY`, `PAYNOW_*`, `PAY_*`. See `.env.example`.

## How accounts work
* Students sign up with their WhatsApp number + password. The same number on WhatsApp = the same plan and credits.
* A number that already used the bot must prove it owns the number: send **weblink** to the bot, enter the 6-digit code (also used for "forgot password").
* Admin: `ADMIN_USERNAME` / `ADMIN_PASSWORD` env vars at `/#/admin`. Without `ADMIN_PASSWORD` the admin page is disabled. There are no built-in passwords.

## Design
White `#FFFFFF`, cyan accent `#00C8F0`, deep-navy text `#101B40`, royal-blue navigation and section tags, green-gradient CTAs, bold slightly italic headings
(Plus Jakarta Sans), glass cards with blur, floating educational icons and an original 3D-style robot mascot drawn in SVG.
Maths is rendered with KaTeX, markdown with marked + DOMPurify (loaded from cdnjs).

## What changed from the old site
* The old AI endpoints (NVIDIA / BK9 style keys hard-coded in `server.js`) are gone. Text AI is Agnes, images/voice are Gemini, all through the keys in your env.
* Node/Express/Mongoose/React-Vite is replaced by Python/Flask + a no-build front end. Mongo is an optional mirror (`MONGODB_URI`), as in the bot.
* Hard-coded secrets in the old repo (Mongo URI + password, admin login, NVIDIA key, CDN key) were not copied. **Rotate them** if they were ever public.
* Not ported: the old public landing "team members" editor and the "special event" scheduler (use the admin "Unlimited for everyone" switch instead).

## Not tested live
Gemini image/voice, Paynow, a real MongoDB and real CDN downloads (all stubbed in tests). The API, job flow, plans/limits, payments-by-proof, admin and
library browsing are covered by `tests/test_web.py`; the UI was checked in Chromium at desktop and phone widths.
