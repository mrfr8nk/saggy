"""Fundo AI website server.  Run:  python -m web.app   (dev)   or   gunicorn -w 1 --threads 16 'web.app:create_app()'"""
import os
from pathlib import Path

from flask import Flask, Response, jsonify, send_from_directory

STATIC = Path(__file__).parent / "static"
SITE = os.environ.get("SITE_URL", "https://fundoai.cv").rstrip("/")

# path -> (title, description).  Rendered into <head> on the server so crawlers and link previews see real content.
PAGES = {
    "/": ("Fundo AI | AI study tutor for ZIMSEC & Cambridge students", "Fundo AI is Zimbabwe's all-in-one AI study assistant: revision notes, mock exams from real ZIMSEC & Cambridge past papers, school projects, a study library, images and websites. On the web and WhatsApp."),
    "/features": ("Features | Fundo AI", "AI tutor chat, revision notes, ZIMSEC & Cambridge mock exams, school-based project PDFs, flash quizzes, a past-paper library, images, voice replies and code help."),
    "/plans": ("Plans & pricing | Fundo AI", "Start free, then upgrade from $1 a month. Pay with EcoCash via Paynow or upload proof of payment. More chats, PDFs, mock exams and credits."),
    "/about": ("About Fundo AI", "Fundo AI is built in Harare by Darrell Mucheri and Synapex Developers to help Zimbabwean learners study smarter, from Primary to University."),
    "/help": ("Help & contact | Fundo AI", "Answers to common questions about Fundo AI, payments, WhatsApp linking and accounts. Message us on WhatsApp +263 77 604 6121."),
    "/privacy": ("Privacy policy | Fundo AI", "How Fundo AI handles your data."),
    "/terms": ("Terms of use | Fundo AI", "The rules for using Fundo AI."),
    "/login": ("Log in | Fundo AI", "Log in to your Fundo AI account."),
    "/signup": ("Create a free account | Fundo AI", "Join Fundo AI free: notes, mock exams, projects and a full past-paper library for ZIMSEC & Cambridge."),
    "/reset": ("Reset password | Fundo AI", "Reset your Fundo AI password with a WhatsApp code."),
}
_PRIVATE = ("/app", "/admin")


def _seo(path: str) -> tuple[str, str]:
    import html
    path = path.rstrip("/") or "/"
    title, desc = PAGES.get(path, PAGES["/"])
    private = path.startswith(_PRIVATE)
    if private:
        title, desc = "Fundo AI", PAGES["/"][1]
    url = SITE + (path if path in PAGES else "/")
    e = html.escape
    tags = (f'<title>{e(title)}</title><meta name="description" content="{e(desc)}">'
            f'<link rel="canonical" href="{url}">'
            f'<meta name="robots" content="{"noindex,nofollow" if private or path in ("/login", "/signup", "/reset") else "index,follow,max-image-preview:large"}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="Fundo AI"><meta property="og:url" content="{url}">'
            f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">'
            f'<meta property="og:image" content="{SITE}/img/og.jpg"><meta name="twitter:card" content="summary_large_image">'
            f'<meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta name="twitter:image" content="{SITE}/img/og.jpg">')
    return tags, path


def spa(path: str):
    """Serve index.html with per-page SEO tags. Unknown public paths return the app with a 404 status."""
    tags, p = _seo(path)
    page = (STATIC / "index.html").read_text(encoding="utf-8").replace("<!--SEO-->", tags).replace("__SITE__", SITE)
    known = p in PAGES or p.startswith(_PRIVATE)
    return Response(page, status=200 if known else 404, mimetype="text/html")


def create_app() -> Flask:
    """Stand-alone website (no WhatsApp bot in this process)."""
    return mount(Flask(__name__, static_folder=None))


def mount(app: Flask) -> Flask:
    """Add the website to a Flask app: either a fresh one, or the WhatsApp webhook app so one service runs both."""
    app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024
    from .routes import account, admin, billing, library, media, study
    for m in (account, study, library, billing, admin, media):
        app.register_blueprint(m.bp)

    @app.after_request
    def headers(r):
        r.headers.setdefault("X-Content-Type-Options", "nosniff")
        r.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return r

    @app.get("/healthz")
    def healthz():
        return jsonify(ok=True)

    @app.errorhandler(413)
    def too_big(_):
        return jsonify(error="That file is too big (30 MB max)."), 413

    @app.errorhandler(404)
    def nf(_):
        from flask import request
        if request.path.startswith("/api/"):
            return jsonify(error="Not found."), 404
        return spa(request.path)

    @app.get("/robots.txt")
    def robots():
        return Response(f"User-agent: *\nAllow: /\nDisallow: /app\nDisallow: /admin\nDisallow: /api/\n\nSitemap: {SITE}/sitemap.xml\n", mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap():
        urls = "".join(f"<url><loc>{SITE}{p if p != '/' else '/'}</loc><changefreq>weekly</changefreq><priority>{'1.0' if p == '/' else '0.7'}</priority></url>" for p in PAGES)
        return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', mimetype="application/xml")

    @app.route("/")
    def index():
        return spa("/")

    @app.route("/<path:p>")
    def static_files(p):
        if p.startswith("api/"):
            return jsonify(error="Not found."), 404
        f = STATIC / p
        return send_from_directory(STATIC, p) if f.is_file() else spa("/" + p)
    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
