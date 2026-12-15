"""Materials library: syllabuses, past papers, marking schemes, textbooks, notes. Starts empty; students upload, the owner approves.

Free students get FREE_DAILY downloads a day; paid plans are unlimited. Every 3rd approved upload earns a bonus (plans.reward_upload).
"""
import hashlib
import json
import os
import re
import time
import shutil
from pathlib import Path

from settings import DATA_DIR

from . import plans, store

DIR = DATA_DIR / "library"
CATEGORIES = {"syllabus": "Syllabuses", "paper": "Past exam papers", "marking": "Marking schemes", "textbook": "Textbooks", "notes": "Study notes"}
FREE_DAILY = 5
MAX_BYTES = 25 * 1024 * 1024


def search(q: str = "", category: str | None = None, limit: int = 10) -> list[dict]:
    return store.materials("approved", category=category, q=q or None, limit=limit)


def can_download(phone: str) -> tuple[bool, str]:
    if plans.is_owner(phone) or plans.unlimited_for_all():
        return True, ""
    u = plans.refresh(phone)
    if u["plan"] != "FREE":
        return True, ""
    used = int(u["usage"].get("d", {}).get("lib", 0))
    if used >= FREE_DAILY:
        return False, f"📚 Free plan: {FREE_DAILY} library downloads a day. Upgrade (send *plans*) or invite friends for unlimited use tomorrow."
    return True, ""


def count_download(phone: str, mid: int) -> None:
    store.bump_download(mid)
    if plans.is_owner(phone):
        return
    u = plans.refresh(phone)
    if u["plan"] == "FREE":
        usage = u["usage"]
        usage.setdefault("d", {})["lib"] = int(usage["d"].get("lib", 0)) + 1
        store.update(phone, usage=usage)


def path_of(m: dict) -> Path:
    """Local file for a material; CDN-hosted ones (url only) are downloaded on first use and cached."""
    if m.get("file") and (DIR / m["file"]).is_file():
        return DIR / m["file"]
    if not m.get("url"):
        raise FileNotFoundError("material has no file")
    import requests
    DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(m["url"].split("?")[0]).suffix.lower()
    ext = ext if ext in (".pdf", ".docx", ".pptx", ".jpg", ".jpeg", ".png", ".epub", ".zip") else ".pdf"
    dest = DIR / f"cdn_{m['id']}{ext}"
    if dest.is_file() and dest.stat().st_size:
        return dest
    last = None
    urls = list(dict.fromkeys([store.fix_url(m["url"]), m["url"]]))          # corrected CDN link first, the stored one as a fallback
    for attempt in range(3):
        for url in urls:
            try:
                with requests.get(url, stream=True, timeout=(15, 90)) as r:
                    r.raise_for_status()
                    if "text/html" in r.headers.get("Content-Type", "").lower():      # a sleeping/booting HF Space answers with an HTML page
                        raise OSError("CDN is waking up")
                    tmp, size = dest.with_suffix(dest.suffix + ".part"), 0
                    with open(tmp, "wb") as f:
                        for chunk in r.iter_content(1 << 16):
                            size += len(chunk)
                            if size > MAX_BYTES * 2:
                                tmp.unlink(missing_ok=True)
                                raise ValueError("file too big")
                            f.write(chunk)
                tmp.replace(dest)
                return dest
            except (requests.RequestException, OSError) as e:
                last = e
        if attempt < 2:
            time.sleep(5 * (attempt + 1))                                         # give a cold-starting Space time to come up
    raise RuntimeError(f"CDN download failed: {last}")


CDN_URL = store.CDN_URL
CDN_API_KEY = os.getenv("CDN_API_KEY", "")            # the upload key; read-only access (downloads) needs none


