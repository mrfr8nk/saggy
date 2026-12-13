"""Markdown -> WhatsApp text, and splitting long answers into messages WhatsApp accepts (4096 chars max).

WhatsApp understands: *bold*  _italic_  ~strike~  `inline code`  ```code block```  "- " / "1. " lists  "> quote".
It does NOT render headings, tables or [text](url) links, so those are rewritten.
"""
import re

CHUNK = 3500          # raw characters per message (hard limit is 4096)

_FENCE = re.compile(r"```[^\n]*\n?(.*?)```", re.S)
_INLINE = re.compile(r"`[^`\n]+`")


def to_whatsapp(text: str) -> str:
    if not text:
        return ""
    stash: list[str] = []

    def keep(s: str) -> str:
        stash.append(s)
        return f"\x00{len(stash) - 1}\x00"

    # 1. code is left alone (a language tag after the opening fence is dropped: WhatsApp would print it)
    text = _FENCE.sub(lambda m: keep("```\n" + m.group(1).strip("\n") + "\n```"), text)
    text = _INLINE.sub(lambda m: keep(m.group(0)), text)

    # 2. tables -> a code block, so the columns stay aligned in WhatsApp's monospace font
    lines, out, table = text.split("\n"), [], []

    def flush():
        if table:
            rows = [r for r in table if not re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", r)]
            out.append(keep("```\n" + "\n".join(r.strip() for r in rows) + "\n```"))
            table.clear()

    for ln in lines:
        if ln.lstrip().startswith("|") and ln.count("|") >= 2:
            table.append(ln)
        else:
            flush()
            out.append(ln)
    flush()
    text = "\n".join(out)

    # 3. inline styles
    text = re.sub(r"!\[([^\]]*)\]\((\S+?)\)", lambda m: m.group(2), text)                       # images -> url
    text = re.sub(r"\[([^\]]+)\]\((\S+?)\)",
                  lambda m: m.group(2) if m.group(1).strip() in (m.group(2), m.group(2).rstrip("/")) else f"{m.group(1)} ({m.group(2)})", text)
    text = re.sub(r"^[ \t]{0,3}#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", lambda m: "*" + m.group(1).replace("*", "") + "*", text, flags=re.M)   # headings
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text, flags=re.S)                                   # **bold** -> *bold*
    text = re.sub(r"(?<![\w_])__(.+?)__(?![\w_])", r"*\1*", text)                                # __bold__ -> *bold*
    text = re.sub(r"~~(.+?)~~", r"~\1~", text)                                                   # ~~strike~~ -> ~strike~
    text = re.sub(r"^([ \t]*)[*+][ \t]+", r"\1- ", text, flags=re.M)                                   # "* item" would read as bold
    text = re.sub(r"^[ \t]*([-*_])\1{2,}[ \t]*$", "", text, flags=re.M)                                # --- rules
    text = re.sub(r"\n{3,}", "\n\n", text)

    return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], text).strip()


def split_text(text: str, size: int = CHUNK) -> list[str]:
    """Cut at paragraph / line / word boundaries. A code block cut in two is closed and re-opened so each message renders."""
    chunks: list[str] = []
    while len(text) > size:
        cut = max(text.rfind("\n\n", 0, size), text.rfind("\n", 0, size), text.rfind(" ", 0, size))
        cut = cut if cut > size // 2 else size
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text.strip():
        chunks.append(text)
    fixed, reopen = [], False
    for c in chunks:
        if reopen:
            c = "```\n" + c
        reopen = c.count("```") % 2 == 1
        fixed.append(c + "\n```" if reopen else c)
    return fixed
