"""Run as a subprocess (python -I design_review.py URL OUTDIR PREFIX): objective UI review at mobile/tablet/desktop.
Prints one JSON object: screenshots, per-viewport checks, issues, score. Screenshots are for a vision model / the user."""
import json
import sys

url, outdir, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
VIEWS = [("mobile", 390, 844), ("tablet", 820, 1180), ("desktop", 1440, 900)]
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

PROBE = r"""() => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = (c) => { cv.clearRect(0,0,1,1); cv.fillStyle = '#000'; cv.fillStyle = c; cv.fillRect(0,0,1,1);
    const d = cv.getImageData(0,0,1,1).data; return [d[0], d[1], d[2], d[3]/255]; };
  const lum = ([r,g,b]) => { const f = v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }; return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b); };
  const bgOf = (el) => { let rgb=[255,255,255]; const chain=[]; for (let e=el; e; e=e.parentElement) chain.push(e);
    for (const e of chain.reverse()) { const c = rgba(getComputedStyle(e).backgroundColor); if (c[3] > 0) rgb = rgb.map((v,i)=>Math.round(c[i]*c[3]+v*(1-c[3]))); } return rgb; };
  const vis = (el) => { const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05; };
  const out = {};
  const de = document.documentElement;
  out.overflow_x = de.scrollWidth - de.clientWidth;
  out.doc_height = de.scrollHeight;
  out.h1 = document.querySelectorAll('h1').length;
  out.lang = !!de.getAttribute('lang');
  out.viewport_meta = !!document.querySelector('meta[name=viewport]');
  out.title = !!document.title.trim();
  out.description = !!document.querySelector('meta[name=description]');
  out.main = !!document.querySelector('main,[role=main]');
  out.imgs_no_alt = [...document.images].filter(i => !i.hasAttribute('alt')).length;
  out.broken_imgs = [...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.src).length;
  out.unlabelled_inputs = [...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(i =>
    !(i.labels && i.labels.length) && !i.getAttribute('aria-label') && !i.getAttribute('aria-labelledby') && !i.title).length;
  out.buttons_no_name = [...document.querySelectorAll('button,a[href]')].filter(b => vis(b) &&
    !(b.textContent.trim() || b.getAttribute('aria-label') || b.getAttribute('title') || b.querySelector('img[alt]:not([alt=""])'))).length;
  const small = [];
  for (const el of document.querySelectorAll('a[href],button,[role=button],input:not([type=hidden]),select,textarea')) {
    if (!vis(el)) continue; const r = el.getBoundingClientRect();
    if (r.width < 44 || r.height < 40) small.push((el.textContent || el.getAttribute('aria-label') || el.tagName).trim().slice(0, 24));
  }
  out.small_targets = small.length; out.small_targets_examples = small.slice(0, 4);
  const low = []; let tiny = 0, checked = 0;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode() && checked < 400) {
    const t = walker.currentNode; if (!t.textContent.trim()) continue; const el = t.parentElement;
    if (!el || seen.has(el) || !vis(el)) continue; seen.add(el); checked++;
    const s = getComputedStyle(el); const fs = parseFloat(s.fontSize);
    if (fs < 12) tiny++;
    const fg = rgba(s.color), bg = bgOf(el);
    const fgm = fg.slice(0,3).map((v,i)=>Math.round(v*fg[3]+bg[i]*(1-fg[3])));
    const l1 = lum(fgm), l2 = lum(bg), ratio = (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);
    const large = fs >= 24 || (fs >= 18.66 && +s.fontWeight >= 700);
    if (ratio < (large ? 3 : 4.5)) low.push(el.textContent.trim().slice(0, 28) + ' (' + ratio.toFixed(1) + ':1)');
  }
  out.low_contrast = low.length; out.low_contrast_examples = low.slice(0, 4); out.tiny_text = tiny;
  const body = parseFloat(getComputedStyle(document.body).fontSize); out.body_font_px = body;
  const fams = new Set(); for (const el of document.querySelectorAll('h1,h2,h3,p,a,button')) if (vis(el)) fams.add(getComputedStyle(el).fontFamily.split(',')[0].trim());
  out.font_families = [...fams].slice(0, 6);
  const sizes = new Set(); for (const el of document.querySelectorAll('h1,h2,h3,h4,p,li,a,button,span')) if (vis(el)) sizes.add(Math.round(parseFloat(getComputedStyle(el).fontSize)));
  out.distinct_font_sizes = sizes.size;
  const h1 = document.querySelector('h1'); out.h1_px = h1 ? parseFloat(getComputedStyle(h1).fontSize) : 0;
  out.sections = document.querySelectorAll('section').length;
  const lines = document.querySelectorAll('p'); let longest = 0; for (const p of lines) { const w = p.getBoundingClientRect().width, f = parseFloat(getComputedStyle(p).fontSize); if (f) longest = Math.max(longest, Math.round(w / (f * 0.5))); }
  out.max_line_chars = longest;
  return out;
}"""

