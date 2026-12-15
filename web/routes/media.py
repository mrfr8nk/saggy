"""Caimex-powered media tools: images (generate / edit / understand) and audio (speech, transcribe, music, dub, call analysis).

All provider calls are server-side. Quota: images -> the 'image' allowance, audio -> the 'voice' allowance (charged only on success).
"""
import base64
import json
import re
import shutil
import uuid
from pathlib import Path

from flask import Blueprint, g, jsonify, request

from fundo import caimex, media, plans
from settings import DATA_DIR
from .. import auth, jobs
from .study import OUT, guard

bp = Blueprint("ai_media", __name__, url_prefix="/api/ai")
MAX_BYTES = 25 * 1024 * 1024
IMG_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}


def _err(e: Exception):
    msg = str(e) if isinstance(e, (caimex.CaimexError, media.MediaError)) else "Something went wrong. Try again."
    return jsonify(error=msg), 503 if isinstance(e, caimex.CaimexError) else 502


def _upload(field: str, kinds: tuple[str, ...], required: bool = True):
    f = request.files.get(field)
    if not f or not f.filename:
        if required:
            raise caimex.CaimexError("Choose a file first.")
        return None
    data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise caimex.CaimexError("That file is too big (max 25 MB).")
    mime = (f.mimetype or "").lower()
    if not any(mime.startswith(k) or mime == k for k in kinds):
        raise caimex.CaimexError("That file type is not supported here.")
    if not data:
        raise caimex.CaimexError("That file is empty.")
    return (re.sub(r"[^\w.\- ]", "", f.filename)[:80] or "file", data, mime)


def _save(data: bytes, name: str) -> Path:
    p = OUT / f"{uuid.uuid4().hex[:8]}_{name}"
    p.write_bytes(data)
    return p


def _text(field: str, n: int, default: str = "") -> str:
    src = request.form if request.form else (request.get_json(silent=True) or {})
    return str(src.get(field, default) or "").strip()[:n]


@bp.get("/status")
@auth.student_required
def status():
    return jsonify(enabled=caimex.enabled())


@bp.get("/models")
@auth.student_required
def list_models():
    try:
        return jsonify(models=[{"id": m["id"], "name": m["name"]} for m in caimex.models(request.args.get("kind", ""))])
    except caimex.CaimexError as e:
        return jsonify(models=[], error=str(e), enabled=caimex.enabled())


@bp.get("/voices")
@auth.student_required
def list_voices():
    try:
        return jsonify(voices=caimex.voices(request.args.get("model", "")))
    except caimex.CaimexError as e:
        return jsonify(voices=[], error=str(e))


# ---------------------------------------------------------------- images
@bp.post("/images/generate")
@auth.student_required
def img_generate():
    bad = guard("image")
    if bad:
        return bad
    d = request.get_json(silent=True) or {}
    prompt = str(d.get("prompt", "")).strip()[:4000]
    if len(prompt) < 3:
        return jsonify(error="Describe the image you want."), 400
    try:
        model = caimex.model_id(d.get("model"))
    except caimex.CaimexError as e:
        return _err(e)
    size, quality, n = str(d.get("size", ""))[:12], str(d.get("quality", ""))[:12], int(d.get("n") or 1)
    if size and not re.match(r"^\d{3,4}x\d{3,4}$|^auto$", size):
        return jsonify(error="Invalid size."), 400

    def work(progress):
        progress("🎨 Creating your image…")
        imgs = None
        if caimex.enabled():                                    # a configured provider's errors are shown, never hidden behind the fallback
            m = model
            if not m:
                try:
                    ms = caimex.models("image")
                    m = ms[0]["id"] if ms else ""
                except caimex.CaimexError:
                    m = ""
            if not m:
                raise caimex.CaimexError("No image model is available. Pick one from the list.")
            imgs = caimex.image_generate(prompt, m, size, quality, n)
        if imgs is None:                                        # no key at all: use the built-in generator
            p = media.generate_image(prompt)
            return {"files": [{"path": _copy(p), "name": f"fundo-image{p.suffix}", "kind": "image"}]}
        return {"files": [{"path": _save(b, f"image-{i + 1}.{ext}"), "name": f"fundo-image-{i + 1}.{ext}", "kind": "image"} for i, (b, ext) in enumerate(imgs)]}
    return jsonify(job=jobs.start(g.phone, "image", work, lambda ph=g.phone: plans.consume(ph, "image")))


