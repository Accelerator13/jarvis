<div align="center">

[🇧🇷 Português](README.md) · 🇺🇸 English

# J.A.R.V.I.S.

**A voice-controlled personal assistant for Windows, inspired by Iron Man's Jarvis, with AI running 100% locally.**

You say *"Jarvis, que horas são?"* ("what time is it?") and it understands, decides what to do, does it on the PC and answers out loud.

[![Tests](https://github.com/Accelerator13/jarvis/actions/workflows/testes.yml/badge.svg)](https://github.com/Accelerator13/jarvis/actions/workflows/testes.yml)
[![Download](https://img.shields.io/github/v/release/Accelerator13/jarvis?label=download&logo=windows&color=7b5cf0)](https://github.com/Accelerator13/jarvis/releases/latest)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/Local_AI-Ollama-000000?logo=ollama&logoColor=white)
![Whisper](https://img.shields.io/badge/Speech-Whisper_on_GPU-76B900?logo=nvidia&logoColor=white)
![HTML/CSS/JS](https://img.shields.io/badge/HUD-HTML_·_CSS_·_JS-E34F26?logo=html5&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6?logo=windows&logoColor=white)

<img src="docs/demo.gif" alt="Jarvis HUD: the reactor reacts to the voice and the log shows the request, the tool used and the answer" width="800">

🌐 **Website:** <a href="https://accelerator13.github.io/jarvis/">accelerator13.github.io/jarvis</a> · ▶️ <a href="https://accelerator13.github.io/jarvis/demo/">try it in the browser</a>

<sub>Recorded in demo mode (<code>Jarvis HUD Demo.bat</code>). <a href="docs/demo.mp4">Watch the full video</a>.</sub>

</div>

> The assistant speaks and understands **Brazilian Portuguese**. The example requests below are translated so you can follow along.

---

## See it in action

▶️ **[Try the HUD in your browser](https://accelerator13.github.io/jarvis/demo/)**, nothing to install (simulated commands; the weather and GitHub data are real).

| "Show the globe" | "Show the PC in 3D" |
|:---:|:---:|
| <img src="docs/hud-globo.gif" alt="Holographic globe spinning to Uberlândia, with weather and time for New York, London and Tokyo" width="400"> | <img src="docs/hud-pc3d.gif" alt="PC exploded in 3D; the GPU heats up and the fans speed up when the game opens" width="400"> |
| **"Project status"** | **"Turn on the hologram"** |
| <img src="docs/hud-projetos.gif" alt="Cards with the last commit, CI and language of each GitHub repository" width="400"> | <img src="docs/hud-holograma.gif" alt="The reactor becomes a 3D hologram with the PC gauges around it" width="400"> |

## Highlights

- 🧠 **Free AI that runs 100% locally**: Qwen3 8B through Ollama, running on an RTX 3060. No API key, no subscription, works offline. While gaming it can think in the free cloud (Gemini/Groq) to free up the GPU.
- 🎙 **Voice conversation**: just say "Jarvis, ..." (or "Hey Jarvis"), with speech recognition by Whisper on the GPU and a neural voice with an "AI voice" effect.
- 🛠 **124 tools via tool calling**: the model picks which tool to call on its own and chains several in one request ("open Discord and set the volume to 40").
- 👁 **Sees the screen**: "what's this error in VS Code?" takes a screenshot and analyzes it with a local vision model (Qwen3-VL). The screenshot never leaves the PC.
- 🌐 **Searches the web**: finds and reads pages, then answers with current information.
- 🖥 **Iron Man-style HUD**: an animated Canvas reactor that reacts to the voice, live CPU, GPU and RAM telemetry, and a conversation log.
- 🔒 **Real safety**: actions that touch files or the PC ask for confirmation, and the AI cannot confirm on its own. No tool deletes files.
- ✅ **Tested**: 564 automated tests run on GitHub Actions on every push, and the `.exe` installer is built and published by GitHub Actions too.

## What it does

| Area | Example requests |
|---|---|
| **Apps and windows** | "open Discord", "close Brave", "bring VS Code to the front", "show the desktop" |
| **Music** | "play Linkin Park", "play a lofi playlist for studying", "pause", "next", "volume 30" |
| **Vision** | "what's on my screen?", "what's this error?", "read this for me" |
| **Web** | "who won the game last night?", "how much is an RTX 5070?" |
| **Good morning** | when the PC starts in the morning, it reads out the weather, calendar, reminders and the day's news |
| **Memory and reminders** | "note that the meeting is on Friday", "remind me at 6:30 pm to call João" |
| **Google Calendar** | "what do I have tomorrow?", "how's my week?", "book the dentist on Friday at 2 pm" *(with confirmation)* |
| **Files** *(with confirmation)* | "organize my downloads", "undo the organization" |
| **Projects** | "open the coach lol project" (in VS Code), "which projects do you know?" |
| **System** | "how's the PC doing?", "take a screenshot", "lock the PC", "shut down in 10 minutes" *(with confirmation)* |
| **League of Legends** | "how much gold do I have?", "what's their rank?" and, together with my LoL Coach, spoken alerts about objectives, ganks and kills |
| **Smart home** | "turn off the bedroom light", "make the living room blue", "ask Alexa to turn on the fan" (Smart Life/Tuya directly over the local network, and Alexa by voice) |
| **Sales** | "how much did I sell this month?", "who do I need to follow up with?", "is the 1 TB SSD in stock?", reading my [Quote System](https://github.com/Accelerator13/Orcamento) |
| **Career** | "find front-end jobs for me" (remote or in my city, with a match score) and "tailor my resume for job 2" (creates a .docx without making anything up) |
| **Camera** *(optional)* | "welcome back, sir" when you return to the PC, and 14 hand gestures (✋ pause, ✌ next, 👍 volume, 🤘 rock, 👌 time...), customizable by voice, with an illustrated guide |
| **3D hologram** | the reactor becomes a Three.js hologram that changes color and pulses with the voice ("Jarvis, hologram mode" or the H key) |
| **Focus mode** | "focus mode for 50 minutes": closes distractions, sets the lights, blocks opening Discord and tells you when it ends |
| **Writes for you** | "write a reply saying I'll be there at 8": pastes the text where your cursor was, without sending |
| **Only your voice** | learns your voice and ignores the TV or visitors saying "Jarvis" (local speaker verification) |
| **PC watch** | warns on its own if the GPU goes over 83 °C, memory fills up or the disk runs low |
| **E-mail** | "any new e-mail?": reads unread Gmail messages (read-only), and the morning briefing says how many and from whom |
| **Routines** | "game mode", "movie mode", "good night": several actions with one command, defined in a JSON file |
| **Protocols** | "night protocol", "leaving home protocol": several actions with **one** confirmation that lists everything first |
| **F.R.I.D.A.Y.** | "switch to Friday": another voice, another name on the HUD and the phone; "bring Jarvis back" undoes it |
| **Practice** | "run a React mock interview" (5 questions with scores and tips) and "let's practice English" (conversation in English with corrections) |
| **Finances** | "how much did I spend this month?": reads my finance spreadsheet's CSV and compares it with the previous month |
| **Weekly recap** | on Sunday night it tells you on its own: gaming hours, focus, commands, sales, spending and next week's calendar |
| **Turn on the PC from the phone** | "how do I turn on the PC from my phone?": shows the MAC address and the Wake-on-LAN steps |
| **"I'm home"** | boot animation on the HUD, a welcome with weather, reminders and e-mail, and the arrival protocol (lights and music) |
| **Voice from the phone** | the app's mic button records on the phone, the PC transcribes it with Whisper and runs it, from anywhere |
| **Build a PC** | "build a gaming PC under 5k": picks in-stock parts from my quote system, checking socket and DDR4/DDR5 |
| **Follow-up alert** | in the morning, it warns about stalled quotes, how much they add up to and who to call first |
| **Full diagnostics** | "run a diagnostic": animated HUD scan of CPU, GPU, memory, disk, internet, AI and microphone |
| **Stark report** | "Jarvis, report": holographic cards with weather, calendar, e-mail, work, jobs and tech news |
| **Hologram in your hand** | "control the hologram with my hand": pinch rotates, open hand zooms, fist recenters |
| **Surveillance mode** | if someone sits at your PC while you're away: locks the screen, takes a photo and alerts your phone |
| **Combat mode** | overlay on top of LoL with dragon, Baron, gold, KDA and CS per minute |
| **Interrupt speech** | "Hey Jarvis", open hand or Ctrl+Alt+J cut the speech instantly |
| **Scanner** | "scan this": show an object to the webcam and it tells you what it is (and the price, if it's in the catalog) |
| **Knows your face** | "welcome back" only for you, "visitor detected" for others, all local |
| **House Party Protocol** | the house lights change color to the beat of the music |
| **WhatsApp** | "tell my mom I'll be there at 8": shows the text and only sends after your "yes" |
| **Defense systems** | antivirus, firewall, new startup programs and devices on the network |
| **Jarvis's humor** | British sarcasm from 0 to 3, and an entrance song when you get home |
| **Presentation mode** | "introduce yourself": a narrated 1-minute demo, ready to record |
| **Holographic timers** | "10-minute timer for the pizza": countdown ring on the HUD |
| **Android phone** | notifications, battery, send a file and phone screenshots over ADB |
| **Workshop mode** | show a PC part to the webcam: it says what it is, the specs and whether it fits your PC |
| **Automatic arrival** | recognizes your face when you get home and runs the welcome routine by itself |
| **English mode** | listens and answers in English while still doing every task |
| **Web dashboard (React + TypeScript)** | live telemetry, timers, conversation and stats at `127.0.0.1:8765/painel` ([code](https://github.com/Accelerator13/jarvis-painel), [demo](https://accelerator13.github.io/jarvis-painel/)) |
| **Cloud AI for gaming** | with a game open, it thinks on Gemini (Groq as backup, both free) and frees the GPU; without a game, back to local |
| **Holographic globe** | "show the globe": Earth in points of light, spinning to your city, with weather and time for cities around the world |
| **PC in 3D** | "show the PC in 3D": an exploded view of the PC with live usage and temperature on each part |
| **Project status** | "project status": cards with the last commit, CI passing or failing and the version of each repository |
| **LoL by voice** | "accept the match", "pick Ahri", "ban Yasuo" and "auto-accept matches", through the game client's local API |
| **Friday protocol** | "sextou" (it's Friday!): ends focus mode, gaming lights, opens Discord and LoL and auto-accepts matches |
| **Error watch** | while you code, it tells you when an error shows up in VS Code or the terminal and offers to explain it |
| **Proactive Jarvis** | speaks up on its own: hours of gaming, late nights, a broken CI on GitHub and a meeting in 10 minutes |

It also has a tray icon, **start with Windows**, the **Ctrl+Alt+J** shortcut to talk without the wake word, **automatic updates** from GitHub and a **phone app**: on home Wi-Fi or from anywhere through Tailscale, installable on the home screen, with **push notifications** for reminders and PC alerts.

## How it works

```mermaid
flowchart LR
    A["🎙 Microphone"] --> B["Wake word<br/>'Jarvis'"]
    B --> C["Whisper large-v3-turbo<br/>(GPU)"]
    C --> D["Brain<br/>Qwen3 8B via Ollama"]
    D -- "tool calling" --> E["124 tools<br/>(Python)"]
    E -- "result" --> D
    D --> F["Edge TTS<br/>+ voice effect"]
    F --> G["🔊 Spoken answer"]
    D -. "events (SSE)" .-> H["HUD<br/>HTML · CSS · JS"]
```

1. The assistant keeps listening for its name with almost no CPU cost.
2. Whisper transcribes the request on the graphics card.
3. **Qwen3** receives the text and the 124 tools, described in JSON Schema. It decides which ones to call, gets the results and writes the answer.
4. The answer becomes speech with **Edge TTS**, and the HUD receives everything in real time through **Server-Sent Events**.

### Lessons from real use

A small local model makes mistakes that no unit test would catch. A few that showed up in daily use, and how they were fixed:

- It sometimes answered "I can't open that" **without even trying**. → Simple "open X" requests now go **straight to the tool**, without the AI, when the program is found on the PC.
- It confused "turn off the computer" with "turn off the light" (smart home). → Shutting down the PC is now recognized directly and always goes to the confirmation step.
- It sometimes **wrote the tool call as text** instead of calling the tool. → The brain recognizes that format and runs the tool anyway.

### Confirming risky actions

Tools that move files or shut down the PC are marked `perigosa=True` (dangerous) and have a `prever()` function that **only simulates** the action. When the AI calls one of them, nothing runs: Jarvis shows the simulation (*"I'll move 23 files... Confirm?"*) and only runs it if the user's **next request** is a "yes". Anything else cancels it.

<div align="center">
<img src="docs/pensando.png" alt="HUD in the 'thinking' state, with the reactor in amber" width="720">
</div>

## Technical challenges (case study)

The problems that took the most work, and what I learned solving each one:

- **Hearing "Jarvis" in Portuguese.** openWakeWord only ships an English "Hey Jarvis" model, and it barely
  fired on "Jarvis, abre o Discord". I added a second layer: a fast Whisper pass (no beam search) over short
  speech chunks plus a regex that accepts the variations it hears ("jarves", "djarvis", "jarbas"...). For
  Friday mode I removed "sexta-feira" from the list after it broke name detection at the end of sentences.
- **An AI that can't confirm itself.** Risky actions have a `prever()` function that only simulates. The
  "yes" must be the **user's next request**, never the model's reply, and tests prove that neither the model
  calling the tool again nor a protocol can skip that step.
- **Small model, big mistakes.** Qwen3 8B sometimes answered "I can't" without trying, or wrote the tool
  call as text. Common requests ("open X", "shut down the PC", "night protocol", "I'm home") got
  **shortcuts that don't depend on the model**, and the brain recognizes tool calls written as text.
- **A secure phone app with no cloud server.** The HUD is an `http.server` with Server-Sent Events. Away
  from home, Tailscale provides HTTPS, and the server requires a cookie key even for requests arriving via
  the proxy's `127.0.0.1` (the test `test_pedido_pelo_tailscale_serve_precisa_da_chave` exists because that
  was a real hole I found).
- **Shipping to people who don't code.** An Inno Setup installer built by GitHub Actions sets up Python,
  libraries, Ollama and the models; Jarvis updates itself from Releases without touching personal files.
  The tests run with no GPU, microphone or internet, with everything external mocked.

## Tech stack

| Part | Technology |
|---|---|
| Brain | [Ollama](https://ollama.com) + Qwen3 8B (tool calling) |
| Vision | Qwen3-VL 4B (local) |
| Wake word | openWakeWord + a fast Whisper pass that recognizes "Jarvis" in Portuguese |
| Speech to text | faster-whisper `large-v3-turbo` with CUDA |
| Text to speech | Edge TTS (`pt-BR-AntonioNeural`) + an effect made with NumPy/SciPy |
| HUD | HTML, CSS (conic-gradient, clip-path) and JavaScript (Canvas 2D, EventSource) in a pywebview window |
| HUD server | Python's standard `http.server` + Server-Sent Events |
| Integrations | psutil, nvidia-smi, pycaw, pyautogui, ytmusicapi, DuckDuckGo (ddgs), trafilatura, League of Legends local API, Google Calendar, tinytuya (Tuya/Smart Life), Gupy jobs |
| Camera | OpenCV (face detection) + MediaPipe (hand gestures), all local |
| Hologram | Three.js (WebGL), bundled |
| Owner's voice | sherpa-onnx + CAM++ speaker embeddings, local |
| Phone app | PWA (manifest + service worker) + Web Push (VAPID), reached through Tailscale HTTPS |
| Delivery | pytest + GitHub Actions, Inno Setup installer built and published by GitHub Actions, self-update from Releases |

## Install

### With the installer (easiest)

Download **`Jarvis-Setup.exe`** from **[Releases](https://github.com/Accelerator13/jarvis/releases/latest)** and run it.
It installs Jarvis, creates shortcuts with the reactor icon and then sets up Python, the libraries,
[Ollama](https://ollama.com) and the AI models by itself. No administrator rights needed.

Requirements: 64-bit Windows 10/11, about 15 GB free, 16 GB of RAM and an NVIDIA graphics card (recommended).

### From source

Requirements: Windows 10/11, Python 3.11+, an NVIDIA graphics card (recommended) and [Ollama](https://ollama.com).

```bash
ollama pull qwen3:8b
git clone https://github.com/Accelerator13/jarvis.git
cd jarvis
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Then double-click **`Jarvis HUD.bat`**. To see just the visuals, with no microphone and no AI, use **`Jarvis HUD Demo.bat`**.

Settings (voice, sensitivity, city, shortcut) live in `.env`. See `.env.example`.
The [full guide](docs/GUIA.md) (in Portuguese) covers every tool, setting and how to write a new tool.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests run without a graphics card, microphone, Ollama or internet: the AI and everything that talks to the
outside world is simulated. They check, for example, that **shutting down the PC only happens after a "yes"**,
that the AI cannot confirm on its own, that the tailored resume **never makes up experience** and that
**no tool deletes files**.

## Project structure

```
jarvis/
├── jarvis_hud.py     # HUD + voice mode (main entry point)
├── jarvis_voz.py     # voice mode in the terminal
├── main.py           # text mode
├── cerebro.py        # tool-calling loop + action confirmation
├── voz/              # microphone, wake word, Whisper and TTS
├── hud/              # SSE server, telemetry, tray and the web interface
├── ferramentas/      # the 124 tools, one area per file
├── tests/            # automated tests (pytest)
└── instalador/       # .exe installer (Inno Setup) and automatic setup
```

Adding a new tool is just decorating a function:

```python
@ferramenta("Description the model reads to decide when to use it.",
            {"cidade": {"type": "string"}}, ["cidade"])
def my_tool(cidade):
    return f"result for {cidade}"
```

## Author

**Alexandre Pereira de Paula**, junior front-end developer from Uberlândia, Brazil.

[GitHub](https://github.com/Accelerator13) · [LinkedIn](https://www.linkedin.com/in/alexandre-pereira1318xd)

<sub>Personal study project, not affiliated with Marvel or Disney. "J.A.R.V.I.S." is used only as a reference to the character.</sub>
