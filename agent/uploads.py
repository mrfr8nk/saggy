"""Turn WhatsApp uploads into text the agent can work with (saves the file, runs Gemini where useful)."""
import mimetypes
import re
import time
import uuid
from pathlib import Path

from agent import vision
from agent.workspace import chat_dir, rel, share
from settings import MAX_UPLOAD_BYTES

MEDIA_TYPES = ["image", "document", "audio", "video", "sticker"]   # WhatsApp message types that carry a file

_DEFAULT_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "audio/ogg": ".ogg", "audio/mpeg": ".mp3",
                "audio/mp4": ".m4a", "audio/aac": ".aac", "audio/amr": ".amr", "video/mp4": ".mp4", "video/3gpp": ".3gp",
                "application/pdf": ".pdf"}


def _safe_name(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).name).strip("._") or "file"
    return name[:80]


def _describe(media: dict):
    """-> (kind, media_id, filename, mime). `media` is the dict the webhook parser builds: {kind, id, mime, filename, caption}."""
    kind, mime = media.get("kind") or "document", (media.get("mime") or "").strip()
    name = media.get("filename")
    if not name:
        ext = _DEFAULT_EXT.get(mime) or (mimetypes.guess_extension(mime) if mime else None) or ""
        base = {"image": "photo", "voice": "voice", "audio": "audio", "video": "video", "sticker": "sticker"}.get(kind, "file")
        name = f"{base}_{int(time.time())}_{uuid.uuid4().hex[:4]}{ext}"
    return kind, media.get("id"), name, mime or None


def ingest(media: dict | None) -> str | None:
    """Download the media described by `media` and return a text block describing it (None if there is none)."""
    if not media or not media.get("id"):
        return None
    from wa import WAError, get_client

    kind, media_id, name, mime = _describe(media)
    try:
        data, got_mime = get_client().download_media(media_id, MAX_UPLOAD_BYTES)
    except WAError as e:
        if e.code == -1:
            return (f"[User sent a {kind} that is over the {MAX_UPLOAD_BYTES // 1024 // 1024} MB limit, so it could not be read. "
                    f"Tell the user to send a smaller file.]")
        return f"[User sent a {kind} but downloading it failed: {e}]"
    except Exception as e:
        return f"[User sent a {kind} but downloading it failed: {e}]"
    mime = mime or got_mime or None

    dest = chat_dir() / "uploads" / f"{int(time.time())}_{_safe_name(name)}"
    dest.write_bytes(data)
    share(dest)
    mime = mime or vision.guess_mime(dest)
    info = f"[User uploaded {kind}: {rel(dest)} ({mime}, {len(data) // 1024} KB)]"
    caption = (media.get("caption") or "").strip()

    if mime.startswith("image/"):
        try:
            analysis = vision.analyze(dest, caption or None)
        except Exception as e:
            analysis = f"(automatic Gemini analysis failed: {e}; try analyze_file later)"
        info += f"\n[Gemini image analysis{' for the caption question' if caption else ''}]\n{analysis}"
    elif kind in ("voice", "audio") or mime.startswith("audio/"):
        try:
            transcript = vision.analyze(dest)
            info += f"\n[Transcript]\n{transcript}"
        except Exception as e:
            info += f"\n(automatic transcription failed: {e})"
    elif mime == "application/pdf":
        info += "\n(PDF: load the 'pdf' skill; use read_file for text or analyze_file for scanned/visual PDFs.)"
    elif kind == "video":
        info += "\n(Video saved. Use shell with ffmpeg to extract frames/audio, then analyze_file on those.)"
    else:
        info += "\n(Use read_file / shell to inspect it.)"

    if caption and not mime.startswith("image/"):
        info += f"\nCaption: {caption}"
    return info
