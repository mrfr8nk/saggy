"""Caimex media client (images + audio). Server-side only: the key never reaches the browser.

Endpoints used (from the Caimex guides): GET /v1/models?kind=, GET /v1/audio/voices, POST /v1/images/generations, POST /v1/images/edits,
POST /v1/audio/speech, /transcriptions, /music, /dub, /call-analysis. Nothing undocumented is called.
"""
import base64
import json
import os
import re
import time

import requests

TIMEOUT = (10, 180)
_cache: dict[str, tuple[float, object]] = {}
ID_RE = re.compile(r"^[\w.\-:/ ]{1,80}$")


class CaimexError(RuntimeError):
    """Message is safe to show to students (no keys, no provider internals)."""


def base() -> str:
    """Host only. Accepts https://api.caimex.ai or the OpenAI-style https://api.caimex.ai/v1 (paths below already start with /v1)."""
    b = (os.environ.get("CAIMEX_BASE_URL") or "https://api.caimex.ai").strip().rstrip("/")
    return b[:-3] if b.endswith("/v1") else b


def enabled() -> bool:
    return bool(os.environ.get("CAIMEX_API_KEY", "").strip())


def _default(kind: str, fallback: str) -> str:
    """First live model of a kind, else a known-good fallback."""
    try:
        ms = models(kind)
        if ms:
            return ms[0]["id"]
    except CaimexError:
        pass
    return fallback


def _default_tts() -> str:
    return _default("tts", "gpt-4o-mini-tts")


def _default_stt() -> str:
    return _default("stt", "gpt-4o-mini-transcribe")


def _h() -> dict:
    return {"Authorization": f"Bearer {os.environ.get('CAIMEX_API_KEY', '').strip()}"}


def model_id(x, default: str = "") -> str:
    x = str(x or default).strip()
    if x and not ID_RE.match(x):
        raise CaimexError("That model name is not valid.")
    return x


def _fail(r) -> CaimexError:
    code = r.status_code
    print(f"[caimex] {r.request.method} {r.request.path_url.split('?')[0]} -> HTTP {code}: {r.text[:300]!r}")      # key is never logged
    if code in (401, 403):
        try:
            detail = r.json().get("detail") or r.json().get("message")
        except Exception:  # noqa: BLE001
            detail = None
        if detail:
            return CaimexError(f"The media service said: {str(detail)[:240]}")
        return CaimexError(f"The media service rejected the API key (HTTP {code}). Check CAIMEX_API_KEY (it starts with sk-or-) on the server.")
    if code == 429:
        return CaimexError("The media service is busy. Try again in a minute.")
    if code in (400, 404, 422):
        try:
            m = r.json().get("error")
            m = m.get("message") if isinstance(m, dict) else m
        except Exception:  # noqa: BLE001
            m = None
        return CaimexError(f"The media service said (HTTP {code}): {str(m)[:200]}" if m else f"That model or option is not supported (HTTP {code}). Pick another one.")
    return CaimexError(f"The media service had a problem (HTTP {code}). Try again shortly.")


def _call(method: str, path: str, **kw):
    if not enabled():
        raise CaimexError("Media tools are not switched on yet (CAIMEX_API_KEY is not set).")
    try:
        r = requests.request(method, base() + path, headers=_h(), timeout=kw.pop("timeout", TIMEOUT), **kw)
    except requests.Timeout:
        raise CaimexError("The media service took too long. Try again.") from None
    except requests.RequestException:
        raise CaimexError("Could not reach the media service. Try again shortly.") from None
    if r.status_code >= 400:
        raise _fail(r)
    return r


def models(kind: str) -> list[dict]:
    """Live model list (cached 10 min). Returns [{id, name, raw}]."""
    if kind not in ("image", "tts", "stt", "music"):
        raise CaimexError("Unknown model type.")
    hit = _cache.get(f"m:{kind}")
    if hit and time.time() - hit[0] < 600:
        return hit[1]  # type: ignore[return-value]
    d = _call("GET", "/v1/models", params={"kind": kind}).json()
    rows = d.get("data") if isinstance(d, dict) else d
    out = []
    for m in rows or []:
        mid = m.get("id") if isinstance(m, dict) else str(m)
        if mid:
            out.append({"id": mid, "name": (m.get("name") or m.get("display_name") or mid) if isinstance(m, dict) else mid, "raw": m if isinstance(m, dict) else {}})
    _cache[f"m:{kind}"] = (time.time(), out)
    return out


def voices(model: str) -> list[dict]:
    model = model_id(model)
    hit = _cache.get(f"v:{model}")
    if hit and time.time() - hit[0] < 600:
        return hit[1]  # type: ignore[return-value]
    d = _call("GET", "/v1/audio/voices", params={"model": model}).json()
    rows = d.get("voices") if isinstance(d, dict) and "voices" in d else (d.get("data") if isinstance(d, dict) else d)
    out = []
    for v in rows or []:
        vid = v.get("id") or v.get("voice_id") or v.get("name") if isinstance(v, dict) else str(v)
        if vid:
            out.append({"id": vid, "name": (v.get("name") or vid) if isinstance(v, dict) else vid, "language": (v.get("language") or v.get("locale") or "") if isinstance(v, dict) else ""})
    _cache[f"v:{model}"] = (time.time(), out)
    return out


