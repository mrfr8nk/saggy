import contextvars
import json
import os
from types import SimpleNamespace
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import openai
from openai import OpenAI

from agent import cancel, memory, router, state
from agent.keypool import AllKeysUnavailable, KeyPool
from agent.prompt import build_system_prompt, now_str
from agent.tools import PARALLEL_SAFE, execute, schemas, schemas_for
from context import current_chat_id, current_group, current_thread_id, current_user_id
from settings import (AGNES_API_KEYS, AGNES_BASE_URL, AGNES_FAST_MODEL, AGNES_MODEL, AGNES_ROUTER, MAX_PARALLEL_TOOLS,
                      MAX_STEPS, MAX_TOOL_CHARS, MAX_TURN_SECONDS, AGENT_STREAM, MODEL_IDLE_TIMEOUT, MODEL_STEP_BUDGET,
                      AGENT_MAX_CONTINUES, AGENT_MAX_NUDGES)

CTX_TAIL = os.getenv("AGENT_CTX_TAIL", "1") == "1"
_pool: KeyPool | None = None
_clients: dict[str, OpenAI] = {}
_pool_lock = threading.Lock()
_chat_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_locks_guard = threading.Lock()
DEFAULT_429_COOLDOWN = 30     # seconds, when the API gives no Retry-After
MAX_WAIT_FOR_KEY = 240        # if every key is cooling for less than this, wait instead of failing (rotate + retry)
ROUTER_ENABLED = AGNES_ROUTER and bool(AGNES_FAST_MODEL)
ROUTER_RETRY_AFTER = 600      # if the fast model errors, stop probing it for this many seconds
STATS = {"fast": 0, "escalated": 0, "full": 0, "tool_calls": 0, "parallel_batches": 0}
_pool_exec = ThreadPoolExecutor(max_workers=MAX_PARALLEL_TOOLS, thread_name_prefix="tool")
_fast_off_until = 0.0
_STREAM = {"ok": AGENT_STREAM}   # flips to False if the provider rejects stream=True


def _get_pool() -> KeyPool:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = KeyPool(AGNES_API_KEYS, "agnes")
        return _pool


def _client_for(key: str) -> OpenAI:
    with _pool_lock:
        if key not in _clients:
            # max_retries=0: retries/rotation are handled here, across keys
            _clients[key] = OpenAI(api_key=key, base_url=AGNES_BASE_URL, max_retries=0, timeout=90)
        return _clients[key]


def _chat_lock(chat_id) -> threading.Lock:
    with _locks_guard:
        return _chat_locks[str(chat_id)]


def _retry_after(e) -> float:
    try:
        return max(1.0, min(float(e.response.headers.get("retry-after")), 600.0))
    except (AttributeError, TypeError, ValueError):
        return DEFAULT_429_COOLDOWN


def _assemble(stream) -> SimpleNamespace:
    """Collect a streamed chat completion into one message (content + tool_calls)."""
    content, calls = [], {}
    for chunk in stream:
        if not getattr(chunk, "choices", None):
            continue
        d = chunk.choices[0].delta
        if getattr(d, "content", None):
            content.append(d.content)
        for tc in (getattr(d, "tool_calls", None) or []):
            c = calls.setdefault(tc.index if tc.index is not None else 0, {"id": "", "name": "", "args": []})
            if tc.id:
                c["id"] = tc.id
            f = getattr(tc, "function", None)
            if f is not None:
                if f.name and not c["name"]:
                    c["name"] = f.name
                if f.arguments:
                    c["args"].append(f.arguments)
    tool_calls = [SimpleNamespace(id=c["id"] or f"call_{i}", type="function",
                                  function=SimpleNamespace(name=c["name"], arguments="".join(c["args"]) or "{}"))
                  for i, c in sorted(calls.items())]
    return SimpleNamespace(content="".join(content) or None, tool_calls=tool_calls or None)


