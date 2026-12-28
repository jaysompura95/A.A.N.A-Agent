import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent

# Protect existing working aana.py with automatic backup
if (BASE / "aana.py").exists() and not (BASE / "aana.backup.py").exists():
    shutil.copy2(BASE / "aana.py", BASE / "aana.backup.py")
    print("Backup created: aana.backup.py")

FILES = {
    ".gitignore": r'''venv/
__pycache__/
*.pyc
*.mp3
.env
aana_memory.json
aana_settings.json
aana_screenshot.png
aana.backup.py
model/
''',

    "requirements.txt": r'''PyQt6
edge-tts
pygame-ce
pyttsx3
sounddevice
SpeechRecognition
psutil
pyautogui
requests
Pillow
''',

    "push_github.bat": r'''@echo off
cd /d "%~dp0"
git --version >nul 2>&1
if errorlevel 1 (
    echo Git install nahi hai! https://git-scm.com/downloads se install karo.
    pause
    exit /b
)
git config user.name >nul 2>&1
if not errorlevel 1 goto has_user
set /p GNAME=Apna Naam likho (GitHub ke liye): 
set /p GEMAIL=Apna GitHub Email likho: 
git config --global user.name "%GNAME%"
git config --global user.email "%GEMAIL%"
:has_user
set /p REPO_URL=Apna GitHub Repo URL paste karo (https://github.com/...git): 
git init
git add .
git commit -m "Upgrade A.A.N.A modular AI desktop assistant with futuristic dashboard"
git branch -M main
git remote remove origin >nul 2>&1
git remote add origin "%REPO_URL%"
git push -u origin main
pause
''',

    "config.py": r'''import json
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

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
OLLAMA_URL = "http://localhost:11434/api/chat"
CHAT_MODEL = "llama3.2"
VISION_MODEL = "moondream"

MEMORY_FILE = BASE_DIR / "aana_memory.json"
SETTINGS_FILE = BASE_DIR / "aana_settings.json"
DEFAULT_SETTINGS = {
    "voice_en": "en-US-AvaNeural",
    "voice_hi": "hi-IN-SwaraNeural",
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
    merged = load_settings()
    merged.update(settings)
    SETTINGS_FILE.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged
''',

    "memory.py": r'''import json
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
''',

    "monitor.py": r'''import socket
from datetime import datetime
import psutil

def is_online() -> bool:
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=1.2).close()
        return True
    except OSError:
        return False

def get_metrics(include_net: bool = False) -> dict:
    bat = psutil.sensors_battery()
    now = datetime.now()
    data = {
        "cpu": psutil.cpu_percent(interval=None),
        "ram": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage("/").percent,
        "battery": round(bat.percent, 1) if bat else None,
        "date": now.strftime("%a, %d %b %Y"),
        "time": now.strftime("%I:%M:%S %p"),
    }
    if include_net:
        data["online"] = is_online()
    return data
''',

    "permissions.py": r'''import threading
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
''',

    "automation.py": r'''import base64
import ctypes
import io
import os
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser
from pathlib import Path
import psutil
import pyautogui
import requests
import config
from monitor import get_metrics
from permissions import is_safe_path, resolve_user_path

APPROVED_APPS = {
    "notepad": ("notepad.exe", "notepad"),
    "chrome": ("chrome.exe", "start chrome"),
    "calculator": ("CalculatorApp.exe", "calc"),
    "vscode": ("Code.exe", "code"),
    "vs code": ("Code.exe", "code"),
    "explorer": ("explorer.exe", "explorer"),
    "spotify": ("Spotify.exe", "start spotify:"),
    "whatsapp": (None, "https://web.whatsapp.com"),
}
CONFIRM_REQUIRED = {"close_app", "edit_file", "rename_file", "organize_folder", "run_python_script", "lock_laptop"}

def open_app(app_name: str) -> str:
    app = app_name.lower().strip()
    if app not in APPROVED_APPS:
        return f"'{app_name}' is not in the approved applications list."
    _, launch = APPROVED_APPS[app]
    try:
        if launch.startswith("http"):
            webbrowser.open(launch)
            return f"Opening {app_name.capitalize()}."
        if config.SYSTEM == "Windows":
            subprocess.Popen(launch, shell=True)
        elif config.SYSTEM == "Darwin":
            subprocess.Popen(["open", "-a", app_name])
        else:
            subprocess.Popen([launch])
        return f"Opening {app_name.capitalize()}."
    except Exception as e:
        return f"Could not open {app_name}: {e}"

def close_app(app_name: str) -> str:
    app = app_name.lower().strip()
    if app not in APPROVED_APPS or not APPROVED_APPS[app][0]:
        return f"Cannot close '{app_name}' safely."
    proc_name = APPROVED_APPS[app][0].lower()
    closed = 0
    for p in psutil.process_iter(["name"]):
        try:
            if p.info["name"] and p.info["name"].lower() == proc_name:
                p.terminate()
                closed += 1
        except Exception:
            pass
    return f"Closed {app_name}." if closed else f"{app_name} is not running."

def open_folder(folder_name: str) -> str:
    p = resolve_user_path(folder_name)
    if not is_safe_path(p) or not p.exists():
        return "That folder is outside safe directories or does not exist."
    if config.SYSTEM == "Windows":
        os.startfile(p)
    elif config.SYSTEM == "Darwin":
        subprocess.Popen(["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p)])
    return f"Opening folder {p.name}."

def search_web(query: str) -> str:
    webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(query)}")
    return f"Searching Google for {query}."

def open_youtube(query: str) -> str:
    webbrowser.open(f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}")
    return f"Opening YouTube for {query}."

def get_system_status(_: str = "") -> str:
    m = get_metrics()
    bat = f"Battery is at {m['battery']} percent." if m["battery"] is not None else ""
    return f"CPU is at {m['cpu']} percent, RAM is at {m['ram']} percent, Disk is {m['disk']} percent used. {bat}".strip()

def media_control(action: str) -> str:
    keys = {"volume_up": "volumeup", "volume_down": "volumedown", "mute": "volumemute", "play_pause": "playpause", "next": "nexttrack", "prev": "prevtrack"}
    if action not in keys:
        return "Unknown media action."
    pyautogui.press(keys[action])
    return f"Done: {action.replace('_', ' ')}."

def search_files(filename: str) -> str:
    target = filename.lower().strip()
    matches = []
    for folder in [Path.home() / "Desktop", Path.home() / "Documents", Path.home() / "Downloads"]:
        if folder.exists():
            for p in folder.rglob("*"):
                if target in p.name.lower():
                    matches.append(p)
                    if len(matches) >= 5:
                        break
    if not matches:
        return f"No files matching {filename} found."
    if config.SYSTEM == "Windows":
        os.startfile(matches[0])
    return f"Found {len(matches)} match(es). Opening {matches[0].name}."

def read_document(filename: str) -> str:
    p = resolve_user_path(filename)
    if not is_safe_path(p) or not p.is_file():
        return "Cannot read that file safely or file not found."
    if p.suffix.lower() not in {".txt", ".md", ".py", ".json", ".csv", ".log"}:
        return f"Reading {p.suffix} is not supported; try .txt, .md, or .py."
    return f"Here is {p.name}: {p.read_text(encoding='utf-8', errors='ignore')[:600]}"

def create_file(spec: str) -> str:
    parts = spec.split("|", 1)
    p = resolve_user_path(parts[0].strip())
    if not is_safe_path(p):
        return "Path is outside allowed user folders."
    if p.exists():
        return f"{p.name} already exists."
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(parts[1].strip() if len(parts) > 1 else "", encoding="utf-8")
    return f"Created {p.name}."

def edit_file(spec: str) -> str:
    parts = spec.split("|", 1)
    if len(parts) < 2:
        return "Specify filename and content separated by '|'."
    p = resolve_user_path(parts[0].strip())
    if not is_safe_path(p) or not p.is_file():
        return "File not found inside allowed folders."
    with p.open("a", encoding="utf-8") as f:
        f.write("\n" + parts[1].strip())
    return f"Updated {p.name}."

def rename_file(spec: str) -> str:
    parts = spec.split("|", 1)
    if len(parts) < 2:
        return "Specify old name and new name separated by '|'."
    src = resolve_user_path(parts[0].strip())
    dst = src.with_name(parts[1].strip())
    if not (is_safe_path(src) and is_safe_path(dst)) or not src.exists() or dst.exists():
        return "Invalid path, source missing, or target already exists."
    src.rename(dst)
    return f"Renamed {src.name} to {dst.name}."

def organize_folder(folder_name: str) -> str:
    folder = resolve_user_path(folder_name or "Downloads")
    if not is_safe_path(folder) or not folder.is_dir():
        return "Folder not allowed or does not exist."
    cats = {"Images": {".png", ".jpg", ".jpeg", ".gif", ".webp"}, "Documents": {".pdf", ".docx", ".txt", ".xlsx", ".csv"}, "Code": {".py", ".js", ".html", ".css", ".json"}, "Archives": {".zip", ".rar", ".7z"}}
    moved = 0
    for item in folder.iterdir():
        if item.is_file():
            for cat, exts in cats.items():
                if item.suffix.lower() in exts:
                    d = folder / cat
                    d.mkdir(exist_ok=True)
                    if not (d / item.name).exists():
                        shutil.move(str(item), str(d / item.name))
                        moved += 1
                    break
    return f"Organized {moved} file(s) in {folder.name}."

def run_python_script(filename: str) -> str:
    p = resolve_user_path(filename)
    if not is_safe_path(p) or not p.is_file() or p.suffix.lower() != ".py":
        return "Only existing .py scripts inside safe folders can be run."
    subprocess.Popen([sys.executable, str(p)], cwd=str(p.parent))
    return f"Running Python script {p.name}."

def take_screenshot(_: str = "") -> str:
    pyautogui.screenshot(Path.home() / "Desktop" / "aana_screenshot.png")
    return "Screenshot saved to your Desktop."

def analyze_screen(question: str) -> str:
    try:
        img = pyautogui.screenshot()
        img.thumbnail((1280, 720))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        resp = requests.post(config.OLLAMA_URL, json={"model": config.VISION_MODEL, "messages": [{"role": "user", "content": question or "Describe what is on my screen briefly.", "images": [b64]}], "stream": False}, timeout=25)
        return resp.json()["message"]["content"].strip()
    except Exception:
        return "Screen vision requires free Ollama running with the moondream model."

def lock_laptop(_: str = "") -> str:
    if config.SYSTEM == "Windows":
        ctypes.windll.user32.LockWorkStation()
    return "Locking your laptop."

def type_text(text: str) -> str:
    pyautogui.write(text, interval=0.02)
    return "Typed it out."

TOOLS = {
    "open_app": open_app, "close_app": close_app, "open_folder": open_folder, "search_web": search_web,
    "open_youtube": open_youtube, "get_system_status": get_system_status, "media_control": media_control,
    "search_files": search_files, "read_document": read_document, "create_file": create_file,
    "edit_file": edit_file, "rename_file": rename_file, "organize_folder": organize_folder,
    "run_python_script": run_python_script, "take_screenshot": take_screenshot, "analyze_screen": analyze_screen,
    "lock_laptop": lock_laptop, "type_text": type_text,
}
''',

    "ai_engine.py": r'''import json
import re
import requests
import config
from automation import CONFIRM_REQUIRED
from memory import MemoryManager

SYSTEM_PROMPT = """
You are A.A.N.A, a professional, intelligent female AI desktop assistant.
You understand English, Hindi, and Hinglish naturally, and help with coding, problem-solving, and computer tasks.
Reply ONLY in valid JSON:
{
  "tool": "none | open_app | close_app | open_folder | search_web | open_youtube | get_system_status | media_control | search_files | read_document | create_file | edit_file | rename_file | organize_folder | run_python_script | take_screenshot | analyze_screen | lock_laptop | type_text",
  "arg": "argument string or empty string",
  "reply": "Short, natural spoken reply (1-3 sentences)"
}
"""

class AIEngine:
    def __init__(self, memory: MemoryManager, permissions):
        self.memory = memory
        self.permissions = permissions

    @staticmethod
    def strip_wake(text: str) -> str:
        return re.sub(r"^(hey\s+|ok\s+)?(a\.a\.n\.a|aana|ana|anna)[\s,:\-!]*", "", text.strip(), flags=re.IGNORECASE).strip()

    @staticmethod
    def _parse_json(raw: str) -> dict:
        t = raw.strip()
        if t.startswith("```"):
            t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.DOTALL).strip()
        return json.loads(t)

    def _run_tool(self, tool: str, arg: str, tools: dict, speak_cb=None) -> str:
        if tool not in tools:
            return "Unknown tool."
        if tool in CONFIRM_REQUIRED:
            desc = f"{tool.replace('_', ' ')} ({arg or 'system'})"
            if speak_cb:
                speak_cb(f"Please confirm: do you want me to {desc}? Say yes or click approve.")
            _, msg = self.permissions.request_confirmation(desc, lambda: tools[tool](arg))
            return msg
        return tools[tool](arg)

    def _quick_match(self, clean: str, tools: dict, speak_cb=None) -> str | None:
        t = clean.lower().strip()
        if t in {"", "hello", "hi", "hey"}:
            return "Hello! All systems are online."
        if any(p in t for p in ["what can you do", "kya kar sakti ho"]):
            return "I can help you manage applications, files, information, and everyday computer tasks."
        if t.startswith("remember "):
            fact = clean[9:].strip()
            self.memory.remember_fact(f"note_{len(self.memory.data['facts']) + 1}", fact)
            return f"Got it, I will remember that: {fact}."
        if "screenshot" in t:
            return self._run_tool("take_screenshot", "", tools, speak_cb)
        if any(k in t for k in ["battery", "cpu", "system status", "ram"]):
            return self._run_tool("get_system_status", "", tools, speak_cb)
        if any(k in t for k in ["volume up", "increase volume", "volume badhao", "awaaz badhao"]):
            return self._run_tool("media_control", "volume_up", tools, speak_cb)
        if any(k in t for k in ["volume down", "decrease volume", "volume kam", "awaaz kam"]):
            return self._run_tool("media_control", "volume_down", tools, speak_cb)
        if "mute" in t or "chup" in t:
            return self._run_tool("media_control", "mute", tools, speak_cb)
        if any(k in t for k in ["play song", "pause", "gana bajao", "music chalao"]):
            return self._run_tool("media_control", "play_pause", tools, speak_cb)
        if any(k in t for k in ["lock my laptop", "lock screen", "laptop lock"]):
            return self._run_tool("lock_laptop", "", tools, speak_cb)
        if any(k in t for k in ["on my screen", "look at my screen", "screen par kya"]):
            return self._run_tool("analyze_screen", clean, tools, speak_cb)
        if "whatsapp" in t and ("open" in t or "kholo" in t or t == "whatsapp"):
            return self._run_tool("open_app", "whatsapp", tools, speak_cb)
        if t.startswith("open folder "):
            return self._run_tool("open_folder", clean[12:].strip(), tools, speak_cb)
        if t.startswith("open "):
            return self._run_tool("open_app", t[5:].strip(), tools, speak_cb)
        if t.endswith(" kholo"):
            return self._run_tool("open_app", t[:-6].strip(), tools, speak_cb)
        if t.startswith("close "):
            return self._run_tool("close_app", t[6:].strip(), tools, speak_cb)
        if t.startswith("search youtube for "):
            return self._run_tool("open_youtube", clean[19:].strip(), tools, speak_cb)
        if "youtube" in t and ("play" in t or "search" in t or "chalao" in t):
            q = re.sub(r"\b(youtube|play|search|chalao|on|for)\b", "", t).strip()
            return self._run_tool("open_youtube", q or "trending music", tools, speak_cb)
        if t.startswith("search "):
            return self._run_tool("search_web", clean[7:].strip(), tools, speak_cb)
        if t.startswith("find file ") or t.startswith("search file "):
            return self._run_tool("search_files", clean.split("file ", 1)[1].strip(), tools, speak_cb)
        if t.startswith("read file "):
            return self._run_tool("read_document", clean[10:].strip(), tools, speak_cb)
        if t.startswith("organize "):
            return self._run_tool("organize_folder", clean[9:].strip(), tools, speak_cb)
        if t.startswith("run script "):
            return self._run_tool("run_python_script", clean[11:].strip(), tools, speak_cb)
        return None

    def _ask_gemini(self, text: str) -> dict | None:
        if not config.GEMINI_API_KEY:
            return None
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
        facts = self.memory.get_facts_summary()
        sys_txt = SYSTEM_PROMPT + ("\n" + facts if facts else "")
        contents = self.memory.get_gemini_history() + [{"role": "user", "parts": [{"text": text}]}]
        resp = requests.post(url, json={"system_instruction": {"parts": [{"text": sys_txt}]}, "contents": contents, "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6}}, timeout=20)
        resp.raise_for_status()
        return self._parse_json(resp.json()["candidates"][0]["content"]["parts"][0]["text"])

    def _ask_ollama(self, text: str) -> dict:
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}] + self.memory.get_ollama_history() + [{"role": "user", "content": text}]
        resp = requests.post(config.OLLAMA_URL, json={"model": config.CHAT_MODEL, "messages": msgs, "format": "json", "stream": False}, timeout=15)
        resp.raise_for_status()
        return self._parse_json(resp.json()["message"]["content"])

    def process(self, user_text: str, tools: dict, speak_cb=None) -> str:
        clean = self.strip_wake(user_text)
        self.memory.add_command(user_text)
        self.memory.add_turn("user", user_text)
        quick = self._quick_match(clean, tools, speak_cb)
        if quick is not None:
            self.memory.add_turn("model", quick)
            return quick
        data = None
        try:
            data = self._ask_gemini(clean)
        except Exception as e:
            print("Gemini fallback:", e)
        if data is None:
            try:
                data = self._ask_ollama(clean)
            except Exception:
                reply = "I heard you! Add a free GEMINI_API_KEY in .env or start Ollama for full AI chat."
                self.memory.add_turn("model", reply)
                return reply
        tool, arg, reply = data.get("tool", "none"), data.get("arg", ""), data.get("reply", "Done.")
        if tool in tools:
            out = self._run_tool(tool, arg, tools, speak_cb)
            final = out if tool in CONFIRM_REQUIRED else (reply or out)
        else:
            final = reply
        self.memory.add_turn("model", final)
        return final
''',

    "wake_word.py": r'''import json
import math
import os
import queue
import struct
import time
import sounddevice as sd
import config

try:
    from vosk import KaldiRecognizer, Model
except ImportError:
    Model = None

class WakeDetector:
    def __init__(self):
        self.vosk_model = None
        if Model:
            for c in ["model", "model/vosk-model-small-en-us-0.15"]:
                if os.path.exists(os.path.join(c, "am")):
                    self.vosk_model = Model(c)
                    break

    @staticmethod
    def _rms(raw: bytes) -> float:
        samples = struct.unpack(f"{len(raw) // 2}h", raw)
        return math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))

    def wait_for_activation(self, voice, stop_event, ptt_event, level_cb=None) -> str:
        clap_times, last_clap = [], 0.0
        while not stop_event.is_set():
            if ptt_event.is_set():
                ptt_event.clear()
                return "ptt"
            settings = config.load_settings()
            if settings.get("privacy_mute", False):
                time.sleep(0.25)
                continue
            if self.vosk_model and settings.get("wake_word_enabled", True):
                q = queue.Queue()
                rec = KaldiRecognizer(self.vosk_model, 16000)
                with sd.RawInputStream(samplerate=16000, blocksize=3200, dtype="int16", channels=1, callback=lambda i, f, t, s: q.put(bytes(i))):
                    while not stop_event.is_set():
                        if ptt_event.is_set():
                            ptt_event.clear()
                            return "ptt"
                        settings = config.load_settings()
                        if settings.get("privacy_mute", False):
                            break
                        try:
                            data = q.get(timeout=0.3)
                        except queue.Empty:
                            continue
                        rms = self._rms(data)
                        if level_cb:
                            level_cb(min(1.0, rms / 4000.0))
                        if settings.get("clap_enabled", False) and rms > 6800:
                            now = time.time()
                            if now - last_clap > 0.14:
                                clap_times = [t for t in clap_times + [now] if now - t <= 0.9]
                                last_clap = now
                                if len(clap_times) >= 2:
                                    return "clap"
                        txt = (json.loads(rec.Result()).get("text", "") if rec.AcceptWaveform(data) else json.loads(rec.PartialResult()).get("partial", "")).lower()
                        if any(w in txt for w in config.WAKE_WORDS):
                            return "wake"
            else:
                if settings.get("clap_enabled", False):
                    with sd.RawInputStream(samplerate=16000, blocksize=1600, dtype="int16", channels=1) as stream:
                        for _ in range(15):
                            if stop_event.is_set() or ptt_event.is_set():
                                break
                            raw, _ = stream.read(1600)
                            rms = self._rms(bytes(raw))
                            if level_cb:
                                level_cb(min(1.0, rms / 4000.0))
                            if rms > 6800:
                                now = time.time()
                                if now - last_clap > 0.14:
                                    clap_times = [t for t in clap_times + [now] if now - t <= 0.9]
                                    last_clap = now
                                    if len(clap_times) >= 2:
                                        return "clap"
                if ptt_event.is_set():
                    ptt_event.clear()
                    return "ptt"
                if settings.get("wake_word_enabled", True):
                    heard = voice.record_phrase(stop_event, max_sec=3.2, silence_sec=0.6, ptt_event=ptt_event).lower()
                    if any(w in heard for w in config.WAKE_WORDS):
                        return "wake"
                else:
                    time.sleep(0.2)
        return ""
''',

    "voice_engine.py": r'''import asyncio
import math
import os
import struct
import tempfile
import threading
import time
import edge_tts
import pygame
import pyttsx3
import sounddevice as sd
import speech_recognition as sr
import config

class VoiceEngine:
    def __init__(self, level_cb=None):
        pygame.mixer.init(frequency=24000)
        self.recognizer = sr.Recognizer()
        self.level_cb = level_cb
        self.speak_lock = threading.Lock()
        self.interrupt_event = threading.Event()
        self.offline_tts = pyttsx3.init()
        for v in self.offline_tts.getProperty("voices"):
            if any(k in v.name.lower() for k in ["female", "zira", "hazel", "eva", "samantha"]):
                self.offline_tts.setProperty("voice", v.id)
                break
        self.offline_tts.setProperty("rate", 175)

    @staticmethod
    def _rms(raw: bytes) -> float:
        samples = struct.unpack(f"{len(raw) // 2}h", raw)
        return math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))

    def stop_speaking(self):
        self.interrupt_event.set()
        try:
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
        except Exception:
            pass

    def record_phrase(self, stop_event, max_sec=7.0, silence_sec=0.9, threshold=450, ptt_event=None) -> str:
        frames, started, silent_chunks = [], False, 0
        with sd.RawInputStream(samplerate=16000, blocksize=1600, dtype="int16", channels=1) as stream:
            for _ in range(int(max_sec / 0.1)):
                if stop_event.is_set() or (ptt_event and ptt_event.is_set()) or config.load_settings().get("privacy_mute", False):
                    break
                data, _ = stream.read(1600)
                raw = bytes(data)
                rms = self._rms(raw)
                if self.level_cb:
                    self.level_cb(min(1.0, rms / 4000.0))
                if rms > threshold:
                    started, silent_chunks = True, 0
                    frames.append(raw)
                elif started:
                    frames.append(raw)
                    silent_chunks += 1
                    if silent_chunks >= int(silence_sec / 0.1):
                        break
        if self.level_cb:
            self.level_cb(0.0)
        if not frames:
            return ""
        try:
            return self.recognizer.recognize_google(sr.AudioData(b"".join(frames), 16000, 2), language="en-IN")
        except Exception:
            return ""

    async def _speak_edge(self, text: str, voice_name: str):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            tmp = f.name
        try:
            await edge_tts.Communicate(text, voice_name, rate="+0%", pitch="+2Hz").save(tmp)
            if self.interrupt_event.is_set():
                return
            pygame.mixer.music.load(tmp)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                if self.interrupt_event.is_set():
                    pygame.mixer.music.stop()
                    break
                if self.level_cb:
                    self.level_cb(0.55)
                time.sleep(0.05)
            pygame.mixer.music.unload()
            if self.level_cb:
                self.level_cb(0.0)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def speak(self, text: str):
        if not text:
            return
        s = config.load_settings()
        voice_name = s.get("voice_hi", config.VOICE_HI) if any("\u0900" <= c <= "\u097F" for c in text) else s.get("voice_en", config.VOICE_EN)
        self.interrupt_event.clear()
        with self.speak_lock:
            try:
                asyncio.run(self._speak_edge(text, voice_name))
            except Exception as e:
                print("Neural TTS fallback:", e)
                self.offline_tts.say(text)
                self.offline_tts.runAndWait()
''',

    "dashboard.html": r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>A.A.N.A Neural Command Center</title>
<style>
  * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, sans-serif; }
  body { margin: 0; min-height: 100vh; color: #e2f1ff; background: radial-gradient(circle at 20% 10%, #101b3d, #050814 70%); padding: 18px; }
  .grid { max-width: 1280px; margin: auto; display: grid; gap: 16px; grid-template-columns: 340px 1fr 300px; }
  @media (max-width: 1050px) { .grid { grid-template-columns: 1fr; } }
  .panel { background: rgba(12, 20, 46, 0.62); backdrop-filter: blur(16px); border: 1px solid rgba(0, 229, 255, 0.22); border-radius: 18px; padding: 16px; }
  .title { font-size: 13px; letter-spacing: 2px; text-transform: uppercase; color: #6ae4ff; margin: 0 0 12px; }
  .core-box { display: flex; flex-direction: column; align-items: center; text-align: center; }
  #waveCanvas { width: 100%; height: 64px; margin-top: 8px; border-radius: 10px; background: rgba(0,0,0,0.28); }
  .status-pill { margin-top: 6px; padding: 6px 14px; border-radius: 999px; font-size: 12px; font-weight: 700; background: rgba(0, 229, 255, 0.14); border: 1px solid rgba(0, 229, 255, 0.4); color: #8ff4ff; }
  .stat-row { margin: 10px 0; font-size: 13px; }
  .bar { height: 7px; border-radius: 99px; background: rgba(255,255,255,0.09); overflow: hidden; margin-top: 4px; }
  .fill { height: 100%; width: 0%; background: linear-gradient(90deg, #00f5d4, #3b82f6, #a855f7); transition: width 0.3s; }
  .chat { display: flex; flex-direction: column; height: 590px; }
  .messages { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; padding-right: 6px; }
  .msg { max-width: 82%; padding: 10px 14px; border-radius: 14px; font-size: 14px; line-height: 1.45; }
  .msg.you { align-self: flex-end; background: linear-gradient(135deg, #2563eb, #6d28d9); }
  .msg.aana { align-self: flex-start; background: rgba(255,255,255,0.08); border: 1px solid rgba(0,229,255,0.2); }
  .input-row { display: flex; gap: 8px; margin-top: 12px; }
  input[type=text], select { width: 100%; padding: 11px 12px; border-radius: 12px; border: 1px solid rgba(0,229,255,0.28); background: rgba(4, 9, 24, 0.7); color: #fff; outline: none; }
  button { background: linear-gradient(135deg, rgba(0, 212, 255, 0.22), rgba(147, 51, 234, 0.25)); color: #e9f7ff; border: 1px solid rgba(0, 229, 255, 0.38); padding: 10px 14px; border-radius: 12px; cursor: pointer; font-weight: 600; }
  .quick-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 12px; width: 100%; }
  .toggle-row { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; font-size: 13px; border-bottom: 1px solid rgba(255,255,255,0.06); }
  .confirm-banner { display: none; margin-bottom: 12px; padding: 12px; border-radius: 12px; background: rgba(245, 158, 11, 0.16); border: 1px solid #f59e0b; }
  .hist-list { max-height: 120px; overflow-y: auto; font-size: 12px; color: #9ec5ff; }
</style>
</head>
<body>
<div class="grid">
  <div class="panel core-box">
    <h3 class="title">A.A.N.A Neural Core</h3>
    <canvas id="coreCanvas" width="260" height="260"></canvas>
    <div id="statusBadge" class="status-pill">CONNECTING...</div>
    <canvas id="waveCanvas" width="290" height="64"></canvas>
    <div class="quick-grid">
      <button onclick="triggerPTT()">Push-to-Talk</button>
      <button onclick="stopSpeech()">Interrupt</button>
      <button onclick="sendCmd('open notepad')">Notepad</button>
      <button onclick="sendCmd('open chrome')">Chrome</button>
      <button onclick="sendCmd('take a screenshot')">Screenshot</button>
      <button onclick="sendCmd('check battery')">System Info</button>
    </div>
  </div>
  <div class="panel chat">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
      <h3 class="title" style="margin:0;">Holographic Command Console</h3>
      <span id="clockText" style="font-size:12px; color:#8ff4ff;"></span>
    </div>
    <div id="confirmBanner" class="confirm-banner">
      <div id="confirmMsg" style="font-size:13px; margin-bottom:8px;"></div>
      <button onclick="resolveConfirm(true)">Approve</button>
      <button onclick="resolveConfirm(false)" style="margin-left:8px;">Cancel</button>
    </div>
    <div id="messages" class="messages"></div>
    <div class="input-row">
      <input id="cmdInput" type="text" placeholder="Type command or ask Gemini (English / Hindi / Hinglish)..." onkeydown="if(event.key==='Enter') sendInput()" />
      <button onclick="sendInput()">Send</button>
    </div>
  </div>
  <div class="panel">
    <h3 class="title">System Telemetry</h3>
    <div class="stat-row">Connection: <strong id="netVal">--</strong></div>
    <div class="stat-row">CPU: <span id="cpuVal">0%</span><div class="bar"><div id="cpuBar" class="fill"></div></div></div>
    <div class="stat-row">RAM: <span id="ramVal">0%</span><div class="bar"><div id="ramBar" class="fill"></div></div></div>
    <div class="stat-row">Battery: <span id="batVal">--</span></div>
    <h3 class="title" style="margin-top:18px;">Settings</h3>
    <div class="toggle-row"><span>"Hey A.A.N.A" Wake Word</span><input type="checkbox" id="sWake" onchange="saveSet()" /></div>
    <div class="toggle-row"><span>Double-Clap Activation</span><input type="checkbox" id="sClap" onchange="saveSet()" /></div>
    <div class="toggle-row"><span>Continuous Listening</span><input type="checkbox" id="sCont" onchange="saveSet()" /></div>
    <div class="toggle-row"><span>Privacy Mic Mute</span><input type="checkbox" id="sMute" onchange="saveSet()" /></div>
    <div style="margin-top:10px;">
      <select id="sVoice" onchange="saveSet()">
        <option value="en-US-AvaNeural">Ava (Sweet US Female)</option>
        <option value="en-US-AriaNeural">Aria (Warm Female)</option>
        <option value="en-IN-NeerjaNeural">Neerja (Indian English)</option>
        <option value="en-GB-SoniaNeural">Sonia (British Female)</option>
      </select>
    </div>
    <h3 class="title" style="margin-top:18px;">Command History</h3>
    <div id="cmdHist" class="hist-list"></div>
  </div>
</div>
<script>
const API = "http://127.0.0.1:8080";
let curState = "idle", audioLvl = 0.0, angle = 0, settingsLoaded = false;
const c = document.getElementById('coreCanvas'), ctx = c.getContext('2d');
const pts = Array.from({length: 44}, (_, i) => {
  const phi = Math.acos(1 - 2 * (i + 0.5) / 44), theta = Math.PI * (1 + Math.sqrt(5)) * i;
  return { x: Math.sin(phi)*Math.cos(theta), y: Math.sin(phi)*Math.sin(theta), z: Math.cos(phi) };
});
const particles = Array.from({length: 28}, () => ({ a: Math.random()*Math.PI*2, r: 78 + Math.random()*42, s: 0.006 + Math.random()*0.015 }));
const wc = document.getElementById('waveCanvas'), wctx = wc.getContext('2d');

function drawCore() {
  ctx.clearRect(0, 0, 260, 260);
  const cx = 130, cy = 130, colors = { idle: '#38bdf8', listening: '#00f5d4', thinking: '#a855f7', speaking: '#ec4899' };
  const col = colors[curState] || '#38bdf8';
  angle += curState === 'idle' ? 0.012 : 0.032;
  [82, 98, 114].forEach((r, idx) => {
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(angle * (idx % 2 === 0 ? 1 : -1.3) + idx);
    ctx.strokeStyle = idx === 1 ? '#a855f7' : col; ctx.globalAlpha = 0.45; ctx.lineWidth = 1.6;
    ctx.setLineDash([18, 10, 5, 10]); ctx.beginPath(); ctx.arc(0, 0, r + audioLvl * 8, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
  });
  particles.forEach(p => { p.a += p.s; ctx.fillStyle = col; ctx.globalAlpha = 0.7; ctx.beginPath(); ctx.arc(cx + Math.cos(p.a)*p.r, cy + Math.sin(p.a)*p.r, 1.8, 0, Math.PI*2); ctx.fill(); });
  const radius = 52 + audioLvl * 14;
  const proj = pts.map(p => {
    const x1 = p.x * Math.cos(angle) - p.z * Math.sin(angle), z1 = p.x * Math.sin(angle) + p.z * Math.cos(angle);
    const y2 = p.y * Math.cos(angle*0.6) - z1 * Math.sin(angle*0.6), z2 = p.y * Math.sin(angle*0.6) + z1 * Math.cos(angle*0.6);
    return { x: cx + x1 * radius, y: cy + y2 * radius, z: z2 };
  });
  ctx.strokeStyle = col;
  for (let i = 0; i < proj.length; i++) for (let j = i + 1; j < proj.length; j++) {
    const dx = proj[i].x - proj[j].x, dy = proj[i].y - proj[j].y;
    if (dx*dx + dy*dy < 900) { ctx.globalAlpha = 0.28; ctx.beginPath(); ctx.moveTo(proj[i].x, proj[i].y); ctx.lineTo(proj[j].x, proj[j].y); ctx.stroke(); }
  }
  proj.forEach(p => { ctx.globalAlpha = 0.4 + (p.z + 1) * 0.3; ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(p.x, p.y, 2.2, 0, Math.PI*2); ctx.fill(); });
  wctx.clearRect(0, 0, 290, 64);
  for (let i = 0; i < 32; i++) {
    const h = 6 + Math.abs(Math.sin(angle * 4 + i * 0.45)) * (8 + audioLvl * 46);
    wctx.fillStyle = curState === 'speaking' ? '#ec4899' : '#00f5d4';
    wctx.fillRect(i * 9 + 3, (64 - h) / 2, 5, h);
  }
  requestAnimationFrame(drawCore);
}
drawCore();

async function refresh() {
  try {
    const d = await (await fetch(API + '/api/status')).json();
    curState = d.state; audioLvl = d.audio_level || 0;
    document.getElementById('statusBadge').textContent = d.status.toUpperCase();
    document.getElementById('clockText').textContent = `${d.metrics.date} | ${d.metrics.time}`;
    document.getElementById('netVal').textContent = d.metrics.online ? 'ONLINE' : 'OFFLINE';
    document.getElementById('cpuVal').textContent = d.metrics.cpu + '%'; document.getElementById('cpuBar').style.width = d.metrics.cpu + '%';
    document.getElementById('ramVal').textContent = d.metrics.ram + '%'; document.getElementById('ramBar').style.width = d.metrics.ram + '%';
    document.getElementById('batVal').textContent = d.metrics.battery !== null ? d.metrics.battery + '%' : 'AC Power';
    document.getElementById('confirmBanner').style.display = d.pending_confirm ? 'block' : 'none';
    if (d.pending_confirm) document.getElementById('confirmMsg').textContent = 'Confirm action: ' + d.pending_confirm;
    if (!settingsLoaded && d.settings) {
      document.getElementById('sWake').checked = d.settings.wake_word_enabled;
      document.getElementById('sClap').checked = d.settings.clap_enabled;
      document.getElementById('sCont').checked = d.settings.continuous_listening;
      document.getElementById('sMute').checked = d.settings.privacy_mute;
      document.getElementById('sVoice').value = d.settings.voice_en;
      settingsLoaded = true;
    }
    const box = document.getElementById('messages');
    const html = d.history.map(m => `<div class="msg ${m.sender}">${m.text}</div>`).join('');
    if (box.innerHTML !== html) { box.innerHTML = html; box.scrollTop = box.scrollHeight; }
    document.getElementById('cmdHist').innerHTML = (d.commands || []).slice(-8).reverse().map(c => `<div>[${c.ts}] ${c.cmd}</div>`).join('');
  } catch (e) {}
}
function sendCmd(text) { if (text.trim()) fetch(API + '/api/command', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({text}) }); }
function sendInput() { const i = document.getElementById('cmdInput'); const v = i.value; i.value = ''; sendCmd(v); }
function triggerPTT() { fetch(API + '/api/ptt', { method: 'POST' }); }
function stopSpeech() { fetch(API + '/api/interrupt', { method: 'POST' }); }
function resolveConfirm(approved) { fetch(API + '/api/confirm', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({approved}) }); }
function saveSet() {
  fetch(API + '/api/settings', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({
    wake_word_enabled: document.getElementById('sWake').checked, clap_enabled: document.getElementById('sClap').checked,
    continuous_listening: document.getElementById('sCont').checked, privacy_mute: document.getElementById('sMute').checked,
    voice_en: document.getElementById('sVoice').value
  })});
}
setInterval(refresh, 300); refresh();
</script>
</body>
</html>
''',

    "aana.py": r'''import json
import math
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QApplication, QMenu, QWidget
import config
from ai_engine import AIEngine
from automation import TOOLS
from memory import MemoryManager
from monitor import get_metrics
from permissions import PermissionManager
from voice_engine import VoiceEngine
from wake_word import WakeDetector

STATE_LOCK = threading.Lock()
APP_STATE = {"state": "idle", "status": "Say 'Hey A.A.N.A'...", "audio_level": 0.0}
CHAT_HISTORY = []

def add_chat(sender: str, text: str):
    with STATE_LOCK:
        CHAT_HISTORY.append({"sender": sender, "text": text})
        if len(CHAT_HISTORY) > 40:
            CHAT_HISTORY.pop(0)

def set_app_state(bridge, state: str, status: str):
    with STATE_LOCK:
        APP_STATE["state"] = state
        APP_STATE["status"] = status
    if bridge:
        bridge.state_changed.emit(state, status)

def make_web_handler(voice, ai, memory, permissions, bridge, ptt_event):
    class DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args): pass
        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        def do_OPTIONS(self):
            self.send_response(204); self._cors(); self.end_headers()
        def do_GET(self):
            if self.path == "/api/status":
                with STATE_LOCK:
                    payload = {"state": APP_STATE["state"], "status": APP_STATE["status"], "audio_level": APP_STATE["audio_level"], "metrics": get_metrics(True), "history": list(CHAT_HISTORY), "commands": memory.data["commands"], "settings": config.load_settings(), "pending_confirm": permissions.get_pending_description()}
                self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(json.dumps(payload).encode("utf-8"))
            else:
                html_file = Path(__file__).with_name("dashboard.html")
                html = html_file.read_bytes() if html_file.exists() else b"<h1>dashboard.html not found</h1>"
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(html)
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            if self.path == "/api/command":
                cmd = body.get("text", "").strip()
                if cmd:
                    voice.stop_speaking(); add_chat("you", cmd); set_app_state(bridge, "thinking", cmd[:22])
                    def run_cmd():
                        reply = ai.process(cmd, TOOLS, speak_cb=voice.speak)
                        add_chat("aana", reply); set_app_state(bridge, "speaking", "Speaking...")
                        voice.speak(reply); set_app_state(bridge, "idle", "Say 'Hey A.A.N.A'...")
                    threading.Thread(target=run_cmd, daemon=True).start()
            elif self.path == "/api/ptt":
                voice.stop_speaking(); ptt_event.set()
            elif self.path == "/api/interrupt":
                voice.stop_speaking(); set_app_state(bridge, "idle", "Interrupted")
            elif self.path == "/api/confirm":
                permissions.resolve_pending(bool(body.get("approved", False)))
            elif self.path == "/api/settings":
                config.save_settings(body)
            self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b'{"ok":true}')
    return DashboardHandler

class StateBridge(QObject):
    state_changed = pyqtSignal(str, str)
    level_changed = pyqtSignal(float)

class AnimatedOrb(QWidget):
    COLORS = {"idle": QColor(56, 189, 248), "listening": QColor(0, 245, 212), "thinking": QColor(168, 85, 247), "speaking": QColor(236, 72, 153)}
    def __init__(self, ptt_event, voice):
        super().__init__()
        self.ptt_event, self.voice, self.state, self.status_text, self.phase, self.audio_level, self.drag_pos = ptt_event, voice, "idle", "Say 'Hey A.A.N.A'...", 0.0, 0.0, None
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(230, 230)
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(16)
    def set_state(self, state: str, text: str = ""):
        self.state = state
        if text: self.status_text = text
    def set_level(self, lvl: float): self.audio_level = lvl
    def _tick(self):
        self.phase += {"idle": 0.04, "listening": 0.11, "thinking": 0.17, "speaking": 0.22}.get(self.state, 0.04)
        self.update()
    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2 - 14
        pulse = math.sin(self.phase) * (8 if self.state != "idle" else 4) + (self.audio_level * 18)
        base = self.COLORS.get(self.state, self.COLORS["idle"])
        outer_r = 66 + pulse
        grad = QRadialGradient(cx, cy, outer_r)
        c1, c2 = QColor(base), QColor(base); c1.setAlpha(185); c2.setAlpha(0)
        grad.setColorAt(0.0, QColor(255, 255, 255, 235)); grad.setColorAt(0.42, c1); grad.setColorAt(1.0, c2)
        p.setBrush(grad); p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(cx - outer_r), int(cy - outer_r), int(outer_r * 2), int(outer_r * 2))
        ring_r = 45 + pulse * 0.4; rc = QColor(base); rc.setAlpha(140)
        p.setPen(QPen(rc, 1.5)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(cx - ring_r), int(cy - ring_r), int(ring_r * 2), int(ring_r * 2))
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(255, 255, 255, 225))
        for i in range(3):
            a = self.phase * 1.4 + i * 2.094
            p.drawEllipse(int(cx + math.cos(a) * ring_r - 3), int(cy + math.sin(a) * ring_r - 3), 6, 6)
        core_r = 22 + pulse * 0.3; p.setBrush(QColor(255, 255, 255, 230))
        p.drawEllipse(int(cx - core_r), int(cy - core_r), int(core_r * 2), int(core_r * 2))
        p.setPen(QColor(255, 255, 255, 235)); p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.drawText(0, self.height() - 32, self.width(), 24, Qt.AlignmentFlag.AlignCenter, self.status_text)
    def mouseDoubleClickEvent(self, event): webbrowser.open(f"http://127.0.0.1:{config.WEB_PORT}")
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif event.button() == Qt.MouseButton.RightButton:
            m = QMenu(self)
            a1 = QAction("Push-to-Talk Now", self); a1.triggered.connect(lambda: (self.voice.stop_speaking(), self.ptt_event.set()))
            a2 = QAction("Open Neural Dashboard", self); a2.triggered.connect(lambda: webbrowser.open(f"http://127.0.0.1:{config.WEB_PORT}"))
            a3 = QAction("Exit A.A.N.A", self); a3.triggered.connect(QApplication.instance().quit)
            m.addAction(a1); m.addAction(a2); m.addAction(a3); m.exec(event.globalPosition().toPoint())
    def mouseMoveEvent(self, event):
        if self.drag_pos and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)

def assistant_loop(voice, wake, ai, permissions, bridge, stop_event, ptt_event):
    greeting = "Hello! All systems are online."
    add_chat("aana", greeting); set_app_state(bridge, "speaking", "A.A.N.A Online"); voice.speak(greeting)
    while not stop_event.is_set():
        set_app_state(bridge, "idle", "Say 'Hey A.A.N.A'...")
        if not wake.wait_for_activation(voice, stop_event, ptt_event, level_cb=voice.level_cb) or stop_event.is_set():
            break
        set_app_state(bridge, "listening", "Listening..."); voice.speak("Yes?")
        while not stop_event.is_set():
            cmd = voice.record_phrase(stop_event, max_sec=7.0, silence_sec=0.9, ptt_event=ptt_event)
            if not cmd:
                break
            if permissions.get_pending_description():
                low = cmd.lower()
                if any(w in low for w in ["yes", "confirm", "approve", "haan"]): permissions.resolve_pending(True); break
                if any(w in low for w in ["no", "cancel", "nahi"]): permissions.resolve_pending(False); break
            add_chat("you", cmd)
            if any(w in cmd.lower() for w in ["sleep", "goodbye", "that's all", "stop listening"]):
                reply = "Standing by. Call me anytime."
                add_chat("aana", reply); set_app_state(bridge, "speaking", "Standing by"); voice.speak(reply); break
            set_app_state(bridge, "thinking", cmd[:22])
            reply = ai.process(cmd, TOOLS, speak_cb=voice.speak)
            add_chat("aana", reply); set_app_state(bridge, "speaking", "Speaking..."); voice.speak(reply)
            if not config.load_settings().get("continuous_listening", True):
                break
            set_app_state(bridge, "listening", "Anything else?")

def main():
    app = QApplication(sys.argv)
    bridge, stop_event, ptt_event = StateBridge(), threading.Event(), threading.Event()
    def on_level(lvl):
        with STATE_LOCK: APP_STATE["audio_level"] = lvl
        bridge.level_changed.emit(lvl)
    memory, permissions = MemoryManager(), PermissionManager()
    ai, voice, wake = AIEngine(memory, permissions), VoiceEngine(level_cb=on_level), WakeDetector()
    orb = AnimatedOrb(ptt_event, voice)
    scr = app.primaryScreen().availableGeometry()
    orb.move(scr.width() - orb.width() - 30, scr.height() - orb.height() - 30); orb.show()
    bridge.state_changed.connect(orb.set_state); bridge.level_changed.connect(orb.set_level)
    server = ThreadingHTTPServer(("127.0.0.1", config.WEB_PORT), make_web_handler(voice, ai, memory, permissions, bridge, ptt_event))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"A.A.N.A Neural Dashboard: http://127.0.0.1:{config.WEB_PORT}")
    threading.Thread(target=assistant_loop, args=(voice, wake, ai, permissions, bridge, stop_event, ptt_event), daemon=True).start()
    code = app.exec(); stop_event.set(); server.shutdown(); sys.exit(code)

if __name__ == "__main__":
    main()
''',

    "test_aana.py": r'''import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import automation
from ai_engine import AIEngine
from memory import MemoryManager
from monitor import get_metrics
from permissions import PermissionManager, is_safe_path

class TestAANAUpgrade(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.gettempdir()) / "test_aana_mem.json"
        if tmp.exists():
            tmp.unlink()
        self.ai = AIEngine(MemoryManager(path=tmp), PermissionManager())

    def test_existing_open_notepad(self):
        calls = []
        tools = {"open_app": lambda a: (calls.append(a), f"Opening {a.capitalize()}.")[1]}
        self.assertEqual(self.ai.process("A.A.N.A, open Notepad", tools), "Opening Notepad.")
        self.assertEqual(calls, ["notepad"])

    def test_personality(self):
        self.assertEqual(self.ai.process("Hey A.A.N.A", {}), "Hello! All systems are online.")
        self.assertIn("manage applications", self.ai.process("What can you do?", {}))

    def test_safety_and_metrics(self):
        self.assertFalse(is_safe_path(Path("C:/Windows/System32/cmd.exe")))
        self.assertIn("not in the approved", automation.open_app("evil_unknown_tool"))
        self.assertIn("cpu", get_metrics(False))

    @patch.object(AIEngine, "_ask_gemini")
    def test_gemini_mock(self, mock_g):
        mock_g.return_value = {"tool": "none", "arg": "", "reply": "All systems ready."}
        self.assertEqual(self.ai.process("Explain recursion", {}), "All systems ready.")

if __name__ == "__main__":
    unittest.main()
'''
}

for name, content in FILES.items():
    (BASE / name).write_text(content, encoding="utf-8")
    print(f"Created: {name}")

print("\nRunning verification tests...")
res = subprocess.run([sys.executable, str(BASE / "test_aana.py")])
if res.returncode == 0:
    print("\nALL DONE! Ab:")
    print("1. AANA chalane ke liye: py aana.py")
    print("2. GitHub par dalne ke liye: push_github.bat par double-click karo!")
'''

---

### Step 2: Run Karo (1 Command)
CMD mein (`C:\Users\hp\Desktop\A.A.N.A>`) bas yeh chalao:
```bash
py setup_all.py