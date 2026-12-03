import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="sagentic_test_")
os.environ.setdefault("AGNES_API_KEYS", "test-key")

# Optional third-party packages that tests never really use
for name in ("telebot", "telegramify_markdown", "openai"):
    try:
        __import__(name)
    except ImportError:
        m = types.ModuleType(name)
        if name == "openai":
            class _E(Exception):
                pass
            for n in ("RateLimitError", "AuthenticationError", "PermissionDeniedError", "BadRequestError", "APIStatusError",
                      "APIConnectionError", "APITimeoutError"):
                setattr(m, n, type(n, (_E,), {}))
            m.OpenAI = lambda **kw: None
        if name == "telebot":
            m.TeleBot = lambda *a, **k: types.SimpleNamespace(send_message=lambda *a, **k: None)
            m.types = types.SimpleNamespace(
                InlineKeyboardMarkup=lambda: types.SimpleNamespace(row=lambda *b: None),
                InlineKeyboardButton=lambda text, callback_data=None: (text, callback_data))
        sys.modules[name] = m

try:
    from google import genai  # noqa: F401
except ImportError:
    g = types.ModuleType("google")
    g.__path__ = []
    ge = types.ModuleType("google.genai")
    ge.types = types.ModuleType("google.genai.types")
    ge.Client = lambda **kw: None
    g.genai = ge
    sys.modules.update({"google": g, "google.genai": ge, "google.genai.types": ge.types})

import pytest  # noqa: E402

from context import current_chat_id  # noqa: E402


@pytest.fixture()
def chat():
    """A fresh chat id bound to the context var, with a clean shell session afterwards."""
    cid = f"t{os.urandom(3).hex()}"
    tok = current_chat_id.set(cid)
    yield cid
    from agent import procs, shellsession
    procs.stop(cid)
    shellsession.reset(cid)
    current_chat_id.reset(tok)