def _img_items(d: dict) -> list[tuple[bytes, str]]:
    """data[] may hold b64_json or url; images[] holds data URLs/links. Handle all."""
    out: list[tuple[bytes, str]] = []

    def take(item: str):
        if item.startswith("data:"):
            head, _, b = item.partition(",")
            ext = "jpg" if "jpeg" in head else (re.search(r"image/(\w+)", head) or [0, "png"])[1]
            out.append((base64.b64decode(b), ext))
        elif item.startswith("http"):
            try:
                r = requests.get(item, timeout=(10, 60))
                r.raise_for_status()
                ct = r.headers.get("content-type", "image/png")
                out.append((r.content, "jpg" if "jpeg" in ct else ct.split("/")[-1].split(";")[0] or "png"))
            except requests.RequestException:
                pass
    for it in d.get("data") or []:
        if it.get("b64_json"):
            out.append((base64.b64decode(it["b64_json"]), "png"))
        elif it.get("url"):
            take(it["url"])
    if not out:
        for s in d.get("images") or []:
            take(str(s))
    if not out:
        raise CaimexError("The model returned no image. Try a different prompt or model.")
    return out


def image_generate(prompt: str, model: str, size: str = "", quality: str = "", n: int = 1) -> list[tuple[bytes, str]]:
    body = {"model": model_id(model), "prompt": prompt, "n": max(1, min(4, int(n or 1)))}
    if size:
        body["size"] = size
    if quality:
        body["quality"] = quality
    return _img_items(_call("POST", "/v1/images/generations", json=body, timeout=(10, 240)).json())


def image_edit(prompt: str, model: str, images: list[tuple[str, bytes, str]], mask: tuple[str, bytes, str] | None = None, size: str = "", n: int = 1) -> list[tuple[bytes, str]]:
    data = {"model": model_id(model), "prompt": prompt, "n": str(max(1, min(4, int(n or 1))))}
    if size:
        data["size"] = size
    files = [("image", images[0])] if len(images) == 1 else [("images", im) for im in images]
    if mask:
        files.append(("mask", mask))
    return _img_items(_call("POST", "/v1/images/edits", data=data, files=files, timeout=(10, 240)).json())


def speech(text: str, model: str = "", voice: str = "", fmt: str = "mp3", instructions: str = "", language: str = "") -> tuple[bytes, str]:
    m = model_id(model) or _default_tts()
    body = {"model": m, "input": text, "response_format": fmt if fmt in ("mp3", "wav", "opus", "aac", "flac") else "mp3", "stream": False}
    if voice:
        body["voice"] = model_id(voice)
    if instructions:
        body["instructions"] = instructions[:400]
    if language:
        body["language"] = language[:40]
    r = _call("POST", "/v1/audio/speech", json=body)
    return r.content, r.headers.get("content-type", "audio/mpeg").split(";")[0]


def transcribe(file: tuple[str, bytes, str], model: str = "", language: str = "", prompt: str = "", mode: str = "") -> dict:
    m = model_id(model) or _default_stt()
    data = {"model": m}
    for k, v in (("language", language), ("prompt", prompt), ("mode", mode if mode in ("verbatim", "smart") else "")):
        if v:
            data[k] = v[:400]
    d = _call("POST", "/v1/audio/transcriptions", data=data, files={"file": file}).json()
    return {"text": d.get("text", ""), "model": d.get("model", model)}


def music(prompt: str, model: str = "lyria-3.5", lyrics: str = "", instrumental: bool = False, images: list[str] | None = None, fmt: str = "mp3") -> list[dict]:
    body = {"model": model_id(model, "lyria-3.5"), "prompt": prompt[:8000], "instrumental": bool(instrumental), "response_format": "wav" if fmt == "wav" else "mp3"}
    if lyrics:
        body["lyrics"] = lyrics[:8000]
    if images:
        body["images"] = images[:10]
    d = _call("POST", "/v1/audio/music", json=body, timeout=(10, 300)).json()
    out = []
    for it in d.get("data") or []:
        if it.get("b64_json"):
            out.append({"bytes": base64.b64decode(it["b64_json"]), "format": it.get("format") or body["response_format"], "content_type": it.get("content_type") or "audio/mpeg", "lyrics": it.get("lyrics", "")})
    if not out:
        raise CaimexError("No track came back. Try a different prompt.")
    return out


def dub(file: tuple[str, bytes, str], target_language: str, translate_model: str = "", stt_model: str = "", tts_model: str = "", voice: str = "") -> tuple[bytes, str, str]:
    data = {"target_language": target_language[:40]}
    for k, v in (("translate_model", translate_model), ("stt_model", stt_model), ("tts_model", tts_model), ("voice", voice)):
        if v:
            data[k] = model_id(v)
    r = _call("POST", "/v1/audio/dub", data=data, files={"file": file}, timeout=(10, 300))
    from urllib.parse import unquote
    return r.content, r.headers.get("content-type", "audio/wav").split(";")[0], unquote(r.headers.get("X-Dub-Translated-Text", ""))


def call_analysis(file: tuple[str, bytes, str], criteria: list[str] | None = None, analysis_model: str = "", stt_model: str = "") -> dict:
    data = {}
    if criteria:
        data["criteria"] = json.dumps([str(c)[:200] for c in criteria[:20]])
    for k, v in (("analysis_model", analysis_model), ("stt_model", stt_model)):
        if v:
            data[k] = model_id(v)
    return _call("POST", "/v1/audio/call-analysis", data=data, files={"file": file}, timeout=(10, 300)).json()
