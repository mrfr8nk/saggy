"""Tiny local website used to test the web agent: login form, cookie, JS button, a page with problems, a 404 link."""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

HOME = """<!doctype html><html lang="en"><head><title>Test Shop</title><meta name="viewport" content="width=device-width"></head><body>
<h1>Test Shop</h1><a href="/about">About us</a>
<button id="hi" onclick="document.getElementById('out').textContent='Hello from JS'">Say hi</button><p id="out"></p>
<form method="post" action="/login"><label for="e">Email</label><input id="e" name="email" type="email">
<label for="p">Password</label><input id="p" name="password" type="password">
<label><input type="checkbox" name="remember"> Remember me</label>
<select name="plan"><option value="free">Free</option><option value="pro">Pro</option></select>
<button type="submit">Sign in</button></form>
<script>console.error('boom from test page')</script></body></html>"""
ABOUT = '<html><head></head><body><h2>About</h2><img src="x.png"><a href="/missing">dead link</a><input name="q"></body></html>'


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, headers=()):
        self.send_response(code)
        self.send_header("content-type", "text/html")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.path == "/":
            self._send(200, HOME)
        elif self.path == "/about":
            self._send(200, ABOUT)
        elif self.path == "/dash":
            ok = "sid=abc" in (self.headers.get("cookie") or "")
            self._send(200, "<html><body><h1>Welcome back</h1></body></html>") if ok else self._send(302, "", [("location", "/")])
        else:
            self._send(404, "nope")

    def do_POST(self):
        data = parse_qs(self.rfile.read(int(self.headers.get("content-length", 0))).decode())
        if data.get("password") == ["secret"]:
            self._send(302, "", [("location", "/dash"), ("set-cookie", "sid=abc; Path=/; Max-Age=3600")])
        else:
            self._send(401, "<html><body><h1>Wrong password</h1></body></html>")

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