def _copy(p: Path) -> Path:
    dest = OUT / f"{uuid.uuid4().hex[:8]}_{p.name}"
    shutil.copyfile(p, dest)
    return dest


@bp.post("/images/edit")
@auth.student_required
def img_edit():
    bad = guard("image")
    if bad:
        return bad
    try:
        prompt = _text("prompt", 4000)
        if len(prompt) < 3:
            return jsonify(error="Describe the edit you want."), 400
        model = caimex.model_id(request.form.get("model"))
        if not model:
            return jsonify(error="Choose an image model."), 400
        main = _upload("image", tuple(IMG_TYPES))
        refs = [_upload(f"ref{i}", tuple(IMG_TYPES), False) for i in range(3)]
        mask = _upload("mask", ("image/png",), False)
    except caimex.CaimexError as e:
        return _err(e)
    ims = [main] + [r for r in refs if r]
    size, n = _text("size", 12), int(request.form.get("n") or 1)

    def work(progress):
        progress("🖌️ Editing your image…")
        imgs = caimex.image_edit(prompt, model, ims, mask, size, n)
        return {"files": [{"path": _save(b, f"edit-{i + 1}.{ext}"), "name": f"fundo-edit-{i + 1}.{ext}", "kind": "image"} for i, (b, ext) in enumerate(imgs)]}
    return jsonify(job=jobs.start(g.phone, "image", work, lambda ph=g.phone: plans.consume(ph, "image")))


@bp.post("/images/understand")
@auth.student_required
def img_understand():
    bad = guard("image")
    if bad:
        return bad
    try:
        name, data, mime = _upload("image", tuple(IMG_TYPES))
    except caimex.CaimexError as e:
        return _err(e)
    q = _text("question", 600) or "Explain this image. If it is a question or diagram from school work, solve or explain it step by step."
    from agent import vision
    p = _save(data, name)
    try:
        text = vision.analyze(p, q)
    except Exception as e:  # noqa: BLE001
        print(f"[vision] {type(e).__name__}: {str(e)[:120]}")
        return jsonify(error="Could not read that image right now. Try again in a minute."), 503
    finally:
        p.unlink(missing_ok=True)
    plans.consume(g.phone, "image")
    return jsonify(text=text)


# ---------------------------------------------------------------- audio
@bp.post("/audio/speech")
@auth.student_required
def tts():
    bad = guard("voice")
    if bad:
        return bad
    d = request.get_json(silent=True) or {}
    text = str(d.get("text") or d.get("input") or "").strip()[:4000]
    if len(text) < 2:
        return jsonify(error="Type some text to read out."), 400
    try:
        model = caimex.model_id(d.get("model"), "auto-tts")
        voice = caimex.model_id(d.get("voice")) if d.get("voice") else ""
    except caimex.CaimexError as e:
        return _err(e)
    ins, lang, fmt = str(d.get("instructions", ""))[:400], str(d.get("language", ""))[:40], str(d.get("format", "mp3"))

    def work(progress):
        progress("🎧 Recording the voice…")
        if caimex.enabled():
            b, ct = caimex.speech(text, model, voice, fmt, ins, lang)
            ext = {"audio/mpeg": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/ogg": "ogg", "audio/opus": "opus", "audio/aac": "aac", "audio/flac": "flac"}.get(ct, "mp3")
            return {"files": [{"path": _save(b, f"voice.{ext}"), "name": f"fundo-voice.{ext}", "kind": "audio"}]}
        import subprocess
        ogg = media.speak(text)
        out = OUT / f"{uuid.uuid4().hex[:8]}_voice.mp3"
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ogg), "-codec:a", "libmp3lame", "-q:a", "4", str(out)], check=True, timeout=90)
            return {"files": [{"path": out, "name": "fundo-voice.mp3", "kind": "audio"}]}
        except (OSError, subprocess.SubprocessError):
            out = _copy(ogg)
            return {"files": [{"path": out, "name": "fundo-voice.ogg", "kind": "audio"}]}
    return jsonify(job=jobs.start(g.phone, "voice", work, lambda ph=g.phone: plans.consume(ph, "voice")))