def _call_model(messages: list[dict], tools: list[dict] | None, model: str | None = None, patient: bool = True, on_event=None):
    """One chat completion with key rotation: 429 -> cool that key down and use the next one,
    401/403 -> disable that key, 5xx/network -> short pause and retry (next key).
    patient=False (cheap probes): never sleep or retry on errors, just rotate on 429/401 and raise otherwise.

    Latency guards: responses are streamed, so a stalled generation is noticed after MODEL_IDLE_TIMEOUT seconds of silence
    instead of waiting out a 90 s request timeout several times; a whole step never exceeds MODEL_STEP_BUDGET seconds."""
    pool, last, transient = _get_pool(), None, 0
    t0 = time.monotonic()
    kwargs = {"model": model or AGNES_MODEL, "messages": memory.repair(messages)}
    if tools:  # never send an empty tools list / tool_choice to a model that has no tools
        kwargs.update(tools=tools, tool_choice="auto")
    for _ in range(len(pool.keys) * 3 + 3 if patient else len(pool.keys)):
        if patient and time.monotonic() - t0 > MODEL_STEP_BUDGET:
            raise RuntimeError(f"The model was too slow to answer (>{MODEL_STEP_BUDGET}s). Please try again.")
        try:
            index, key = pool.acquire()
        except AllKeysUnavailable as e:
            if e.wait is None:
                raise RuntimeError("Every API key was rejected (invalid/expired). Check AGNES_API_KEYS.") from last
            if not patient:
                raise RuntimeError(f"All API keys are rate limited; try again in about {int(e.wait)}s.") from last
            # pool-wide rate limit: rotate through the keys and wait until one comes back, then keep going
            wait = min(e.wait, MAX_WAIT_FOR_KEY)
            print(f"[model] all keys cooling (~{int(e.wait)}s, {pool.status()}); rotating and waiting {wait:.0f}s")
            if on_event:
                on_event(f"🔄 All API keys are rate limited — rotating keys and waiting {wait:.0f}s to keep going…")
            time.sleep(wait + 0.5)
            continue
        use_stream = _STREAM["ok"] and patient
        try:
            if use_stream:
                try:
                    import httpx
                    timeout = httpx.Timeout(60.0, connect=10.0, read=MODEL_IDLE_TIMEOUT)   # read = silence between chunks
                except ImportError:
                    timeout = float(MODEL_IDLE_TIMEOUT * 3)
                client = _client_for(key).with_options(timeout=timeout)
                return _assemble(client.chat.completions.create(stream=True, **kwargs))
            res = _client_for(key).chat.completions.create(**kwargs)
            return res.choices[0].message
        except openai.RateLimitError as e:
            pool.cooldown(index, _retry_after(e))
            last = e
        except (openai.AuthenticationError, openai.PermissionDeniedError) as e:
            pool.disable(index)
            last = e
        except openai.BadRequestError:
            if use_stream:  # provider doesn't support streaming: remember, and retry without it
                print("[model] streaming rejected; falling back to non-streaming")
                _STREAM["ok"] = False
                continue
            raise  # our request is wrong; another key won't help
        except (openai.APIStatusError, openai.APIConnectionError, openai.APITimeoutError) as e:
            if not patient:
                raise
            transient += 1
            last = e
            print(f"MODEL ERROR (key #{index + 1}): {type(e).__name__}")
            if transient > 2:
                break
            time.sleep(1.0 * transient)
    raise RuntimeError(f"Model unreachable: {type(last).__name__ if last else 'unknown error'}")


def _try_fast(query: str, history: list[dict]) -> str | None:
    """Answer a simple message with the cheap tool-less model. None = escalate to the full agent."""
    global _fast_off_until
    if time.monotonic() < _fast_off_until:
        return None
    msgs = [{"role": "system", "content": router.short_prompt()}] + router.plain_history(history) + [{"role": "user", "content": query}]
    try:
        msg = _call_model(msgs, None, model=AGNES_FAST_MODEL, patient=False)
    except Exception as e:
        print(f"[router] fast model failed ({type(e).__name__}); using the full agent for the next {ROUTER_RETRY_AFTER}s")
        _fast_off_until = time.monotonic() + ROUTER_RETRY_AFTER
        return None
    text = (msg.content or "").strip()
    if not text or text.upper().startswith(router.ESCALATE):
        STATS["escalated"] += 1
        return None
    STATS["fast"] += 1
    return text


def _is_bad_request(e: Exception) -> bool:
    t = f"{type(e).__name__} {e}".lower()
    return "badrequest" in t or "error code: 400" in t or "must be valid json" in t


def _as_dict(msg) -> dict:
    """Plain, minimal assistant message (safe to store as JSON and send back to the API)."""
    d = {"role": "assistant", "content": msg.content}
    if msg.tool_calls:
        d["tool_calls"] = [
            {"id": tc.id, "type": "function",
             "function": {"name": tc.function.name, "arguments": memory.valid_args(tc.function.arguments)}}
            for tc in msg.tool_calls
        ]
    return d


