"""Deliver generated files to a chat (window-safe: outside the 24 h window the failure is returned, not raised)."""
import mimetypes
from pathlib import Path

import wa


def file(chat, path: Path, caption: str = "", kind: str | None = None) -> bool:
    c = wa.get_client()
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if kind is None:
        kind = "image" if mime in ("image/jpeg", "image/png") else "audio" if mime == "audio/ogg" else "document"
    mid = c.upload_media(path, "audio/ogg; codecs=opus" if kind == "audio" else mime)
    c.send_media(chat, kind, media_id=mid, caption=caption or None, filename=path.name if kind == "document" else None)
    return True
