"""Central settings. Secrets come from the environment / .env ONLY (no hardcoded fallbacks)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# Everything that must survive restarts lives under DATA_DIR (point it at a persistent disk, e.g. /data on Render).
DATA_DIR = Path(os.getenv("DATA_DIR") or ROOT).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
WORKSPACE_ROOT = DATA_DIR / "workspace"
CUSTOM_TOOLS_DIR = DATA_DIR / "custom_tools"
SKILLS_DIR = ROOT / "skills"
AGENT_DB = DATA_DIR / "agent_memory.db"

BOT_NAME = os.getenv("BOT_NAME", "Fundo AI")
DEV_NAME = os.getenv("DEV_NAME", "Darrell Mucheri")
DEV_PORTFOLIO = os.getenv("DEV_PORTFOLIO", "https://darrellmucheri.com/")
# Fundo: lowest plan that may use the agent's heavy tools (shell, projects, previews, browser). FREE/STARTER/BASIC/PRO/PREMIUM
AGENT_BUILDER_MIN_PLAN = os.getenv("AGENT_BUILDER_MIN_PLAN", "PRO").upper()
# Fundo: Paynow (EcoCash). Leave empty to disable online payments (use gift codes / /grant instead).
PAYNOW_ID = os.getenv("PAYNOW_ID", "")
PAYNOW_KEY = os.getenv("PAYNOW_KEY", "")
PAYNOW_AUTH_EMAIL = os.getenv("PAYNOW_AUTH_EMAIL", "")
PAY_ECOCASH_NUMBER = os.getenv("PAY_ECOCASH_NUMBER", "")   # manual payments: where students send money
PAY_ACCOUNT_NAME = os.getenv("PAY_ACCOUNT_NAME", "")
BOT_PHONE = os.getenv("BOT_PHONE", "")          # the bot's WhatsApp number (digits), used for invite links
TIMEZONE = os.getenv("TIMEZONE", "Africa/Harare")

def env_list(*names: str) -> list[str]:
    """Comma/space/newline separated values from the first set variable(s); de-duplicated, order kept."""
    out: list[str] = []
    for name in names:
        for part in (os.getenv(name) or "").replace("\n", ",").replace(" ", ",").split(","):
            part = part.strip()
            if part and part not in out:
                out.append(part)
    return out


# LLM brain (OpenAI-compatible). AGNES_API_KEYS="k1,k2,k3" (AGNES_API_KEY is also accepted).
AGNES_API_KEYS = env_list("AGNES_API_KEYS", "AGNES_API_KEY")
AGNES_BASE_URL = os.getenv("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1")
AGNES_MODEL = os.getenv("AGNES_MODEL", "agnes-2.5-flash")            # agent brain: tools, reasoning, long context
# Agnes has no auto-routing (each model is picked by ID), so the bot routes itself: simple chat goes to this cheaper
# model with no tools and a tiny prompt; anything needing tools/files/web escalates to AGNES_MODEL.
AGNES_FAST_MODEL = os.getenv("AGNES_FAST_MODEL", "agnes-1.5-flash")
AGNES_ROUTER = os.getenv("AGNES_ROUTER", "1") == "1"

# Gemini (vision / audio / pdf understanding)
# Tried in order; a model that is rate limited (429), missing (404) or overloaded (5xx) is skipped for a while.
# Each model has its own quota, so the chain doubles as 429 backup.
GEMINI_VISION_MODELS = env_list("GEMINI_VISION_MODELS", "GEMINI_VISION_MODEL") or [
    "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
GEMINI_VISION_MODEL = GEMINI_VISION_MODELS[0]
# NOTE: Google applies Gemini limits per Google Cloud *project*, so extra keys only help if they come from different projects.
GEMINI_API_KEYS = env_list("GEMINI_API_KEYS", "GEMINI_API_KEY")

# Shell sandbox: when the bot runs as root (Docker) commands are dropped to this unprivileged user.
SANDBOX_UID = int(os.getenv("SANDBOX_UID", "0") or 0)
SANDBOX_GID = int(os.getenv("SANDBOX_GID", "0") or 0)

# Agent limits
MAX_STEPS = int(os.getenv("AGENT_MAX_STEPS", "40"))        # model calls per user turn (builds need more than chat)
MAX_HISTORY = int(os.getenv("AGENT_MAX_HISTORY", "120"))    # messages reloaded per turn
MAX_TOOL_CHARS = int(os.getenv("AGENT_MAX_TOOL_CHARS", "6000"))
MAX_CUSTOM_TOOLS = 50
MAX_TURN_SECONDS = int(os.getenv("AGENT_MAX_SECONDS", "1800"))    # wall-clock budget per resume segment; when it expires the agent auto-continues (up to AGENT_MAX_CONTINUES times) instead of stopping

# Model latency: stream responses so a stalled generation is detected after MODEL_IDLE_TIMEOUT seconds of silence
# (before: one 90 s wait x up to 4 retries = 6+ minutes for a single stuck step). One step may never exceed MODEL_STEP_BUDGET.
AGENT_STREAM = os.getenv("AGENT_STREAM", "1") == "1"
MODEL_IDLE_TIMEOUT = int(os.getenv("MODEL_IDLE_TIMEOUT", "35"))
MODEL_STEP_BUDGET = int(os.getenv("MODEL_STEP_BUDGET", "100"))
SUBAGENT_MAX = int(os.getenv("SUBAGENT_MAX", "4"))                # parallel sub-agents in one delegate call
AGENT_MAX_CONTINUES = int(os.getenv("AGENT_MAX_CONTINUES", "3"))   # auto-resumes when the time/step budget expires mid-job
AGENT_MAX_NUDGES = int(os.getenv("AGENT_MAX_NUDGES", "5"))         # [system] nudges before the turn may end

# Who is the owner (may use /mode unrestricted). OWNER_IDS="123,456"; falls back to "admins" in config.json.
def _config_admins() -> list[str]:
    import json
    try:
        return [str(a) for a in json.loads((ROOT / "config.json").read_text()).get("admins", [])]
    except (OSError, ValueError):
        return []

# Groups: "mention" (answer when @mentioned / replied to / commanded), "all" (answer every message), "owner" (answer ONLY the owner's messages, ignore everyone else), "off" (ignore groups)
GROUP_MODE = os.getenv("GROUP_MODE", "mention").lower()
BROWSER_IDLE_SECONDS = int(os.getenv("BROWSER_IDLE_SECONDS", "600"))
MAX_PARALLEL_TOOLS = int(os.getenv("AGENT_PARALLEL_TOOLS", "6"))  # read-only tool calls run concurrently

# Shell engine: one persistent bash session per chat (cd/export/venv survive between calls)
SHELL_DEFAULT_TIMEOUT = int(os.getenv("SHELL_DEFAULT_TIMEOUT", "60"))
SHELL_MAX_TIMEOUT = int(os.getenv("SHELL_MAX_TIMEOUT", "900"))
SHELL_IDLE_SECONDS = int(os.getenv("SHELL_IDLE_SECONDS", "1800"))   # idle sessions are closed

# Background processes (dev servers) and public previews
BG_MAX_PER_CHAT = int(os.getenv("BG_MAX_PER_CHAT", "5"))
BG_TTL_SECONDS = int(os.getenv("BG_TTL_SECONDS", "7200"))          # servers are stopped after this long
TUNNEL_TTL_SECONDS = int(os.getenv("TUNNEL_TTL_SECONDS", "3600"))  # public preview links expire after this long
MAX_SCHEDULES_PER_CHAT = int(os.getenv("MAX_SCHEDULES_PER_CHAT", "20"))
MAX_UPLOAD_BYTES = int(float(os.getenv("MAX_UPLOAD_MB", "20")) * 1024 * 1024)  # largest file the bot downloads from a user


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def norm_id(value) -> str:
    """WhatsApp phone numbers are compared as digits only ('+263 77 123 4567' == '263771234567').
    Business-scoped user ids (BSUIDs, e.g. 'US.1349...') are kept as they are."""
    v = str(value).strip()
    digits = "".join(ch for ch in v if ch.isdigit())
    return digits if digits and all(ch.isdigit() or ch in "+ -()" for ch in v) else v


# Who is the owner (may use /mode unrestricted): WhatsApp numbers with country code, e.g. OWNER_IDS=263771234567
OWNER_IDS = {norm_id(x) for x in env_list("OWNER_IDS", "OWNER_ID")} | {norm_id(x) for x in _config_admins()}
# Optional allow-list. Empty = anyone who messages the number can use the bot.
ALLOWED_NUMBERS = {norm_id(x) for x in env_list("ALLOWED_NUMBERS")}

# ---- WhatsApp Cloud API (Meta) -------------------------------------------------------------------------------------
WA_ACCESS_TOKEN = os.getenv("WA_ACCESS_TOKEN", "")            # permanent System User token (whatsapp_business_messaging)
WA_PHONE_NUMBER_ID = os.getenv("WA_PHONE_NUMBER_ID", "")      # the *ID* of the business phone number, not the number itself
WA_VERIFY_TOKEN = os.getenv("WA_VERIFY_TOKEN", "")            # any secret string you also type into Meta's webhook settings
WA_APP_SECRET = os.getenv("WA_APP_SECRET", "")                # App settings > Basic > App secret (signs every webhook call)
WA_GRAPH_VERSION = os.getenv("WA_GRAPH_VERSION", "v23.0")
WA_API_BASE = os.getenv("WA_API_BASE", "https://graph.facebook.com")
WA_ALLOW_UNSIGNED = os.getenv("WA_ALLOW_UNSIGNED", "0") == "1"  # local testing only: accept webhooks without a signature
WA_MIN_GAP = float(os.getenv("WA_MIN_GAP", "0.8"))            # seconds between messages to the same person (pair rate limit)
WA_STALE_SECONDS = int(os.getenv("WA_STALE_SECONDS", "900"))  # messages older than this (redelivered after downtime) are ignored; 0 = keep all
WA_REMINDER_TEMPLATE = os.getenv("WA_REMINDER_TEMPLATE", "")  # approved template with ONE body variable, used outside the 24 h window
WA_REMINDER_LANG = os.getenv("WA_REMINDER_LANG", "en_US")
PORT = int(os.getenv("PORT", "8080"))