def _brief(name: str, args: dict) -> str:
    hint = args.get("command") or args.get("path") or args.get("query") or args.get("url") or args.get("name") \
        or args.get("action") or args.get("pattern") or ""
    return f"{name}: {str(hint).splitlines()[0][:60]}" if hint else name


def _truncate(content: str) -> str:
    if len(content) <= MAX_TOOL_CHARS:
        return content
    keep = MAX_TOOL_CHARS * 2 // 3  # keep the start AND the end: errors usually sit at the end
    return content[:keep] + ' ...[truncated]... ' + content[-(MAX_TOOL_CHARS - keep):]


def _run_tool(tc, on_event, seen: dict) -> dict:
    name = tc.function.name
    STATS["tool_calls"] += 1
    try:
        args = json.loads(tc.function.arguments or "{}")
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
        if on_event and name != "update_plan":
            on_event(f"⚙️ {_brief(name, args)}")
        sig = name + tc.function.arguments
        seen[sig] = seen.get(sig, 0) + 1
        result = execute(name, args)
        if name == "update_plan" and on_event is not None and hasattr(on_event, "set_plan"):
            on_event.set_plan(state.render_plan())
        if seen[sig] >= 3 and isinstance(result, dict):
            result["WARNING"] = (f"You have made this exact call {seen[sig]} times. Repeating it will not change the outcome: "
                                 "change your approach, or tell the user what is blocking you.")
    except PermissionError as e:  # sandbox refusal: model must report it, not route around it
        result = {"blocked": True, "reason": str(e),
                  "instruction": "Do NOT retry or work around this. Tell the user what was blocked."}
    except Exception as e:  # every tool call MUST get a result or the history becomes invalid
        print(f"TOOL ERROR {name}: {e!r}")
        result = {"error": f"{type(e).__name__}: {e}"}
    return {"role": "tool", "tool_call_id": tc.id, "content": _truncate(json.dumps(result, default=str, ensure_ascii=False))}


def _run_tools(tool_calls, on_event, seen) -> list[dict]:
    """Run the model's tool calls in order, but run consecutive read-only calls concurrently."""
    results, i = [], 0
    while i < len(tool_calls):
        j = i
        while j < len(tool_calls) and tool_calls[j].function.name in PARALLEL_SAFE:
            j += 1
        if j - i >= 2:
            STATS["parallel_batches"] += 1
            futures = [_pool_exec.submit(contextvars.copy_context().run, _run_tool, tc, on_event, seen) for tc in tool_calls[i:j]]
            results.extend(f.result() for f in futures)
            i = j
        else:
            results.append(_run_tool(tool_calls[i], on_event, seen))
            i += 1
    return results


def _context_block() -> str:
    """Notes + active project, appended to the system prompt each turn (small, and survives /reset)."""
    parts = [f"Now: {now_str()}."]
    notes = state.get_notes().strip()
    if notes:
        parts.append("YOUR NOTES FOR THIS CHAT (from the notes tool):\n" + notes[:state.NOTES_PROMPT_CHARS])
    proj = state.active_project()
    if proj:
        parts.append(f"ACTIVE PROJECT: {proj} (projects/{proj}/)")
    plan = state.render_plan()
    if plan:
        parts.append("CURRENT PLAN:\n" + plan)
    return "\n\n".join(parts)


def _retryable(e) -> bool:
    s = str(e).lower()
    return isinstance(e, RuntimeError) and any(
        k in s for k in ("rate limited", "model unreachable", "in time", "all api keys", "all keys"))


