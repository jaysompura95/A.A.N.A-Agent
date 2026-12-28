import json
import os
import platform
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_env():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
SYSTEM = platform.system()
WEB_PORT = 8080
WAKE_WORDS = {"aana", "ana", "anna", "hey aana", "ok aana", "a.a.n.a"}
VOICE_EN = "en-US-AvaNeural"
VOICE_HI = "hi-IN-SwaraNeural"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
OLLAMA_URL = "http://localhost:11434/api/chat"
CHAT_MODEL = "llama3.2"
VISION_MODEL = "moondream"

MEMORY_FILE = BASE_DIR / "aana_memory.json"
SETTINGS_FILE = BASE_DIR / "aana_settings.json"
DEFAULT_SETTINGS = {
    "voice_en": VOICE_EN,
    "voice_hi": VOICE_HI,
    "wake_word_enabled": True,
    "clap_enabled": False,
    "continuous_listening": True,
    "privacy_mute": False,
    "memory_enabled": True,
}


def load_settings() -> dict:
    data = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                data.update(saved)
        except Exception:
            pass
    return data


def save_settings(settings: dict) -> dict:
    global VOICE_EN, VOICE_HI
    merged = load_settings()
    merged.update(settings)
    VOICE_EN = merged.get("voice_en", VOICE_EN)
    VOICE_HI = merged.get("voice_hi", VOICE_HI)
    SETTINGS_FILE.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged
