"""Offline project templates for the `project` tool. Each: description, files, install/run/test commands.
`run` uses {PORT}; servers must listen on 127.0.0.1:$PORT. Templates are a starting point: the agent rewrites them."""

_INDEX = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <link rel="stylesheet" href="{prefix}style.css">
</head>
<body>
  <header class="nav"><strong>{title}</strong><nav><a href="#features">Features</a><a href="#contact">Contact</a></nav></header>
  <main>
    <section class="hero">
      <h1>{title}</h1>
      <p>Replace this with what your product does, in one clear sentence.</p>
      <button id="cta">Get started</button>
      <p id="out" aria-live="polite"></p>
    </section>
    <section id="features" class="grid">
      <article><h3>Fast</h3><p>Describe a benefit.</p></article>
      <article><h3>Simple</h3><p>Describe a benefit.</p></article>
      <article><h3>Yours</h3><p>Describe a benefit.</p></article>
    </section>
  </main>
  <footer id="contact">Built with Sagentic</footer>
  <script src="{prefix}script.js"></script>
</body>
</html>
"""

_CSS = """:root { --bg:#0b1020; --card:#151b30; --text:#e8ecf8; --muted:#97a0bd; --accent:#6c8cff; }
* { box-sizing: border-box; }
body { margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background:var(--bg); color:var(--text); line-height:1.6; }
.nav { display:flex; justify-content:space-between; align-items:center; padding:16px 24px; position:sticky; top:0; background:#0b1020e6; backdrop-filter: blur(8px); }
.nav a { color:var(--muted); margin-left:16px; text-decoration:none; }
.hero { text-align:center; padding:96px 20px 64px; }
.hero h1 { font-size:clamp(2rem, 6vw, 3.5rem); margin:0 0 12px; }
.hero p { color:var(--muted); max-width:560px; margin:0 auto 24px; }
button { background:var(--accent); color:#fff; border:0; border-radius:10px; padding:12px 22px; font-size:1rem; cursor:pointer; }
button:hover { filter:brightness(1.1); }
.grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:16px; padding:24px; max-width:960px; margin:0 auto; }
.grid article { background:var(--card); border-radius:14px; padding:20px; }
footer { text-align:center; color:var(--muted); padding:40px 0; }
"""

_JS = """document.getElementById('cta').addEventListener('click', () => {
  document.getElementById('out').textContent = 'It works! Edit script.js to change this.';
});
"""

TEMPLATES = {
    "static": {
        "description": "Plain HTML/CSS/JS site (landing page, portfolio, small web app). No build step.",
        "files": {"index.html": _INDEX.replace("{prefix}", ""), "style.css": _CSS, "script.js": _JS},
        "install": None,
        "run": "python3 -m http.server {PORT} --bind 127.0.0.1",
        "test": "python3 -c \"import html.parser,sys;html.parser.HTMLParser().feed(open('index.html').read());print('index.html parses')\"",
    },
    "flask": {
        "description": "Python Flask web app with templates, a JSON API route and a pytest test.",
        "files": {
            "app.py": '''import os
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
ITEMS = []


@app.get("/")
def home():
    return render_template("index.html", items=ITEMS)


@app.get("/api/items")
def list_items():
    return jsonify(ITEMS)


@app.post("/api/items")
def add_item():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return jsonify(error="name is required"), 400
    ITEMS.append({"id": len(ITEMS) + 1, "name": name})
    return jsonify(ITEMS[-1]), 201


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
''',
            "templates/index.html": _INDEX.replace("{prefix}", "/static/").replace("<p id=\"out\"", "<ul>{% for i in items %}<li>{{ i.name }}</li>{% endfor %}</ul><p id=\"out\""),
            "static/style.css": _CSS,
            "static/script.js": _JS,
            "requirements.txt": "flask\npytest\n",
            "tests/test_app.py": '''from app import app


def test_home():
    assert app.test_client().get("/").status_code == 200


def test_add_and_list():
    c = app.test_client()
    assert c.post("/api/items", json={"name": "x"}).status_code == 201
    assert c.get("/api/items").get_json()[-1]["name"] == "x"
    assert c.post("/api/items", json={}).status_code == 400
''',
        },
        "install": "pip install --user -q -r requirements.txt",
        "run": "python3 app.py",
        "test": "python3 -m pytest -q",
    },
    "fastapi": {
        "description": "Python FastAPI service with typed models, auto docs at /docs and tests.",
        "files": {
            "main.py": '''from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="{title}")
DB: dict[int, dict] = {}


class ItemIn(BaseModel):
    name: str


@app.get("/")
def root():
    return {"status": "ok", "docs": "/docs"}


@app.post("/items", status_code=201)
def create(item: ItemIn):
    i = len(DB) + 1
    DB[i] = {"id": i, **item.model_dump()}
    return DB[i]


@app.get("/items/{item_id}")
def read(item_id: int):
    if item_id not in DB:
        raise HTTPException(404, "not found")
    return DB[item_id]
''',
            "requirements.txt": "fastapi\nuvicorn\nhttpx\npytest\n",
            "tests/test_main.py": '''from fastapi.testclient import TestClient
from main import app

c = TestClient(app)


def test_root():
    assert c.get("/").json()["status"] == "ok"


def test_create_read():
    r = c.post("/items", json={"name": "a"})
    assert r.status_code == 201
    assert c.get(f"/items/{r.json()['id']}").json()["name"] == "a"
    assert c.get("/items/999").status_code == 404
''',
        },
        "install": "pip install --user -q -r requirements.txt",
        "run": "python3 -m uvicorn main:app --host 127.0.0.1 --port {PORT}",
        "test": "python3 -m pytest -q",
    },
    "express": {
        "description": "Node.js Express server serving a static front end plus a JSON API (needs `npm install`).",
        "files": {
            "package.json": '''{
  "name": "app",
  "version": "1.0.0",
  "private": true,
  "scripts": { "start": "node server.js", "test": "node --test" },
  "dependencies": { "express": "^4.19.2" }
}
''',
            "server.js": '''const express = require("express");
const path = require("path");
const app = express();
app.use(express.json());
app.use(express.static(path.join(__dirname, "public")));

const items = [];
app.get("/api/items", (req, res) => res.json(items));
app.post("/api/items", (req, res) => {
  const name = String(req.body?.name || "").trim();
  if (!name) return res.status(400).json({ error: "name is required" });
  items.push({ id: items.length + 1, name });
  res.status(201).json(items[items.length - 1]);
});

module.exports = app;
if (require.main === module) {
  const port = process.env.PORT || 3000;
  app.listen(port, "127.0.0.1", () => console.log(`listening on ${port}`));
}
''',
            "public/index.html": _INDEX.replace("{prefix}", ""),
            "public/style.css": _CSS,
            "public/script.js": _JS,
            "test/server.test.js": '''const test = require("node:test");
const assert = require("node:assert");
const app = require("../server");

test("api works", async () => {
  const server = app.listen(0, "127.0.0.1");
  const { port } = server.address();
  const r = await fetch(`http://127.0.0.1:${port}/api/items`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: "x" }) });
  assert.strictEqual(r.status, 201);
  server.close();
});
''',
        },
        "install": "npm install --no-audit --no-fund",
        "run": "node server.js",
        "test": "npm test --silent",
    },
    "cli": {
        "description": "Python command-line tool (argparse) with a package layout and pytest tests.",
        "files": {
            "cli.py": '''import argparse


def greet(name: str, shout: bool = False) -> str:
    msg = f"Hello, {name}!"
    return msg.upper() if shout else msg


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="{title}")
    p.add_argument("name")
    p.add_argument("--shout", action="store_true")
    a = p.parse_args(argv)
    print(greet(a.name, a.shout))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
''',
            "tests/test_cli.py": '''from cli import greet


def test_greet():
    assert greet("Ada") == "Hello, Ada!"
    assert greet("Ada", True) == "HELLO, ADA!"
''',
            "requirements.txt": "pytest\n",
        },
        "install": None,
        "run": None,
        "test": "python3 -m pytest -q",
    },
    "telegram-bot": {
        "description": "Telegram bot scaffold (pyTelegramBotAPI): commands, echo handler, .env config. Needs a BotFather token to run.",
        "files": {
            "bot.py": '''import os

import telebot
from dotenv import load_dotenv

load_dotenv()
bot = telebot.TeleBot(os.environ["TELEGRAM_TOKEN"])


@bot.message_handler(commands=["start", "help"])
def start(m):
    bot.reply_to(m, "Hi! Send me any text and I'll echo it.")


@bot.message_handler(func=lambda m: True, content_types=["text"])
def echo(m):
    bot.reply_to(m, m.text)


if __name__ == "__main__":
    print("bot running")
    bot.infinity_polling(skip_pending=True)
''',
            ".env.example": "TELEGRAM_TOKEN=\n",
            "requirements.txt": "pytelegrambotapi\npython-dotenv\n",
            ".gitignore": ".env\n__pycache__/\n",
        },
        "install": "pip install --user -q -r requirements.txt",
        "run": None,
        "test": "python3 -m py_compile bot.py",
    },
    "whatsapp-bot": {
        "description": "WhatsApp bot scaffold (official Cloud API, Flask webhook): signature check, echo reply, .env config. Needs a Meta developer app (token, phone number id, verify token, app secret) and a public https URL for the webhook.",
        "files": {
            "app.py": '''import hashlib
import hmac
import os

import requests
from dotenv import load_dotenv
from flask import Flask, request

load_dotenv()
app = Flask(__name__)

TOKEN = os.environ.get("WA_ACCESS_TOKEN", "")
PHONE_ID = os.environ.get("WA_PHONE_NUMBER_ID", "")
VERIFY_TOKEN = os.environ.get("WA_VERIFY_TOKEN", "")
APP_SECRET = os.environ.get("WA_APP_SECRET", "")
API = f"https://graph.facebook.com/{os.environ.get('WA_GRAPH_VERSION', 'v23.0')}/{PHONE_ID}/messages"


def send_text(to: str, body: str) -> None:
    requests.post(API, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=30, json={
        "messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body[:4096]}})


def signature_ok(raw: bytes, header: str | None) -> bool:
    if not APP_SECRET or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(APP_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[7:])


@app.get("/")
def health():
    return "ok"


@app.get("/webhook")  # Meta calls this once when you save the webhook URL
def verify():
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge", ""), 200
    return "forbidden", 403


@app.post("/webhook")  # every incoming message
def receive():
    raw = request.get_data()
    if not signature_ok(raw, request.headers.get("X-Hub-Signature-256")):
        return "bad signature", 403
    for entry in (request.get_json(silent=True) or {}).get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                if msg.get("type") == "text":
                    send_text(msg["from"], "You said: " + msg["text"]["body"])
    return "ok", 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
''',
            ".env.example": "WA_ACCESS_TOKEN=\nWA_PHONE_NUMBER_ID=\nWA_VERIFY_TOKEN=choose-any-secret\nWA_APP_SECRET=\n",
            "requirements.txt": "flask\nrequests\npython-dotenv\ngunicorn\n",
            ".gitignore": ".env\n__pycache__/\n",
        },
        "install": "pip install --user -q -r requirements.txt",
        "run": None,
        "test": "python3 -m py_compile app.py",
    },
}


# ---- templates stored as real files on disk (agent/template_files/<name>/): safer than giant Python strings ----
from pathlib import Path as _Path

_DISK = _Path(__file__).parent / "template_files"


def _load_dir(name: str) -> dict:
    root = _DISK / name
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in sorted(root.rglob("*")) if p.is_file()}


if (_DISK / "react-vite").is_dir():
    TEMPLATES["react-vite"] = {
        "description": "Modern React: Vite + React 19 + TypeScript + Tailwind v4 + TanStack Router/Query + motion, with a designed editorial "
                       "starter (tokens, Button/Reveal primitives, Home/About/Contact/404). Needs npm install (network).",
        "files": _load_dir("react-vite"), "token": "__TITLE__",
        "install": "npm install --no-audit --no-fund",
        "run": "npm run dev -- --port {PORT} --strictPort",
        "test": "npm run check",
    }


def render(files: dict, title: str, token: str = "{title}") -> dict:
    if token != "{title}":  # template with code that contains literal braces: keep the title safe inside TS/JSON strings
        title = title.replace("\\", "").replace('"', "'").replace("<", "").replace(">", "")
    return {path: content.replace(token, title) if token in content else content for path, content in files.items()}


DEPLOY = {
    "docker-python": {
        "Dockerfile": "FROM python:3.11-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nENV PORT=8000\nCMD [\"sh\", \"-c\", \"{start}\"]\n",
        ".dockerignore": ".git\n.agent\n__pycache__\n.env\nnode_modules\n",
    },
    "docker-node": {
        "Dockerfile": "FROM node:20-slim\nWORKDIR /app\nCOPY package*.json ./\nRUN npm install --omit=dev\nCOPY . .\nENV PORT=8000\nCMD [\"npm\", \"start\"]\n",
        ".dockerignore": ".git\n.agent\nnode_modules\n.env\n",
    },
    "render": {
        "render.yaml": "services:\n  - type: web\n    name: {name}\n    runtime: docker\n    plan: free\n    envVars:\n      - key: PORT\n        value: 8000\n",
    },
}
