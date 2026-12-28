<div align="center">

# A.A.N.A. — Neural Desktop Assistant

**Artificially Advanced Neural Assistant**  
*A local-first, voice-first Windows desktop AI assistant with a PyQt6 animated orb, futuristic Neural HUD (`http://127.0.0.1:8080`), clap activation, and permissioned laptop control.*

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-00d4ff?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyQt6](https://img.shields.io/badge/Desktop-PyQt6-0b0f14?style=for-the-badge&logo=qt&logoColor=00d4ff)](https://www.riverbankcomputing.com/software/pyqt/)
[![HUD](https://img.shields.io/badge/Web%20HUD-127.0.0.1%3A8080-00ffbe?style=for-the-badge)](dashboard.html)

[Repository](https://github.com/jaysompura95/A.A.N.A-Agent) • [Features](#-features) • [Quick Start](#-quick-start) • [Commands](#-voice--hud-commands)

</div>

---

## About

**A.A.N.A.** (*Artificially Advanced Neural Assistant*) is a Windows desktop AI agent built for **safe, hands-free productivity**: it listens via wake-word, push-to-talk, or double-clap, responds in a natural female voice, and executes only explicitly permitted computer actions.

- **Repository:** https://github.com/jaysompura95/A.A.N.A-Agent
- **Topics:** `ai-agent` · `neural-assistant` · `voice-assistant` · `python` · `pyqt6` · `desktop-assistant` · `ollama` · `windows`

---

## Features

- **Futuristic Neural HUD (`dashboard.html`):** 3-column sci-fi web interface at `http://127.0.0.1:8080` with live webcam optics, gesture/quick controls, rotating multi-ring Neural Core, and real-time comms log.
- **Animated Desktop Orb (`aana.py`):** Always-on-top PyQt6 orb that reacts to `idle`, `listening`, `thinking`, and `speaking` states.
- **Natural Voice & Clap Activation:** Female voice (`edge-tts` with `pyttsx3` offline fallback), instant barge-in interrupt (`Esc` / click core), wake-word detection, and double-clap toggle.
- **100% Free AI Brain (`ai_engine.py`):** Uses Google Gemini free-tier API (`GEMINI_API_KEY` in `.env`) with local **Ollama** (`llama3.2` / `moondream`) fallback.
- **Permissioned Automation (`automation.py` + `permissions.py`):** Safe app launching/closing, approved websites, file operations, and confirmation before consequential actions.

---

## Quick Start

```cmd
git clone https://github.com/jaysompura95/A.A.N.A-Agent.git
cd A.A.N.A-Agent
python -m pip install -r requirements.txt
py aana.py
```

Open **`http://127.0.0.1:8080`** in your browser to access the Neural HUD.

### Run Tests

```cmd
py test_aana.py
```

---

## Voice & HUD Commands

| Command | Action |
| :--- | :--- |
| `"open notepad"` / `"close notepad"` | Launch or close Notepad |
| `"open calculator"` | Launch Windows Calculator |
| `"open youtube"` | Open YouTube in your browser |
| `"what time is it"` | Speak and display local time |
| `"list files"` | List files in the safe workspace |
