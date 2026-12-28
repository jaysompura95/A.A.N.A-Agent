import base64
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
