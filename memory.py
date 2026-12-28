import json
from datetime import datetime
import config

class MemoryManager:
    def __init__(self, path=config.MEMORY_FILE, max_turns=12):
        self.path = path
        self.max_turns = max_turns
        self.data = {"turns": [], "facts": {}, "commands": []}
        self._load()

    def _load(self):
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data["turns"] = loaded.get("turns", [])[-(self.max_turns * 2):]
                    self.data["facts"] = loaded.get("facts", {})
                    self.data["commands"] = loaded.get("commands", [])[-30:]
            except Exception:
                pass

    def _save(self):
        if not config.load_settings().get("memory_enabled", True):
            return
        try:
            self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def add_turn(self, role: str, text: str):
        if not text:
            return
        self.data["turns"].append({"role": role, "text": text, "ts": datetime.now().strftime("%H:%M:%S")})
        self.data["turns"] = self.data["turns"][-(self.max_turns * 2):]
        self._save()

    def add_command(self, cmd: str):
        self.data["commands"].append({"cmd": cmd, "ts": datetime.now().strftime("%H:%M:%S")})
        self.data["commands"] = self.data["commands"][-30:]
        self._save()

    def remember_fact(self, key: str, value: str):
        self.data["facts"][key.strip().lower()] = value.strip()
        self._save()

    def get_facts_summary(self) -> str:
        if not self.data["facts"]:
            return ""
        return "User preferences/facts: " + "; ".join(f"{k}: {v}" for k, v in self.data["facts"].items())

    def get_gemini_history(self):
        return [{"role": t["role"], "parts": [{"text": t["text"]}]} for t in self.data["turns"]]

    def get_ollama_history(self):
        return [{"role": "assistant" if t["role"] == "model" else "user", "content": t["text"]} for t in self.data["turns"]]
