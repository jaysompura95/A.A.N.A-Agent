import json
import re
import requests
import config
from memory import ConversationMemory

SYSTEM_PROMPT = """
You are A.A.N.A, a professional, warm, intelligent female AI desktop assistant.
You fluently understand and respond in English, Hindi, and Hinglish (matching the user's language naturally).
You also assist with coding, debugging, and problem solving concisely so responses sound great when spoken aloud.

Reply ONLY in valid JSON with this exact schema:
{
  "tool": "none | open_app | search_web | open_youtube | get_system_status | media_control | find_file | analyze_screen | take_screenshot | lock_laptop | type_text",
  "arg": "argument string or empty string",
  "reply": "Clear, natural spoken response (1-3 sentences; for code explanations summarize briefly)"
}
For media_control, arg must be one of: volume_up, volume_down, mute, play_pause, next, prev.
If the user greets you, reply professionally like: "Hello! All systems are online."
If no desktop tool is needed, set "tool" to "none".
"""


class AIEngine:
    def __init__(self, memory: ConversationMemory | None = None):
        self.memory = memory or ConversationMemory()

    @staticmethod
    def _strip_wake_prefix(text: str) -> str:
        cleaned = text.strip()
        pattern = r"^(hey\s+|ok\s+)?(a\.a\.n\.a|aana|ana|anna)[\s,:\-!]*"
        return re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip()

    @staticmethod
    def _parse_json_reply(raw: str) -> dict:
        text = raw.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.DOTALL).strip()
        return json.loads(text)

    def _quick_action(self, text: str, tools: dict) -> str | None:
        t = text.lower().strip()

        # Smart personality greetings/capabilities
        if t in {"", "hello", "hi", "hey"}:
            return "Hello! All systems are online."
        if any(p in t for p in ["what can you do", "kya kar sakti ho", "your capabilities"]):
            return "I can help you manage applications, files, information, coding questions, and everyday computer tasks."

        # Existing working desktop commands preserved verbatim
        if "screenshot" in t:
            return tools["take_screenshot"]("")
        if any(k in t for k in ["battery", "cpu", "system status", "ram"]):
            return tools["get_system_status"]("")
        if any(k in t for k in ["volume up", "increase volume", "volume badhao", "awaaz badhao"]):
            return tools["media_control"]("volume_up")
        if any(k in t for k in ["volume down", "decrease volume", "volume kam", "awaaz kam"]):
            return tools["media_control"]("volume_down")
        if "mute" in t or "chup" in t:
            return tools["media_control"]("mute")
        if any(k in t for k in ["play song", "pause", "gana bajao", "music chalao"]):
            return tools["media_control"]("play_pause")
        if any(k in t for k in ["lock my laptop", "lock screen", "laptop lock"]):
            return tools["lock_laptop"]("")
        if any(k in t for k in ["on my screen", "look at my screen", "screen par kya"]):
            return tools["analyze_screen"](text)
        if "whatsapp" in t and ("open" in t or "kholo" in t or t == "whatsapp"):
            return tools["open_app"]("whatsapp")
        if t.startswith("open "):
            return tools["open_app"](t[5:].strip())
        if t.endswith(" kholo"):
            return tools["open_app"](t[:-6].strip())
        if t.startswith("search youtube for "):
            return tools["open_youtube"](t[19:].strip())
        if "youtube" in t and ("play" in t or "search" in t or "chalao" in t):
            q = (
                t.replace("youtube", "")
                .replace("play", "")
                .replace("search", "")
                .replace("chalao", "")
                .replace("on", "")
                .replace("for", "")
                .strip()
            )
            return tools["open_youtube"](q or "trending music")
        if t.startswith("search "):
            return tools["search_web"](t[7:].strip())
        if t.startswith("find file "):
            return tools["find_file"](t[10:].strip())
        return None

    def _ask_gemini(self, user_text: str) -> dict | None:
        if not config.GEMINI_API_KEY:
            return None
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
        )
        contents = self.memory.get_recent_for_gemini()
        contents.append({"role": "user", "parts": [{"text": user_text}]})
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6},
        }
        resp = requests.post(url, json=payload, timeout=20)
        resp.raise_for_status()
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return self._parse_json_reply(raw)

    def _ask_ollama(self, user_text: str) -> dict:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.memory.get_recent_for_ollama())
        messages.append({"role": "user", "content": user_text})
        resp = requests.post(
            config.OLLAMA_URL,
            json={"model": config.CHAT_MODEL, "messages": messages, "format": "json", "stream": False},
            timeout=15,
        )
        resp.raise_for_status()
        return self._parse_json_reply(resp.json()["message"]["content"])

    def process(self, user_text: str, tools: dict) -> str:
        clean_text = self._strip_wake_prefix(user_text)
        self.memory.add("user", user_text)

        # 1. Preserve instant deterministic commands
        quick_reply = self._quick_action(clean_text, tools)
        if quick_reply is not None:
            self.memory.add("model", quick_reply)
            return quick_reply

        # 2. Gemini AI (with Ollama fallback)
        data = None
        try:
            data = self._ask_gemini(clean_text)
        except Exception as e:
            print("Gemini fallback:", e)

        if data is None:
            try:
                data = self._ask_ollama(clean_text)
            except Exception:
                reply = (
                    "I heard you! Add your GEMINI_API_KEY in a .env file or start Ollama for full AI chat, "
                    "or use commands like open Notepad, open Chrome, or check battery."
                )
                self.memory.add("model", reply)
                return reply

        tool = data.get("tool", "none")
        arg = data.get("arg", "")
        reply = data.get("reply", "Done.")

        if tool in tools:
            out = tools[tool](arg)
            final_reply = reply or out
        else:
            final_reply = reply

        self.memory.add("model", final_reply)
        return final_reply