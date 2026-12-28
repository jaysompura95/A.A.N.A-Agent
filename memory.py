import json
from datetime import datetime
from pathlib import Path
import config


class ConversationMemory:
    def __init__(self, path: Path = config.MEMORY_FILE, max_turns: int = config.MAX_CONTEXT_TURNS):
        self.path = path
        self.max_turns = max_turns
        self.turns = []
        if config.MEMORY_ENABLED:
            self._load()

    def _load(self):
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self.turns = data[-(self.max_turns * 2):]
        except Exception:
            self.turns = []

    def _save(self):
        if not config.MEMORY_ENABLED:
            return
        try:
            self.path.write_text(json.dumps(self.turns[-(self.max_turns * 2):], indent=2), encoding="utf-8")
        except Exception:
            pass

    def add(self, role: str, text: str):
        if not text:
            return
        self.turns.append({
            "role": role,  # "user" or "model"
            "text": text,
            "ts": datetime.now().isoformat(timespec="seconds"),
        })
        self.turns = self.turns[-(self.max_turns * 2):]
        self._save()

    def get_recent_for_gemini(self):
        return [{"role": t["role"], "parts": [{"text": t["text"]}]} for t in self.turns[-(self.max_turns * 2):]]

    def get_recent_for_ollama(self):
        return [
            {"role": "assistant" if t["role"] == "model" else "user", "content": t["text"]}
            for t in self.turns[-(self.max_turns * 2):]
        ]

    def clear(self):
        self.turns = []
        self._save()