@bp.post("/audio/transcriptions")
@auth.student_required
def stt():
    bad = guard("voice")
    if bad:
        return bad
    try:
        f = _upload("file", ("audio/", "video/", "application/octet-stream"))
        r = caimex.transcribe(f, caimex.model_id(request.form.get("model"), "auto-stt"), _text("language", 20), _text("prompt", 300), _text("mode", 10))
    except (caimex.CaimexError, media.MediaError) as e:
        return _err(e)
    plans.consume(g.phone, "voice")
    return jsonify(text=r["text"], model=r["model"])


@bp.post("/audio/music")
@auth.student_required
def music():
    bad = guard("voice")
    if bad:
        return bad
    d = request.get_json(silent=True) or {}
    prompt = str(d.get("prompt", "")).strip()[:8000]
    if len(prompt) < 3:
        return jsonify(error="Describe the music you want."), 400
    imgs = [i for i in (d.get("images") or [])[:10] if isinstance(i, str) and i.startswith("data:image/") and len(i) < 4_000_000]
    try:
        model = caimex.model_id(d.get("model"), "lyria-3.5")
    except caimex.CaimexError as e:
        return _err(e)
    lyrics, inst, fmt = str(d.get("lyrics", ""))[:8000], bool(d.get("instrumental")), "wav" if d.get("format") == "wav" else "mp3"

    def work(progress):
        progress("🎵 Composing your track… this can take a minute")
        tracks = caimex.music(prompt, model, lyrics, inst, imgs, fmt)
        return {"files": [{"path": _save(t["bytes"], f"track-{i + 1}.{t['format']}"), "name": f"fundo-track-{i + 1}.{t['format']}", "kind": "audio"} for i, t in enumerate(tracks)],
                "text": "\n\n".join(t["lyrics"] for t in tracks if t.get("lyrics"))}
    return jsonify(job=jobs.start(g.phone, "voice", work, lambda ph=g.phone: plans.consume(ph, "voice")))


@bp.post("/audio/dub")
@auth.student_required
def dub():
    bad = guard("voice")
    if bad:
        return bad
    try:
        f = _upload("file", ("audio/", "video/", "application/octet-stream"))
        lang = _text("target_language", 40)
        if not lang:
            return jsonify(error="Choose a target language."), 400
        tm, sm, vm, voice = (_text(k, 80) for k in ("translate_model", "stt_model", "tts_model", "voice"))
    except caimex.CaimexError as e:
        return _err(e)

    def work(progress):
        progress("🌍 Transcribing, translating and re-voicing…")
        b, ct, translated = caimex.dub(f, lang, tm, sm, vm, voice)
        ext = "mp3" if "mpeg" in ct else "wav"
        return {"files": [{"path": _save(b, f"dub.{ext}"), "name": f"fundo-dub-{lang.lower()}.{ext}", "kind": "audio"}], "text": translated}
    return jsonify(job=jobs.start(g.phone, "voice", work, lambda ph=g.phone: plans.consume(ph, "voice")))


@bp.post("/audio/call-analysis")
@auth.student_required
def call_analysis():
    bad = guard("voice")
    if bad:
        return bad
    try:
        f = _upload("file", ("audio/", "video/", "application/octet-stream"))
        raw = request.form.get("criteria", "").strip()
        criteria = None
        if raw:
            try:
                criteria = json.loads(raw) if raw.startswith("[") else [c.strip() for c in raw.splitlines() if c.strip()]
            except ValueError:
                criteria = [c.strip() for c in raw.splitlines() if c.strip()]
        r = caimex.call_analysis(f, criteria, _text("analysis_model", 80), _text("stt_model", 80))
    except caimex.CaimexError as e:
        return _err(e)
    plans.consume(g.phone, "voice")
    return jsonify(result=r)
