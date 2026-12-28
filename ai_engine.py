import json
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