def agent(query: str, chat_id, display_name: str | None = None, on_event=None, route: bool = True, user_id=None,
          group_title: str | None = None, thread_id=None) -> str:
    """Run one user turn to completion. Thread-safe; turns for the same chat are serialised.
    user_id decides the access mode (owner may be unrestricted); group_title/thread_id tune behaviour inside groups."""
    ctx_token = current_chat_id.set(chat_id)
    tokens = [(current_user_id, current_user_id.set(user_id)), (current_group, current_group.set(group_title)),
              (current_thread_id, current_thread_id.set(thread_id))]
    try:
        with _chat_lock(chat_id):
            cancel.clear(chat_id)
            history = memory.load(chat_id)
            new = [{"role": "user", "content": f"{display_name}: {query}" if display_name else query}]
            reply = None
            if route and ROUTER_ENABLED and router.is_simple(query, history):
                fast = _try_fast(new[0]["content"], history)
                if fast is not None:
                    memory.append_many(chat_id, new + [{"role": "assistant", "content": fast}])
                    return fast
            STATS["full"] += 1
            if on_event:
                on_event("🤔 Thinking…")
            history = router.compact(history)
            turn_text = new[0]["content"][:4000]
            seen: dict = {}
            reply, cont, saved = None, 0, 0
            t0, nudges = time.monotonic(), 0
            while True:
                if cont:  # auto-continue: the previous segment hit the time/step budget; the job carries on here
                    t0, nudges = time.monotonic(), 0
                    msg = f"⏱ Auto-continue ({cont}/{AGENT_MAX_CONTINUES}) — job not finished yet, resuming…"
                    print(f"[agent] {msg}")
                    if on_event:
                        on_event(msg)
                step_cap = False
                try:
                    for _ in range(MAX_STEPS):
                        if cancel.is_set(chat_id):
                            reply = "🛑 Stopped. Say 'continue' to pick up where I left off."
                            new.append({"role": "assistant", "content": reply})
                            break
                        if time.monotonic() - t0 > MAX_TURN_SECONDS:
                            step_cap = True
                            break  # segment time budget: outer loop auto-resumes the job
                        system = build_system_prompt()
                        ctx = _context_block()
                        # Volatile context (time, notes, plan) goes LAST so [system + tools + history] is the same prefix on every
                        # step: providers with prefix caching then skip re-processing it (faster first token, cheaper).
                        tail = [{"role": "user", "content": "[automatic context update, not from the user; do not reply to it]\n" + ctx}] \
                            if (ctx and CTX_TAIL) else []
                        msgs = [{"role": "system", "content": system + ("\n\n" + ctx if ctx and not CTX_TAIL else "")}] \
                            + history + router.compact_turn(new) + tail
                        recent = {tc["function"]["name"] for m in (history + new)[-16:] for tc in (m.get("tool_calls") or [])}
                        msg = _call_model(msgs, schemas_for(turn_text, recent), on_event=on_event)  # re-read every step: picks up freshly created tools
                        new.append(_as_dict(msg))
                        if not msg.tool_calls:
                            left = state.unfinished() if any(k.startswith('update_plan') for k in seen) else []  # only plans made this turn
                            if left and nudges < AGENT_MAX_NUDGES and not cancel.is_set(chat_id):
                                nudges += 1  # don't let it stop with its own plan half done
                                new.append({"role": "user", "content": "[system] Your plan still has unfinished items: "
                                            + "; ".join(t["text"] for t in left[:6]) + ". Keep working, or call update_plan to mark "
                                            "them done/skipped (and tell the user why), then give your final reply."})
                                continue
                            reply = (msg.content or "").strip() or "✅ Done."
                            break
                        new.extend(_run_tools(msg.tool_calls, on_event, seen))
                    else:
                        step_cap = True   # per-segment step budget: outer loop auto-resumes the job
                    if reply is not None:
                        break
                    if not step_cap:
                        break
                    if cont >= AGENT_MAX_CONTINUES:
                        reply = "⏱ I hit my limit for this run. Say 'continue' and I'll finish it."
                        new.append({"role": "assistant", "content": reply})
                        break
                    cont += 1
                except Exception as e:
                    if _retryable(e) and cont < AGENT_MAX_CONTINUES:
                        cont += 1
                        wait = min(60, 3 * cont)
                        print(f"[agent] model error, auto-retrying ({cont}/{AGENT_MAX_CONTINUES}): {e}")
                        if on_event:
                            on_event(f"⚠️ Model error ({str(e)[:120]}) — retrying automatically in {wait}s…")
                        time.sleep(wait)
                        continue
                    reply = f"⚠️ I couldn't complete that: {e}"
                    if new and new[-1].get("role") == "assistant" and new[-1].get("tool_calls"):
                        new.pop()
                    new.append({"role": "assistant", "content": reply})
                finally:
                    if len(new) > saved:  # persist incrementally so auto-continue never duplicates history
                        memory.append_many(chat_id, new[saved:])
                        saved = len(new)
                if reply is not None:  # finished (or a fatal, non-retryable error) — stop auto-continuing
                    break
            return reply
    finally:
        for var, tok in tokens:
            var.reset(tok)
        current_chat_id.reset(ctx_token)
