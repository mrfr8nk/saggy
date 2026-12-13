"""Image generation and text-to-speech through Gemini (replaces the original bot's dead third-party image/voice APIs).

Both use the same key pool / cooldown logic as agent.vision. Models are configurable:
  GEMINI_IMAGE_MODEL (default gemini-2.5-flash-image)   GEMINI_TTS_MODEL (default gemini-2.5-flash-preview-tts)   GEMINI_TTS_VOICE (default Kore)
"""
import os
import re
import subprocess
import time
import uuid
from pathlib import Path

from agent import vision
from settings import DATA_DIR

IMAGE_MODELS = [m.strip() for m in os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image").split(",") if m.strip()]
TTS_MODELS = [m.strip() for m in os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts").split(",") if m.strip()]
TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore")
OUT = DATA_DIR / "generated"
MAX_TTS_CHARS = 1500


class MediaError(RuntimeError):
    pass


def _rotate(models: list[str], call):
    """Run call(key, model) over models x keys with the shared cooldown bookkeeping. Returns the first success."""
    try:
        pool = vision._get_pool()
    except RuntimeError as e:
        raise MediaError("Image and voice need GEMINI_API_KEYS to be configured.") from e
    last, waited = None, False
    while True:
        soonest = None
        for model in models:
            for _ in range(max(1, len(pool.keys))):
                try:
                    index, key = pool.acquire()
                except RuntimeError:
                    break
                ready = vision._model_cool.get((index, model), 0) - time.monotonic()
                if ready > 0:
                    soonest = ready if soonest is None else min(soonest, ready)
                    continue
                try:
                    return call(key, model)
                except Exception as e:  # noqa: BLE001
                    action, cool = vision._classify(e)
                    last = e
                    print(f"[media] {model} key #{index + 1}: {type(e).__name__}: {str(e)[:120]} -> {action}")
                    if action == "raise":
                        raise
                    if action == "disable_key":
                        pool.disable(index)
                    else:
                        vision._model_cool[(index, model)] = time.monotonic() + cool
                        soonest = cool if soonest is None else min(soonest, cool)
        if soonest is not None and soonest <= vision.MAX_WAIT and not waited:
            waited = True
            time.sleep(soonest + 0.5)
            continue
        raise MediaError("The AI service is busy or out of quota right now. Please try again in a minute."
                         + (f" ({type(last).__name__})" if last else ""))


def _client(key):
    from google import genai
    with vision._lock:
        return vision._clients.get(key) or vision._clients.setdefault(key, genai.Client(api_key=key))


def _gen_image(key: str, model: str, prompt: str, ref: tuple[bytes, str] | None) -> tuple[bytes, str]:
    """One Gemini image call (own function so tests can replace it). -> (bytes, mime)"""
    from google.genai import types
    contents = [types.Part.from_bytes(data=ref[0], mime_type=ref[1]), prompt] if ref else prompt
    resp = _client(key).models.generate_content(model=model, contents=contents,
                                                config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"]))
    for cand in getattr(resp, "candidates", None) or []:
        for part in getattr(cand.content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            if inline and inline.data:
                return inline.data, inline.mime_type or "image/png"
    raise MediaError("The AI did not return a picture (the prompt may have been blocked). Try describing it differently.")


def generate_image(prompt: str, reference: tuple[bytes, str] | None = None) -> Path:
    prompt = re.sub(r"\s+", " ", prompt).strip()[:1500]
    if not prompt:
        raise MediaError("Describe the image you want.")
    data, mime = _rotate(IMAGE_MODELS, lambda k, m: _gen_image(k, m, prompt, reference))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"img_{uuid.uuid4().hex[:10]}.{'jpg' if 'jpeg' in mime else 'png'}"
    path.write_bytes(data)
    return _fit_whatsapp(path)


def _fit_whatsapp(path: Path) -> Path:
    """WhatsApp images: JPEG/PNG up to 5 MB. Shrink if needed."""
    if path.stat().st_size <= 4_800_000:
        return path
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((1600, 1600))
    out = path.with_suffix(".jpg")
    im.save(out, quality=85)
    return out


def _gen_pcm(key: str, model: str, text: str, voice: str) -> bytes:
    from google.genai import types
    cfg = types.GenerateContentConfig(response_modalities=["AUDIO"], speech_config=types.SpeechConfig(
        voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))))
    resp = _client(key).models.generate_content(model=model, contents=text, config=cfg)
    for cand in getattr(resp, "candidates", None) or []:
        for part in getattr(cand.content, "parts", None) or []:
            inline = getattr(part, "inline_data", None)
            if inline and inline.data:
                return inline.data
    raise MediaError("The AI did not return audio.")


def pcm_to_ogg(pcm: bytes, out: Path) -> Path:
    """Gemini returns raw 24 kHz mono 16-bit PCM; WhatsApp voice notes want ogg/opus."""
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "pipe:0",
                        "-c:a", "libopus", "-b:a", "32k", str(out)], input=pcm, capture_output=True, timeout=60)
    if r.returncode != 0 or not out.is_file():
        raise MediaError("Could not encode the audio (ffmpeg missing?).")
    return out


def speak(text: str, voice: str | None = None) -> Path:
    from .textclean import plain
    text = plain(text)[:MAX_TTS_CHARS].strip()
    if not text:
        raise MediaError("Nothing to read out.")
    pcm = _rotate(TTS_MODELS, lambda k, m: _gen_pcm(k, m, text, voice or TTS_VOICE))
    OUT.mkdir(parents=True, exist_ok=True)
    return pcm_to_ogg(pcm, OUT / f"voice_{uuid.uuid4().hex[:10]}.ogg")
