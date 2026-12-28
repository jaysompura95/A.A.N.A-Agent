import json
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
