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
  client/           React + TypeScript source (the UI)
    src/main.tsx App.tsx           entry + router switch
    src/lib/    api, store (auth, theme, toasts), hash router, markdown+KaTeX, brand constants
    src/ui/     design-system components (Button, Card, Field, Tabs, Modal, Toasts…), Icon set, Mascot
    src/pages/  Public (landing, plans, FAQ…), Auth, Admin
    src/app/    Shell (sidebar, ⌘K palette, tab bar), Tools (chat, image, project, notebook, mock, quiz, voice), Library, Account (dashboard, plans, profile)
    src/styles/app.css             tokens, light/dark themes, layout
    build.mjs                      esbuild bundler -> ../static/dist
  static/           what the Flask server serves
    index.html  dist/app.js app.css fonts/   (built output, committed so Python hosting needs no Node)
    img/  logo, mascot (from the Fundo AI 2.0 poster), poster
```

## Working on the UI
```
cd web/client
npm install        # react, react-dom, katex, marked, dompurify + esbuild, typescript, @types/*
npm run dev        # rebuilds on save (open the Flask server in another terminal)
npm run build      # writes ../static/dist
npm run typecheck
```
Dark mode, the ⌘/Ctrl-K command palette, skeleton loaders and toasts are built in. Maths is rendered by KaTeX bundled into the app (no CDN needed).

## Run it
* **With the bot (default):** nothing to do. `gunicorn 'bot:create_app()'` serves the site at `/` and the webhook at `/webhook`. `FUNDO_WEB=0` turns the site off.
* **Website only (no WhatsApp credentials):** `python -m web.app` (dev) or `gunicorn -w 1 --threads 16 'web.app:create_app()'`.

Set `AGNES_API_KEYS` (and `GEMINI_API_KEYS` for images/voice), `ADMIN_PASSWORD`, optionally `MONGODB_URI`, `CDN_API_KEY`, `PAYNOW_*`, `PAY_*`. See `.env.example`.

## How accounts work
* Students sign up with their WhatsApp number + password. The same number on WhatsApp = the same plan and credits.
* A number that already used the bot must prove it owns the number: send **weblink** to the bot, enter the 6-digit code (also used for "forgot password").
* Admin: `ADMIN_USERNAME` / `ADMIN_PASSWORD` env vars at `/#/admin`. Without `ADMIN_PASSWORD` the admin page is disabled. There are no built-in passwords.

## Design
Layout ideas from Wiremit (audience tabs, trust marquee, feature cards, FAQ, CTA band) and HTTP Injector (eyebrow labels, bento feature grid, stats row), using the
Fundo AI 2.0 poster palette: royal blue, cyan, green gradient CTAs, deep navy, bold italic Plus Jakarta Sans headings. The mascot is the one from the poster.
There are no invented user numbers or reviews on the site; the stats shown are facts about the product.

## What changed from the old site
* The old AI endpoints (NVIDIA / BK9 style keys hard-coded in `server.js`) are gone. Text AI is Agnes, images/voice are Gemini, all through the keys in your env.
* Node/Express/Mongoose/React-Vite is replaced by Python/Flask + a no-build front end. Mongo is an optional mirror (`MONGODB_URI`), as in the bot.
* Hard-coded secrets in the old repo (Mongo URI + password, admin login, NVIDIA key, CDN key) were not copied. **Rotate them** if they were ever public.
* Not ported: the old public landing "team members" editor and the "special event" scheduler (use the admin "Unlimited for everyone" switch instead).

## Not tested live
Gemini image/voice, Paynow, a real MongoDB and real CDN downloads (all stubbed in tests). The API, job flow, plans/limits, payments-by-proof, admin and
library browsing are covered by `tests/test_web.py`; the UI was checked in Chromium at desktop and phone widths.
