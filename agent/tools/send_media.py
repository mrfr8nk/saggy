import mimetypes
from urllib.parse import urlparse

from agent.workspace import resolve
from context import current_chat_id

from .base import schema

# What WhatsApp accepts natively as each kind. Anything else (or too big) is sent as a document instead, so it still arrives.
LIMITS = {
    "image": (5 * 1024 * 1024, {"image/jpeg", "image/png"}),
    "video": (16 * 1024 * 1024, {"video/mp4", "video/3gpp"}),
    "audio": (16 * 1024 * 1024, {"audio/aac", "audio/mp4", "audio/mpeg", "audio/amr", "audio/ogg"}),
    "document": (100 * 1024 * 1024, None),
}

SCHEMA = schema(
    "send_media",
    "Send an image, video, audio file or document to the current WhatsApp chat. `data` is a workspace file path (e.g. a PDF you "
    "generated) or a public https URL. WhatsApp limits: images must be JPEG/PNG up to 5 MB, video MP4 up to 16 MB, audio up to 16 MB, "
    "documents up to 100 MB; a file that does not fit its type is sent as a document automatically. Audio cannot have a caption "
    "(it is sent as a separate text). WhatsApp only allows messages within 24 hours of the user's last message.",
    {
        "media_type": {"type": "string", "enum": ["image", "video", "audio", "document"]},
        "data": {"type": "string", "description": "Workspace file path or public https URL."},
        "caption": {"type": "string", "description": "Optional caption (max 1000 chars)."},
    },
    ["media_type", "data"],
)


def _kind_for(kind: str, mime: str, size: int) -> str:
    cap, ok = LIMITS[kind]
    if kind == "document":
        return kind
    return kind if size <= cap and (mime or "").split(";")[0] in ok else "document"


def run(args):
    chat_id = current_chat_id.get()
    if chat_id is None:
        return {"error": "No active chat"}
    from wa import WAError, get_client

    wa = get_client()
    kind, data = args["media_type"], args["data"]
    caption = (args.get("caption") or "")[:1000] or None
    if kind not in LIMITS:
        return {"error": f"Unsupported media_type: {kind}"}

    try:
        if urlparse(data).scheme in ("http", "https"):
            if urlparse(data).scheme != "https":
                return {"error": "WhatsApp only fetches https links; use an https URL or download it to the workspace first."}
            mime = mimetypes.guess_type(urlparse(data).path)[0] or ""
            sent_kind = kind if kind == "document" else (kind if mime.split(";")[0] in LIMITS[kind][1] else "document")
            name = urlparse(data).path.rsplit("/", 1)[-1] or "file"
            wa.send_media(chat_id, sent_kind, link=data, caption=caption, filename=name if sent_kind == "document" else None)
            if caption and sent_kind == "audio":
                wa.send_text(chat_id, caption)
            return {"ok": True, "sent": data, "as": sent_kind}

        path = resolve(data)  # workspace only: the agent cannot exfiltrate .env / databases
        if not path.is_file():
            return {"error": f"File not found: {data}"}
        size = path.stat().st_size
        if size > LIMITS["document"][0]:
            return {"error": f"File is {size // 1024 // 1024} MB; WhatsApp allows at most 100 MB. Split or compress it, or share a link (preview/export)."}
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        sent_kind = _kind_for(kind, mime, size)
        media_id = wa.upload_media(path, mime)
        wa.send_media(chat_id, sent_kind, media_id=media_id, caption=caption, filename=path.name if sent_kind == "document" else None)
        if caption and sent_kind == "audio":
            wa.send_text(chat_id, caption)
    except WAError as e:
        if e.window_closed:
            return {"error": "WhatsApp only allows free-form messages within 24 hours of the user's last message. "
                             "The user must write to me first; tell them in the reply instead."}
        return {"error": f"WhatsApp refused the file: {e}"}
    except Exception as e:
        return {"error": f"Could not send the file: {e}"}
    return {"ok": True, "sent": path.name, "as": sent_kind}


TOOLS = {"send_media": (SCHEMA, run)}
