"""Run as a subprocess (python -I shot.py URL OUT WIDTH HEIGHT FULL): screenshot a page with Playwright or a Chromium CLI."""
import shutil
import subprocess
import sys

url, out, width, height, full = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5] == "1"
ARGS = ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]


def track(page):
    """Count in-flight requests (websockets/HMR do not count) so we can wait for 'quiet' instead of Playwright's fixed 500 ms networkidle."""
    st = {"n": 0}
    page.on("request", lambda r: st.__setitem__("n", st["n"] + 1))
    for ev in ("requestfinished", "requestfailed"):
        page.on(ev, lambda r: st.__setitem__("n", max(0, st["n"] - 1)))
    return st


def settle(page, st, cap=3.0, quiet=0.15):
    """After `load`: wait until no request has been in flight for `quiet` s (max `cap` s) and web fonts are ready."""
    import time
    t0, calm = time.monotonic(), None
    while time.monotonic() - t0 < cap:
        if st["n"] == 0:
            calm = calm or time.monotonic()
            if time.monotonic() - calm >= quiet:
                break
        else:
            calm = None
        page.wait_for_timeout(40)
    try:
        page.evaluate("document.fonts && document.fonts.ready")
    except Exception:
        pass
try:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        pg = b.new_page(viewport={"width": width, "height": height})
        errors = []
        st = track(pg)
        pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
        pg.on("console", lambda m: errors.append("console.error: " + m.text[:200]) if m.type == "error" else None)
        pg.goto(url, wait_until="load", timeout=20000)
        settle(pg, st)
        pg.screenshot(path=out, full_page=full)
        b.close()
    print("OK" + (" js_errors=" + " | ".join(errors[:5]) if errors else ""))
except ImportError:
    exe = next((shutil.which(n) for n in ("chromium", "chromium-browser", "google-chrome", "chrome") if shutil.which(n)), None)
    if not exe:
        print("NO_BROWSER")
        sys.exit(3)
    r = subprocess.run([exe, "--headless=new", *ARGS, f"--window-size={width},{height}", f"--screenshot={out}", url],
                       capture_output=True, text=True, timeout=40)
    print("OK" if r.returncode == 0 else "FAIL " + r.stderr[-300:])
