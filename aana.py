import asyncio
import base64
import ctypes
import io
import json
import math
import os
import platform
import queue
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

import edge_tts
import psutil
import pyautogui
import pygame
import pyttsx3
import requests
import sounddevice as sd
import speech_recognition as sr
from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import QApplication, QMenu, QWidget

# Optional low-CPU offline wake word (works even without it!)
try:
    from vosk import KaldiRecognizer, Model
except ImportError:
    Model = None

# ---------------- CONFIG ----------------
WAKE_WORDS = {"aana", "ana", "anna", "hey aana", "ok aana"}
FEMALE_VOICE = "en-IN-NeerjaNeural"  # Indian Female. Or use "en-US-AvaNeural"
OLLAMA_URL = "http://localhost:11434/api/chat"
CHAT_MODEL = "llama3.2"
VISION_MODEL = "moondream"
SYSTEM = platform.system()


# ---------------- LAPTOP ACTIONS ----------------
def open_app(app_name: str) -> str:
    app = app_name.lower().strip()
    apps_win = {
        "chrome": "start chrome",
        "notepad": "notepad",
        "calculator": "calc",
        "vscode": "code",
        "explorer": "explorer",
        "terminal": "wt",
        "spotify": "start spotify:",
        "whatsapp": "start whatsapp:",
    }
    try:
        if SYSTEM == "Windows":
            subprocess.Popen(apps_win.get(app, f"start {app}"), shell=True)
        elif SYSTEM == "Darwin":
            subprocess.Popen(["open", "-a", app_name])
        else:
            subprocess.Popen([app])
        return f"Opening {app_name}."
    except Exception as e:
        return f"I couldn't open {app_name}: {e}"


def search_web(query: str) -> str:
    webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote(query)}")
    return f"Searching Google for {query}."


def open_youtube(query: str) -> str:
    webbrowser.open(f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}")
    return f"Opening YouTube for {query}."


def get_system_status(_: str = "") -> str:
    cpu = psutil.cpu_percent(interval=0.3)
    ram = psutil.virtual_memory().percent
    bat = psutil.sensors_battery()
    bat_str = f"Battery is at {bat.percent} percent." if bat else ""
    return f"CPU is at {cpu} percent, RAM is at {ram} percent. {bat_str}".strip()


def media_control(action: str) -> str:
    keys = {
        "volume_up": "volumeup",
        "volume_down": "volumedown",
        "mute": "volumemute",
        "play_pause": "playpause",
        "next": "nexttrack",
        "prev": "prevtrack",
    }
    if action not in keys:
        return "Unknown media action."
    pyautogui.press(keys[action])
    return f"Done: {action.replace('_', ' ')}."


def find_file(filename: str) -> str:
    home = Path.home()
    target = filename.lower().strip()
    for folder in [home / "Desktop", home / "Documents", home / "Downloads"]:
        if not folder.exists():
            continue
        for p in folder.rglob("*"):
            if target in p.name.lower():
                if SYSTEM == "Windows":
                    os.startfile(p)
                elif SYSTEM == "Darwin":
                    subprocess.Popen(["open", str(p)])
                else:
                    subprocess.Popen(["xdg-open", str(p)])
                return f"Found and opened {p.name}."
    return f"I couldn't find any file named {filename}."


def analyze_screen(question: str) -> str:
    try:
        img = pyautogui.screenshot()
        img.thumbnail((1280, 720))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": VISION_MODEL,
                "messages": [{"role": "user", "content": question or "Describe what is on my screen briefly.", "images": [b64]}],
                "stream": False,
            },
            timeout=25,
        )
        return resp.json()["message"]["content"].strip()
    except Exception:
        return "Screen vision requires Ollama with the moondream model running."


def take_screenshot(_: str = "") -> str:
    path = Path.home() / "Desktop" / "aana_screenshot.png"
    pyautogui.screenshot(path)
    return "Screenshot saved to your Desktop."


def lock_laptop(_: str = "") -> str:
    if SYSTEM == "Windows":
        ctypes.windll.user32.LockWorkStation()
    return "Locking your laptop."


def type_text(text: str) -> str:
    pyautogui.write(text, interval=0.02)
    return "Typed it out."


TOOLS = {
    "open_app": open_app,
    "search_web": search_web,
    "open_youtube": open_youtube,
    "get_system_status": get_system_status,
    "media_control": media_control,
    "find_file": find_file,
    "analyze_screen": analyze_screen,
    "take_screenshot": take_screenshot,
    "lock_laptop": lock_laptop,
    "type_text": type_text,
}


# ---------------- AI BRAIN ----------------
SYSTEM_PROMPT = """
You are AANA, a smart friendly female AI desktop assistant.
Reply ONLY in valid JSON:
{
  "tool": "none | open_app | search_web | open_youtube | get_system_status | media_control | find_file | analyze_screen | take_screenshot | lock_laptop | type_text",
  "arg": "argument string or empty",
  "reply": "Short natural spoken reply (1-2 sentences)"
}
For media_control, arg must be: volume_up, volume_down, mute, play_pause, next, prev.
"""