def cdn_upload(path: Path, name: str, folder: str = "fundo/materials/") -> str | None:
    """Upload to the project CDN (same /upload API the old bot used). None when no CDN_API_KEY is set or the upload fails."""
    if not CDN_API_KEY:
        return None
    import requests
    safe = re.sub(r"[^A-Za-z0-9._-]", "", re.sub(r"\s+", "_", name)) or "file.pdf"
    try:
        with open(path, "rb") as fh:
            r = requests.post(f"{CDN_URL}/upload", headers={"X-API-Key": CDN_API_KEY}, files={"file": (safe, fh)}, data={"path": folder}, timeout=(15, 90))
        d = r.json()
        url = d.get("cdnUrl") or d.get("url") or d.get("fileUrl") if d.get("success") else None
        return url or None
    except Exception as e:  # noqa: BLE001
        print(f"[cdn] upload failed: {type(e).__name__}: {str(e)[:100]}")
        return None


def cdn_in_background(mid: int, path: Path, name: str) -> None:
    """Copy a new upload to the CDN so it survives a wiped disk (and lands in MongoDB with its url)."""
    if not CDN_API_KEY:
        return
    import threading
    threading.Thread(target=lambda: (lambda u: u and store.set_material_url(mid, u))(cdn_upload(path, name)), daemon=True, name=f"cdn-{mid}").start()


def add_url(meta: dict, url: str, status: str = "approved") -> int | None:
    """Register a CDN/Mongo-hosted file (no download until someone asks for it)."""
    return store.add_material(**meta, url=url, status=status, uploader=meta.get("uploader", "owner"))


def import_json(rows: list[dict]) -> int:
    """Bulk import: [{category, board, level, grade, subject, year, paper, title, url}] -> approved library entries."""
    n = 0
    for r in rows:
        if not r.get("url") or not r.get("title"):
            continue
        meta = {k: str(r.get(k, "")) for k in ("category", "board", "level", "grade", "subject", "year", "paper", "title")}
        meta["category"] = meta["category"] if meta["category"] in CATEGORIES else "notes"
        meta["board"] = meta["board"] or "ZIMSEC"
        if add_url(meta, r["url"]):
            n += 1
    return n


_STOP = {"the", "a", "an", "of", "for", "me", "i", "want", "need", "please", "send", "get", "give", "book", "textbook", "pdf", "paper", "past", "and", "on", "in", "to", "my"}


def smart_search(q: str, limit: int = 10) -> list[dict]:
    """Forgiving search: every meaningful word must hit title/subject/year/board/level, falling back to ANY word, best matches first."""
    words = [w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in _STOP and len(w) > 1]
    if not words:
        return store.materials("approved", limit=limit)
    rows = store.materials("approved", limit=500)
    scored = []
    for r in rows:
        hay = " ".join(str(r.get(k, "")) for k in ("title", "subject", "year", "board", "level", "grade", "paper", "category")).lower()
        hits = sum(w in hay for w in words)
        if hits:
            scored.append((hits, r["downloads"], r))
    scored.sort(key=lambda t: (-t[0], -t[1]))
    best = scored[0][0] if scored else 0
    return [r for h, _, r in scored if h >= max(1, best - (1 if best > 2 else 0))][:limit]


