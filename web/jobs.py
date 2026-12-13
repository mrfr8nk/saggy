"""Long tasks (PDF projects, notes, exams, images, voice) run in background threads; the page polls /api/jobs/<id>."""
import threading
import time
import uuid

JOBS: dict[str, dict] = {}
_lock = threading.Lock()
KEEP = 6 * 3600


def start(phone: str, kind: str, fn, charge=None) -> str:
    """fn(progress) -> {"files": [{"path", "name"}], "text": str, "meta": {...}}.  charge() is called only when fn succeeds."""
    jid = uuid.uuid4().hex[:16]
    job = {"id": jid, "phone": phone, "kind": kind, "status": "running", "progress": "Starting…", "result": None, "error": "", "ts": time.time()}
    with _lock:
        for k in [k for k, v in JOBS.items() if time.time() - v["ts"] > KEEP]:
            JOBS.pop(k, None)
        JOBS[jid] = job

    def run():
        try:
            res = fn(lambda msg: job.update(progress=msg))
            if charge:
                charge()
            job.update(result=res, status="done", progress="Done")
        except Exception as e:  # noqa: BLE001
            print(f"[web-job] {kind} failed: {e!r}")
            job.update(status="error", error=str(e)[:300] or type(e).__name__)
    threading.Thread(target=run, daemon=True).start()
    return jid


def get(jid: str, phone: str) -> dict | None:
    j = JOBS.get(jid)
    return j if j and j["phone"] == phone else None


def public(j: dict) -> dict:
    r = j["result"] or {}
    return {"id": j["id"], "status": j["status"], "progress": j["progress"], "error": j["error"], "text": r.get("text", ""), "meta": r.get("meta", {}),
            "files": [{"name": f["name"], "index": i, "kind": f.get("kind", "file")} for i, f in enumerate(r.get("files", []))]}
