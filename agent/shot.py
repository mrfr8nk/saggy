"""Run as a subprocess (python -I shot.py URL OUT WIDTH HEIGHT FULL): screenshot a page with Playwright or a Chromium CLI."""
import shutil
import subprocess
import sys

url, out, width, height, full = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5] == "1"
ARGS = ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]
try:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        pg = b.new_page(viewport={"width": width, "height": height})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)[:200]))
        pg.on("console", lambda m: errors.append("console.error: " + m.text[:200]) if m.type == "error" else None)
        pg.goto(url, wait_until="networkidle", timeout=20000)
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
