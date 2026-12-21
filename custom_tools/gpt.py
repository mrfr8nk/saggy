import json, os, subprocess, glob, sys, datetime, time

DRIVER = r'''
import json, time, base64, os, sys, glob, datetime

job = os.environ.get("GPT_JOB", "job")
ws = os.getcwd()
SESSION = os.path.join(ws, "gpt_session.json")

def _ensure_playwright():
    for pat in (os.path.join(ws, ".local", "lib", "python3*", "site-packages"),
                os.path.join(os.path.expanduser("~"), ".local", "lib", "python3*", "site-packages")):
        for sp in glob.glob(pat):
            if sp not in sys.path:
                sys.path.insert(0, sp)
    from playwright.sync_api import sync_playwright
    return sync_playwright

def write_result(obj):
    with open(os.path.join(ws, "gpt_job_%s.json" % job), "w") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False)

cfg = json.load(open(os.path.join(ws, "_gpt_args_%s.json" % job)))
prompt = cfg["prompt"]
wait_max = int(cfg.get("wait_seconds", 80))
cid = cfg.get("conversation_id") or None
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

def main():
    try:
        def stop_visible(pg):
            return pg.evaluate(
                "() => { const b = document.querySelector('button[aria-label=\"Stop generating\"]');"
                " return b ? (b.offsetParent !== null) : false; }")
        body, dom_fallback = "", ""
        sp = _ensure_playwright()
        with sp() as p:
            b = p.chromium.launch(headless=True, args=["--no-sandbox"])
            ctx_kwargs = dict(user_agent=UA, viewport={"width": 1400, "height": 900}, locale="en-US")
            if os.path.exists(SESSION):
                ctx_kwargs["storage_state"] = SESSION
            ctx = b.new_context(**ctx_kwargs)
            pg = ctx.new_page()
            cdp = ctx.new_cdp_session(pg); cdp.send("Network.enable"); updates = {}
            def on_cdp(ev, params):
                rid = params.get("requestId")
                if ev == "Network.requestWillBeSent" and "conversation/updates" in params["request"]["url"]:
                    updates["rid"] = rid
                elif ev in ("Network.loadingFinished", "Network.loadingFailed") and rid == updates.get("rid"):
                    updates["done"] = True
            for ev in ("Network.requestWillBeSent", "Network.loadingFinished", "Network.loadingFailed"):
                cdp.on(ev, lambda params, _ev=ev: on_cdp(_ev, params))

            url = ("https://chatgpt.com/c/" + cid) if cid else "https://chatgpt.com"
            pg.goto(url, wait_until="domcontentloaded", timeout=60000)
            pg.wait_for_timeout(3000 if not os.path.exists(SESSION) else 1200)
            for lbl in ("Accept all", "Reject non-essential"):
                try:
                    btn = pg.wait_for_selector('button:has-text("' + lbl + '")', timeout=1500)
                    if btn:
                        btn.click(); break
                except Exception:
                    pass
            pg.wait_for_timeout(400)
            ta = pg.query_selector("textarea") or pg.query_selector("div[contenteditable='true']")
            if ta: ta.click()
            pg.keyboard.type(prompt, delay=10)
            pg.wait_for_timeout(500)
            pg.keyboard.press("Enter")

            saw = done = False; t0 = time.time()
            while time.time() - t0 < wait_max:
                if stop_visible(pg): saw = True
                elif saw: done = True; break
                if updates.get("done"): done = True; break
                time.sleep(1)
            if not done: time.sleep(4)

            if updates.get("rid"):
                time.sleep(1)
                try:
                    r = cdp.send("Network.getResponseBody", {"requestId": updates["rid"]})
                    body = (base64.b64decode(r["body"]).decode("utf-8", "replace")
                            if r.get("base64Encoded") else r.get("body", ""))
                except Exception:
                    body = ""
            if not body:
                try:
                    full = pg.evaluate("document.body.innerText")
                    i = full.rfind(prompt)
                    dom_fallback = full[i + len(prompt):].strip() if i != -1 else full[-2000:].strip()
                except Exception:
                    dom_fallback = ""
            try:
                ctx.storage_state(path=SESSION)
            except Exception:
                pass
            b.close()

        events = []
        for line in (body or "").strip().splitlines():
            line = line.strip()
            if not line: continue
            try: events.append(json.loads(line))
            except Exception:
                dec = json.JSONDecoder(); idx = 0
                while idx < len(line):
                    while idx < len(line) and line[idx] in " \t": idx += 1
                    if idx >= len(line): break
                    obj, idx = dec.raw_decode(line, idx); events.append(obj)

        conv = next((e["detail"].get("conversationId") for e in events
                     if e.get("type") == "control" and "conversationId" in e.get("detail", {})), cid)
        opid = next((e["detail"].get("operationId") for e in events if e.get("type") == "control"), None)
        final = max((e for e in events if e.get("type") == "content" and e.get("references")),
                    key=lambda e: e.get("revision", 0), default=None)
        blocks = []
        if final:
            for r in final["references"]:
                data = r.get("data") or {}; inner = data.get("data") or {}
                if data.get("widget_type") == "code_block" or inner.get("widget_type") == "code_block":
                    blocks.append({"language": inner.get("language") or data.get("language"),
                                   "code": inner.get("content") or data.get("content")})
        text = ""
        ce = sorted((e for e in events if e.get("type") == "content"),
                    key=lambda e: e.get("revision", 0))
        for e in reversed(ce):
            md = e.get("markdown") or ""
            if not md:
                md = (e.get("dil") or {}).get("fallbackMarkdown") or ""
            if md.strip():
                text = md.strip(); break
        write_result({"status": "done", "prompt": prompt, "body": body, "events": events,
                      "conversationId": conv, "operationId": opid, "code_blocks": blocks,
                      "assistant_text": text, "dom_fallback": dom_fallback,
                      "ts": datetime.datetime.now().isoformat()})
    except Exception as ex:
        import traceback
        write_result({"status": "error", "prompt": prompt, "error": str(ex),
                      "trace": traceback.format_exc()[-800:],
                      "ts": datetime.datetime.now().isoformat()})

if __name__ == "__main__":
    main()
'''


