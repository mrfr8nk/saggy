"""Text generation helpers over the agent's key-pooled model call (no tools, no history).

Built to survive a rate-limited / overloaded provider: retries with backoff, falls back from the small model to the main one, and
returns an error that says WHY it failed. JSON answers are repaired (code fences, trailing commas, cut-off arrays are salvaged).
"""
import json
import re
import time

from settings import AGNES_FAST_MODEL

BACKOFF = (2.0, 5.0, 10.0)      # seconds between attempts (tests set this to zeros)


def _reason(e: Exception) -> str:
    return f"{type(e).__name__}: {str(e)[:140]}"


def complete(system: str, user: str, fast: bool = False, retries: int = 3) -> str:
    """One no-tools completion. fast=True tries the small model first and falls back to the main one."""
    from agent import core  # lazy: agent.tools imports fundo.tools
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last = None
    model = AGNES_FAST_MODEL if fast and AGNES_FAST_MODEL else None
    for attempt in range(retries + 1):
        try:
            msg = core._call_model(msgs, None, model=model)
            text = (getattr(msg, "content", None) or "").strip()
            if text:
                return text
            last = RuntimeError("the model returned an empty answer")
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"[llm] attempt {attempt + 1}/{retries + 1} failed ({'fast' if model else 'main'} model): {_reason(e)}")
        model = None                                   # after one failure use the main model
        if attempt < retries:
            time.sleep(BACKOFF[min(attempt, len(BACKOFF) - 1)])
    raise RuntimeError(f"The AI service is busy or rate limited right now ({_reason(last)}). Wait a minute and try again.")


def _objects(text: str) -> list:
    """Every complete top-level {...} object inside text (works on arrays that were cut off mid-way)."""
    out, depth, start, in_str, esc = [], 0, None, False, False
    for i, ch in enumerate(text):
        if in_str:
            esc = (not esc and ch == "\\")
            if ch == '"' and not esc:
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    out.append(json.loads(re.sub(r",\s*([}\]])", r"\1", text[start:i + 1])))
                except ValueError:
                    pass
                start = None
    return out


def extract_json(text: str):
    """Pull JSON out of a model reply. Raises ValueError when nothing usable is there."""
    t = re.sub(r"```(?:json)?", "", text).strip()
    t = re.sub(r",\s*([}\]])", r"\1", t)
    for opener, closer in (("[", "]"), ("{", "}")):
        i, j = t.find(opener), t.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                pass
        if opener == "[" and t.lstrip().startswith("["):        # an array that was cut off: keep its complete items
            objs = _objects(t)
            if objs:
                return objs
    objs = _objects(t)                                  # truncated array: keep the complete items
    if objs:
        if len(objs) == 1 and not t.lstrip().startswith("["):
            return objs[0]
        return objs
    pairs = re.findall(r'"(\d+)"\s*:\s*"((?:[^"\\]|\\.)*)"', t)   # {"1": "answer", ...} cut off
    if pairs:
        return {k: json.loads(f'"{v}"') if "\\" not in v else v for k, v in pairs}
    raise ValueError("no JSON found")


def complete_json(system: str, user: str, fast: bool = False):
    last = None
    for attempt in range(3):
        try:
            return extract_json(complete(system + "\nReply with ONLY valid JSON, no commentary, no code fences.", user, fast=fast and attempt == 0))
        except ValueError as e:
            last = e
            print(f"[llm] unreadable JSON (attempt {attempt + 1}/3)")
    raise RuntimeError("The AI answered in a format I couldn't read. Please try again.") from last
