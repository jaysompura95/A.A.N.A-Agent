import asyncio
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
