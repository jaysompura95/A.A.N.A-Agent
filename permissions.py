import threading
from pathlib import Path
import config

ALLOWED_ROOTS = [
    config.BASE_DIR.resolve(),
    (Path.home() / "Desktop").resolve(),
    (Path.home() / "Documents").resolve(),
    (Path.home() / "Downloads").resolve(),
]

def is_safe_path(target: Path) -> bool:
    try:
        resolved = target.resolve()
        return any(resolved == root or root in resolved.parents for root in ALLOWED_ROOTS)
    except Exception:
        return False

def resolve_user_path(raw: str) -> Path:
    text = raw.strip().strip('"').strip("'")
    lower = text.lower()
    home = Path.home()
    if lower in {"desktop", "documents", "downloads"}:
        return (home / lower.capitalize()).resolve()
    p = Path(text)
    if not p.is_absolute():
        for base in [home / "Desktop", home / "Documents", home / "Downloads", config.BASE_DIR]:
            candidate = (base / text).resolve()
            if candidate.exists():
                return candidate
        return (home / "Desktop" / text).resolve()
    return p.resolve()

class PermissionManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._pending = None

    def request_confirmation(self, description: str, action_fn, timeout: float = 20.0) -> tuple[bool, str]:
        ev = threading.Event()
        with self._lock:
            self._pending = {"description": description, "action": action_fn, "event": ev, "approved": False}
        ev.wait(timeout=timeout)
        with self._lock:
            pending = self._pending
            self._pending = None
        if pending and pending["approved"]:
            return True, pending["action"]()
        return False, "Action cancelled because it was not confirmed."

    def resolve_pending(self, approved: bool) -> bool:
        with self._lock:
            if not self._pending:
                return False
            self._pending["approved"] = approved
            self._pending["event"].set()
            return True

    def get_pending_description(self) -> str | None:
        with self._lock:
            return self._pending["description"] if self._pending else None