def process_command(user_text: str) -> str:
    t = user_text.lower().strip()
    if "screenshot" in t:
        return take_screenshot()
    if "battery" in t or "cpu" in t or "system status" in t:
        return get_system_status()
    if "volume up" in t or "increase volume" in t:
        return media_control("volume_up")
    if "volume down" in t or "decrease volume" in t:
        return media_control("volume_down")
    if "mute" in t:
        return media_control("mute")
    if "lock my laptop" in t or "lock screen" in t:
        return lock_laptop()
    if "on my screen" in t or "look at my screen" in t:
        return analyze_screen(user_text)
    if t.startswith("open "):
        return open_app(t[5:].strip())
    if t.startswith("search youtube for "):
        return open_youtube(t[19:].strip())
    if t.startswith("search "):
        return search_web(t[7:].strip())
    if t.startswith("find file "):
        return find_file(t[10:].strip())

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": CHAT_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_text},
                ],
                "format": "json",
                "stream": False,
            },
            timeout=15,
        )
        data = json.loads(resp.json()["message"]["content"])
        tool = data.get("tool", "none")
        arg = data.get("arg", "")
        reply = data.get("reply", "Done.")
        if tool in TOOLS:
            out = TOOLS[tool](arg)
            return reply or out
        return reply
    except Exception:
        return "I heard you! For full AI chat, start Ollama, or say commands like open Chrome, search Google, or check battery."


# ---------------- VOICE ENGINE (NO PYAUDIO NEEDED) ----------------
class VoiceEngine:
    def __init__(self, level_cb=None):
        pygame.mixer.init()
        self.recognizer = sr.Recognizer()
        self.level_cb = level_cb

        # Auto-detect Vosk model if present
        self.vosk_model = None
        if Model:
            for candidate in ["model", "model/vosk-model-small-en-us-0.15"]:
                if os.path.exists(os.path.join(candidate, "am")):
                    self.vosk_model = Model(candidate)
                    break

        self.offline_tts = pyttsx3.init()
        for v in self.offline_tts.getProperty("voices"):
            if any(k in v.name.lower() for k in ["female", "zira", "hazel", "eva", "samantha"]):
                self.offline_tts.setProperty("voice", v.id)
                break
        self.offline_tts.setProperty("rate", 175)

    def _rms(self, data: bytes) -> float:
        samples = struct.unpack(f"{len(data) // 2}h", data)
        return math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))

    def record_phrase(self, stop_event, max_sec=7.0, silence_sec=0.9, threshold=450) -> str:
        """Records speech using sounddevice (no PyAudio required) and transcribes it."""
        frames = []
        started = False
        silent_chunks = 0
        max_chunks = int(max_sec / 0.1)
        silence_limit = int(silence_sec / 0.1)

        with sd.RawInputStream(samplerate=16000, blocksize=1600, dtype="int16", channels=1) as stream:
            for _ in range(max_chunks):
                if stop_event.is_set():
                    return ""
                data, _ = stream.read(1600)
                raw = bytes(data)
                rms = self._rms(raw)
                if self.level_cb:
                    self.level_cb(min(1.0, rms / 4000.0))

                if rms > threshold:
                    started = True
                    silent_chunks = 0
                    frames.append(raw)
                elif started:
                    frames.append(raw)
                    silent_chunks += 1
                    if silent_chunks >= silence_limit:
                        break

        if self.level_cb:
            self.level_cb(0.0)
        if not frames:
            return ""

        audio = sr.AudioData(b"".join(frames), 16000, 2)
        try:
            return self.recognizer.recognize_google(audio)
        except Exception:
            return ""

    def wait_for_wake_word(self, stop_event) -> bool:
        if self.vosk_model:
            q = queue.Queue()

            def cb(indata, frames, time_info, status):
                q.put(bytes(indata))

            rec = KaldiRecognizer(self.vosk_model, 16000)
            with sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16", channels=1, callback=cb):
                while not stop_event.is_set():
                    try:
                        data = q.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    text = (
                        json.loads(rec.Result()).get("text", "")
                        if rec.AcceptWaveform(data)
                        else json.loads(rec.PartialResult()).get("partial", "")
                    ).lower()
                    if any(w in text for w in WAKE_WORDS):
                        return True
            return False

        # Fallback wake-word mode if no Vosk model folder is present
        while not stop_event.is_set():
            heard = self.record_phrase(stop_event, max_sec=3.5, silence_sec=0.6).lower()
            if any(w in heard for w in WAKE_WORDS):
                return True
        return False

    async def _speak_edge(self, text: str):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            tmp = f.name
        try:
            comm = edge_tts.Communicate(text, FEMALE_VOICE, rate="+5%")
            await comm.save(tmp)
            pygame.mixer.music.load(tmp)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.unload()
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def speak(self, text: str):
        if not text:
            return
        try:
            asyncio.run(self._speak_edge(text))
        except Exception:
            self.offline_tts.say(text)
            self.offline_tts.runAndWait()


