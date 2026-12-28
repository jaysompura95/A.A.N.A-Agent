import json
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