SCROLL = r"""async () => { const h = document.documentElement.scrollHeight; for (let y = 0; y < h; y += 500) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 90)); } window.scrollTo(0, 0); await new Promise(r => setTimeout(r, 250)); }"""


def main():
    from playwright.sync_api import sync_playwright
    res = {"url": url, "viewports": {}, "js_errors": [], "failed_requests": []}
    with sync_playwright() as p:
        b = p.chromium.launch(args=ARGS)
        for name, w, h in VIEWS:
            ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", device_scale_factor=1,
                                is_mobile=(name == "mobile"), has_touch=(name == "mobile"))
            pg = ctx.new_page()
            st = track(pg)
            pg.on("pageerror", lambda e: res["js_errors"].append(str(e)[:160]))
            pg.on("console", lambda m: res["js_errors"].append("console: " + m.text[:160]) if m.type == "error" else None)
            pg.on("requestfailed", lambda r: res["failed_requests"].append(r.url[:120]))
            pg.goto(url, wait_until="load", timeout=25000)
            settle(pg, st)
            pg.evaluate(SCROLL)
            info = pg.evaluate(PROBE)
            path = f"{outdir}/{prefix}_{name}.png"
            pg.screenshot(path=path, full_page=True)
            res["viewports"][name] = {"width": w, "screenshot": path, **info}
            ctx.close()
        b.close()
    res["js_errors"] = list(dict.fromkeys(res["js_errors"]))[:6]
    res["failed_requests"] = list(dict.fromkeys(res["failed_requests"]))[:6]
    issues, score = [], 100

    def hit(sev, msg, pts):
        nonlocal score
        issues.append({"severity": sev, "issue": msg})
        score -= pts
    m, d = res["viewports"]["mobile"], res["viewports"]["desktop"]
    for n, v in res["viewports"].items():
        if v["overflow_x"] > 1:
            hit("high", f"Horizontal scroll at {n} ({v['width']}px): content is {v['overflow_x']}px too wide", 12)
    if not m["viewport_meta"]:
        hit("high", "Missing <meta name=viewport>: page will not be responsive on phones", 12)
    if d["h1"] != 1:
        hit("medium", f"Page has {d['h1']} <h1> (want exactly 1)", 5)
    if d["low_contrast"]:
        hit("high", f"{d['low_contrast']} text elements fail WCAG contrast, e.g. {d['low_contrast_examples']}", min(20, 4 + 2 * d["low_contrast"]))
    if m["small_targets"]:
        hit("medium", f"{m['small_targets']} tap targets under 44x40px on mobile, e.g. {m['small_targets_examples']}", min(10, 2 + m["small_targets"]))
    if d["imgs_no_alt"]:
        hit("medium", f"{d['imgs_no_alt']} images without alt", 5)
    if d["broken_imgs"]:
        hit("high", f"{d['broken_imgs']} broken images", 8)
    if d["unlabelled_inputs"]:
        hit("medium", f"{d['unlabelled_inputs']} form fields without a label", 5)
    if d["buttons_no_name"]:
        hit("medium", f"{d['buttons_no_name']} buttons/links with no accessible name (icon-only needs aria-label)", 5)
    if m["body_font_px"] < 15 or m["tiny_text"]:
        hit("medium", f"Small text: body {m['body_font_px']}px, {m['tiny_text']} elements under 12px", 5)
    if m["h1_px"] and m["h1_px"] < 28:
        hit("medium", f"Mobile h1 is only {m['h1_px']:.0f}px: weak hierarchy", 4)
    if d["max_line_chars"] > 90:
        hit("low", f"Paragraph lines ~{d['max_line_chars']} characters wide; cap at ~65-75ch (max-w-prose)", 3)
    if len(d["font_families"]) > 3:
        hit("low", f"{len(d['font_families'])} font families in use; keep to 2", 3)
    if d["distinct_font_sizes"] > 12:
        hit("low", f"{d['distinct_font_sizes']} distinct font sizes; use a type scale", 3)
    for k, label in (("lang", "<html lang>"), ("title", "<title>"), ("description", "meta description"), ("main", "<main> landmark")):
        if not d[k]:
            hit("low", f"Missing {label}", 2)
    if res["js_errors"]:
        hit("high", f"JavaScript errors: {res['js_errors'][:2]}", 10)
    if res["failed_requests"]:
        hit("medium", f"Failed requests: {res['failed_requests'][:2]}", 4)
    res["issues"], res["automated_score"] = issues, max(0, score)
    print(json.dumps(res))


try:
    main()
except ImportError:
    print(json.dumps({"error": "NO_BROWSER"}))
    sys.exit(3)
