import os
import platform
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_env_file():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env_file()

WAKE_WORDS = {"aana", "ana", "anna", "hey aana", "ok aana", "a.a.n.a"}
VOICE_EN = "en-US-AvaNeural"
VOICE_HI = "hi-IN-SwaraNeural"
WEB_PORT = 8080
SYSTEM = platform.system()

# Gemini API configuration (set GEMINI_API_KEY in .env or Windows env vars)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

# Local Ollama fallback configuration
OLLAMA_URL = "http://localhost:11434/api/chat"
CHAT_MODEL = "llama3.2"
VISION_MODEL = "moondream"

# Memory configuration
MEMORY_ENABLED = True
MEMORY_FILE = BASE_DIR / "aana_memory.json"
MAX_CONTEXT_TURNS = 10