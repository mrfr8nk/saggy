"""Fundo AI website server.  Run:  python -m web.app   (dev)   or   gunicorn -w 1 --threads 16 'web.app:create_app()'"""
import os
from pathlib import Path

from flask import Flask, jsonify, send_from_directory

STATIC = Path(__file__).parent / "static"


def create_app() -> Flask:
    """Stand-alone website (no WhatsApp bot in this process)."""
    return mount(Flask(__name__, static_folder=None))


def mount(app: Flask) -> Flask:
    """Add the website to a Flask app: either a fresh one, or the WhatsApp webhook app so one service runs both."""
    app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024
    from .routes import account, admin, billing, library, study
    for m in (account, study, library, billing, admin):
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
        return send_from_directory(STATIC, "index.html")

    @app.route("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.route("/<path:p>")
    def static_files(p):
        if p.startswith("api/"):
            return jsonify(error="Not found."), 404
        f = STATIC / p
        return send_from_directory(STATIC, p) if f.is_file() else send_from_directory(STATIC, "index.html")
    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