# ---------------- ANIMATED ORB UI ----------------
class StateBridge(QObject):
    state_changed = pyqtSignal(str, str)
    level_changed = pyqtSignal(float)


class AnimatedOrb(QWidget):
    COLORS = {
        "idle": QColor(90, 140, 255),
        "listening": QColor(0, 230, 180),
        "thinking": QColor(180, 100, 255),
        "speaking": QColor(255, 110, 190),
    }

    def __init__(self):
        super().__init__()
        self.state = "idle"
        self.status_text = "Say 'Aana'..."
        self.phase = 0.0
        self.audio_level = 0.0
        self.drag_pos = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(230, 230)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def set_state(self, state: str, text: str = ""):
        self.state = state
        if text:
            self.status_text = text

    def set_level(self, lvl: float):
        self.audio_level = lvl

    def _tick(self):
        speed = {"idle": 0.04, "listening": 0.11, "thinking": 0.17, "speaking": 0.22}.get(self.state, 0.04)
        self.phase += speed
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2 - 14
        pulse = math.sin(self.phase) * (8 if self.state != "idle" else 4) + (self.audio_level * 18)
        base = self.COLORS.get(self.state, self.COLORS["idle"])

        outer_r = 66 + pulse
        grad = QRadialGradient(cx, cy, outer_r)
        c1 = QColor(base); c1.setAlpha(185)
        c2 = QColor(base); c2.setAlpha(0)
        grad.setColorAt(0.0, QColor(255, 255, 255, 235))
        grad.setColorAt(0.42, c1)
        grad.setColorAt(1.0, c2)
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(int(cx - outer_r), int(cy - outer_r), int(outer_r * 2), int(outer_r * 2))

        ring_r = 45 + pulse * 0.4
        ring_color = QColor(base); ring_color.setAlpha(140)
        painter.setPen(QPen(ring_color, 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(int(cx - ring_r), int(cy - ring_r), int(ring_r * 2), int(ring_r * 2))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 225))
        for i in range(3):
            a = self.phase * 1.4 + i * 2.094
            painter.drawEllipse(int(cx + math.cos(a) * ring_r - 3), int(cy + math.sin(a) * ring_r - 3), 6, 6)

        core_r = 22 + pulse * 0.3
        painter.setBrush(QColor(255, 255, 255, 230))
        painter.drawEllipse(int(cx - core_r), int(cy - core_r), int(core_r * 2), int(core_r * 2))

        painter.setPen(QColor(255, 255, 255, 235))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.drawText(0, self.height() - 32, self.width(), 24, Qt.AlignmentFlag.AlignCenter, self.status_text)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif event.button() == Qt.MouseButton.RightButton:
            menu = QMenu(self)
            quit_act = QAction("Exit AANA", self)
            quit_act.triggered.connect(QApplication.instance().quit)
            menu.addAction(quit_act)
            menu.exec(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self.drag_pos and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)


# ---------------- MAIN LOOP ----------------
def assistant_loop(bridge: StateBridge, stop_event: threading.Event):
    voice = VoiceEngine(level_cb=lambda lvl: bridge.level_changed.emit(lvl))
    bridge.state_changed.emit("speaking", "AANA Online")
    voice.speak("Hello! Aana is online. Just call my name whenever you need me.")

    while not stop_event.is_set():
        bridge.state_changed.emit("idle", "Say 'Aana'...")
        if not voice.wait_for_wake_word(stop_event) or stop_event.is_set():
            break

        bridge.state_changed.emit("listening", "Listening...")
        voice.speak("Yes?")

        while not stop_event.is_set():
            cmd = voice.record_phrase(stop_event, max_sec=7.0, silence_sec=0.9)
            if not cmd:
                break
            if any(w in cmd.lower() for w in ["sleep", "goodbye", "that's all", "stop listening"]):
                bridge.state_changed.emit("speaking", "Standing by")
                voice.speak("Okay, call me anytime.")
                break

            bridge.state_changed.emit("thinking", cmd[:22])
            reply = process_command(cmd)
            bridge.state_changed.emit("speaking", "Speaking...")
            voice.speak(reply)
            bridge.state_changed.emit("listening", "Anything else?")


def main():
    app = QApplication(sys.argv)
    orb = AnimatedOrb()
    scr = app.primaryScreen().availableGeometry()
    orb.move(scr.width() - orb.width() - 30, scr.height() - orb.height() - 30)
    orb.show()

    bridge = StateBridge()
    bridge.state_changed.connect(orb.set_state)
    bridge.level_changed.connect(orb.set_level)

    stop_event = threading.Event()
    threading.Thread(target=assistant_loop, args=(bridge, stop_event), daemon=True).start()

    code = app.exec()
    stop_event.set()
    sys.exit(code)


if __name__ == "__main__":
    main()