def _job_file(job):
    return os.path.join(os.getcwd(), "gpt_job_%s.json" % job)


def run(args):
    if args.get("smoke"):
        return {"ok": True, "note": "smoke check passed"}

    mode = args.get("mode", "launch")
    ws = os.getcwd()
    py = "/usr/bin/python3"

    if mode == "poll":
        job = args.get("job")
        if not job:
            last = os.path.join(ws, "gpt_last_job.txt")
            if os.path.exists(last):
                job = open(last).read().strip()
        if not job:
            return {"ok": False, "error": "job required for poll (no last job found)"}
        f = _job_file(job)
        if not os.path.exists(f):
            return {"ok": True, "job": job, "ready": False,
                    "note": "still running - poll again in a few seconds"}
        data = json.load(open(f))
        if data.get("status") == "error":
            return {"ok": False, "job": job, "error": data.get("error"),
                    "trace": data.get("trace", "")}
        events = data.get("events", [])
        body = data.get("body", "")
        text = data.get("assistant_text", "") or data.get("dom_fallback", "")
        types = ({t: sum(1 for e in events if e.get("type") == t)
                  for t in dict.fromkeys(e.get("type") for e in events)} if events else {})
        out = {"ok": True, "job": job, "ready": True,
               "conversationId": data.get("conversationId"),
               "operationId": data.get("operationId"),
               "n_events": len(events), "event_type_counts": types,
               "code_blocks": data.get("code_blocks", []),
               "assistant_text": (text[:4000] if text else None),
               "raw_stream_chars": len(body),
               "result_file": f}
        if args.get("include_raw") and events:
            out["raw_events"] = events
        if out["assistant_text"]:
            out["continue_with"] = {"mode": "launch", "conversation_id": out["conversationId"]}
        return out

    prompt = (args.get("prompt") or "").strip()
    if not prompt:
        return {"ok": False, "error": "prompt is required"}
    wait_max = int(args.get("wait_seconds", 80))
    cid = args.get("conversation_id")
    job = "j" + datetime.datetime.now().strftime("%H%M%S") + str(int(time.time()) % 1000)

    args_path = os.path.join(ws, "_gpt_args_%s.json" % job)
    driver_path = os.path.join(ws, "_gpt_driver_%s.py" % job)
    with open(args_path, "w") as fh:
        json.dump({"prompt": prompt, "wait_seconds": wait_max,
                   "conversation_id": cid}, fh)
    with open(driver_path, "w") as fh:
        fh.write(DRIVER)

    env = dict(os.environ)
    pkgs = glob.glob(os.path.join(ws, ".local", "lib", "python3*", "site-packages")) + \
        glob.glob(os.path.join(os.path.expanduser("~"), ".local", "lib", "python3*", "site-packages"))
    if pkgs:
        env["PYTHONPATH"] = os.pathsep.join(list(dict.fromkeys(pkgs)) + [env.get("PYTHONPATH", "")])
    env["GPT_JOB"] = job

    print("::say:: ChatGPT job started: " + prompt[:60])
    proc = subprocess.Popen([py, driver_path], cwd=ws, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)
    with open(os.path.join(ws, "gpt_last_job.txt"), "w") as fh:
        fh.write(job)
    return {"ok": True, "job": job, "started": True, "pid": proc.pid,
            "session_reused": os.path.exists(os.path.join(ws, "gpt_session.json")),
            "conversation_continued": bool(cid),
            "note": "launched in background; poll with mode='poll' and job=%s" % job}