def guess_meta(filename: str, caption: str = "", ai: str = "") -> dict:
    """Best-effort metadata from the AI's JSON reply, the caption and the file name."""
    meta = {}
    try:
        t = ai[ai.find("{"):ai.rfind("}") + 1]
        meta = json.loads(t) if t else {}
    except ValueError:
        pass
    text = f"{filename} {caption}".lower()
    cat = str(meta.get("category", "")).lower()
    if cat not in CATEGORIES:
        cat = next((k for k, rx in (("marking", r"mark(ing)?[ _-]?scheme|\bms\b"), ("syllabus", r"syllabus"), ("textbook", r"textbook|book"), ("paper", r"paper|exam|p[1-6]\b|20\d\d")) if re.search(rx, text)), "notes")
    year = str(meta.get("year") or (re.search(r"(19|20)\d\d", text) or [""])[0] or "")
    board = str(meta.get("board") or ("Cambridge" if re.search(r"cambridge|igcse|caie", text) else "ZIMSEC"))
    sess = re.search(r"\b(june|jun|november|nov|march|mar|may|october|oct|february|feb|january|jan|mid[- ]?year|end[- ]?of[- ]?year)\b", text)
    pm = re.search(r"\b(?:p|paper)[ _-]?([1-6])\b", text)
    paper = str(meta.get("paper") or (f"P{pm.group(1)}" if pm else ""))
    auto_title = " ".join(x for x in ((sess.group(1).title() if sess else ""), year, paper) if x) if (sess and year) else ""
    meta["title"] = meta.get("title") or auto_title or Path(filename).stem
    return {"category": cat, "board": board, "level": store.norm_level(meta.get("level") or "") or store.norm_level(text), "subject": str(meta.get("subject") or "").strip()[:60],
            "year": year, "paper": paper[:30], "title": str(meta.get("title") or Path(filename).stem)[:90]}


def add_upload(phone: str, src: Path, filename: str, meta: dict, owner_upload: bool = False) -> tuple[int | None, str]:
    """-> (material id or None if duplicate/too big, message). Owner uploads are approved at once."""
    if src.stat().st_size > MAX_BYTES:
        return None, "That file is too big (25 MB max)."
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    DIR.mkdir(parents=True, exist_ok=True)
    name = f"{sha[:16]}{Path(filename).suffix.lower() or '.pdf'}"
    shutil.copyfile(src, DIR / name)
    mid = store.add_material(**meta, file=name, sha256=sha, uploader=phone, status="approved" if owner_upload else "pending")
    if mid is None:
        return None, "That file is already in the library. Thank you!"
    cdn_in_background(mid, DIR / name, Path(filename).name)
    return mid, "ok"


def approve(mid: int) -> dict | None:
    m = store.material(mid)
    if not m:
        return None
    store.set_material_status(mid, "approved")
    return m


def reject(mid: int) -> dict | None:
    m = store.material(mid)
    if m:
        store.set_material_status(mid, "rejected")
    return m


def label(m: dict) -> str:
    base = " · ".join(x for x in ((m["subject"] if m["category"] != "textbook" else ""), m["year"], m["paper"]) if x) or m["title"] or m["subject"]
    return base[:24]


# ---- notifications: "the resource you (or students like you) asked for is now in the library" -----------------------------
def notify(phone: str, text: str, link: str = "") -> None:
    key = f"notif:{phone}"
    items = (store.flag(key, []) or [])[-19:]
    items.append({"text": text[:240], "ts": int(time.time()), "link": link})
    store.set_flag(key, items)


def personal_notices(phone: str) -> list[dict]:
    return (store.flag(f"notif:{phone}", []) or [])[-8:]


def _words(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", str(t).lower()) if w not in _STOP and len(w) > 2}


def announce_new(mid: int) -> int:
    """A material was approved: tell every student with an open request that matches its subject/title (they, and the other students who
    asked for the same subject, are the ones likely to want it). Each request is closed once the student has been told."""
    m = store.material(mid)
    if not m or m.get("status") != "approved":
        return 0
    subj, lvl = str(m.get("subject", "")).lower().strip(), store.norm_level(m.get("level", ""))
    tw = _words(f"{m.get('title', '')} {m.get('subject', '')} {m.get('year', '')}")
    n = 0
    for r in store.requests("open", 400):
        txt = str(r["text"]).lower()
        rl = store.norm_level(txt) if re.search(r"level|form|grade|primary|igcse", txt) else ""
        if rl and lvl and rl != lvl:
            continue
        if (subj and subj in txt) or len(_words(txt) & tw) >= 2:
            notify(r["phone"], f"📚 Now in the library: {m.get('title') or m.get('subject')} ({m.get('subject', '')}). You asked for it!", "/app/library")
            store.close_request(r["id"])
            n += 1
            if n >= 150:
                break
    return n
