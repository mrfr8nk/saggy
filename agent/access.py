"""Access modes: sandboxed (default) or unrestricted (owner only).

Unrestricted is a global switch the owner flips with /mode, but it only ever applies to turns started by an owner
(a group member who is not an owner stays sandboxed even while the owner has it on). In unrestricted mode:
no path confinement, commands run as the bot's own user with the full environment, the command guard only stops
a short list of catastrophic commands (they need explicit confirmation), and the browser may reach local/private hosts.
"""
import json
import threading

from context import current_user_id
from settings import DATA_DIR, OWNER_IDS, norm_id

_FILE = DATA_DIR / "access.json"
_lock = threading.Lock()
_flag: bool | None = None


def is_owner(user_id) -> bool:
    return user_id is not None and norm_id(user_id) in OWNER_IDS


def enabled() -> bool:
    """The global switch (persisted)."""
    global _flag
    if _flag is None:
        try:
            _flag = bool(json.loads(_FILE.read_text()).get("unrestricted"))
        except (OSError, ValueError):
            _flag = False
    return _flag


def set_enabled(value: bool) -> None:
    global _flag
    with _lock:
        _flag = bool(value)
        _FILE.write_text(json.dumps({"unrestricted": _flag}))


def unrestricted() -> bool:
    """True only for the current turn when the switch is on AND the person talking is an owner."""
    return enabled() and is_owner(current_user_id.get())


def mode_name() -> str:
    return "unrestricted" if unrestricted() else "sandboxed"
