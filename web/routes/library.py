"""Library browser (category > level > grade > subject > numbered list), downloads, uploads, requests."""
import re
import tempfile
from pathlib import Path

from flask import Blueprint, g, jsonify, request, send_file

from fundo import bank, library, plans, store, study
from fundo.flows import MAT_SUBJECTS
from .. import auth

bp = Blueprint("library", __name__, url_prefix="/api/library")


def _item(m: dict) -> dict:
    return {"id": m["id"], "title": m["title"] or library.label(m), "category": m["category"], "level": m["level"], "grade": m["grade"], "subject": m["subject"],
            "year": m["year"], "paper": m["paper"], "board": m["board"], "downloads": m["downloads"]}


def _sort(r):
    return (-int(re.sub(r"\D", "", str(r.get("year") or "0")) or 0), r.get("paper") or "", r.get("title") or "")


@bp.get("/meta")
def meta():
    return jsonify(categories=library.CATEGORIES, levels=[{"key": k, "label": lab, "grades": g_} for k, lab, g_ in study.LEVELS], counts=store.count_materials())


@bp.get("/subjects")
def subjects():
    a = request.args
    lvl = store.norm_level(a.get("level", ""))
    have = store.material_subjects(a.get("category") or None, lvl or None, a.get("grade") or None)
    low = {x.lower() for x in have}
    full = MAT_SUBJECTS.get(lvl, [])
    return jsonify(subjects=[{"name": s, "has": True} for s in have] + [{"name": s, "has": False} for s in full if s.lower() not in low])


@bp.get("/list")
def listing():
    a = request.args
    lvl = store.norm_level(a.get("level", "")) or None
    rows = store.materials("approved", category=a.get("category") or None, level=lvl, grade=a.get("grade") or None, subject=a.get("subject") or None,
                           q=a.get("q") or None, limit=200)
    return jsonify(items=[_item(m) for m in sorted(rows, key=_sort)])


@bp.get("/search")
def search():
    q = (request.args.get("q") or "").strip()
    return jsonify(items=[_item(m) for m in library.smart_search(q, 30)] if len(q) > 1 else [])


@bp.get("/download/<int:mid>")
@auth.student_required
def download(mid):
    m = store.material(mid)
    if not m or m["status"] != "approved":
        return jsonify(error="That file isn't available any more."), 404
    ok, msg = library.can_download(g.phone)
    if not ok:
        return jsonify(error=re.sub(r"[*_]", "", msg), limit=True), 429
    try:
        p = library.path_of(m)
    except Exception as e:  # noqa: BLE001
        print(f"[web-library] {e!r}")
        return jsonify(error="The file server didn't respond. Please try again in a minute."), 502
    library.count_download(g.phone, mid)
    return send_file(p, as_attachment=request.args.get("view") != "1", download_name=re.sub(r"[^\w.\- ]", "", (m["title"] or "file"))[:80] + (p.suffix or ".pdf"))


@bp.post("/upload")
@auth.student_required
def upload():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="Choose a file to upload."), 400
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / re.sub(r"[^\w.\- ]", "_", f.filename)
        f.save(src)
        guess = library.guess_meta(f.filename, request.form.get("title", ""), "")
        for k in ("category", "subject", "year", "level", "title", "board"):
            if request.form.get(k):
                guess[k] = request.form[k].strip()[:90]
        guess["level"] = store.norm_level(guess.get("level", "")) or guess.get("level", "")
        owner = plans.is_owner(g.phone)
        mid, msg = library.add_upload(g.phone, src, f.filename, guess, owner_upload=owner)
    if mid is None:
        return jsonify(error=msg), 400
    if owner and guess["category"] == "paper":
        bank.index_in_background(mid)
    return jsonify(id=mid, approved=owner, message="Added to the library." if owner else "Thank you! An admin will review it. Every 3 approved uploads earns you bonus credits.")


@bp.post("/request")
@auth.student_required
def request_material():
    t = str((request.get_json(silent=True) or {}).get("text", "")).strip()[:300]
    if len(t) < 3:
        return jsonify(error="Tell us what you need."), 400
    return jsonify(ref=store.add_request(g.phone, t), message="Request sent. It will appear in the library when an admin adds it.")
