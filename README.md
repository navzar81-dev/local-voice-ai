# Local Voice AI

> **100% offline, low-latency conversational voice AI + action package** combining **faster-whisper (STT)**, **Ollama (streaming LLM)**, **Kokoro-82M (natural TTS)**, **embedded [Agent-Reach](https://github.com/Panniantong/Agent-Reach)**, **Hermes-style SQLite FTS5 memory** (inspired by [hermes-agent](https://github.com/NousResearch/hermes-agent)), and **Nod-style Human-in-the-Loop (HITL) permissions** (inspired by [n8n-io/nod](https://github.com/n8n-io/nod)) — plus a zero-backend **WebGPU/WASM browser template. Its for vibe coders or developers who want to quickly plug in an fully offline Voice AI Functionality with Agentic Skills (Without a cloud bill or API Costs) as a single skill and dependecies taken care of.**.

**Installable as a portable Agent Skill in one command** across Antigravity, Claude Code, Cursor, Windsurf, OpenClaw, and any `.agents/skills`-compatible coding platform.

---

## One-Command Skill Installation

Install `local-voice-ai` as a reusable skill across your coding agents in one command:

```bash
# Universal Agent Skills CLI (Antigravity, Claude Code, Cursor, Windsurf, etc.)
npx skills add navzar81-dev/local-voice-ai
```

Or install directly from this repository on Windows / macOS / Linux:

```powershell
# Windows (PowerShell): clones + registers skill for Antigravity, Claude Code, Cursor & .agents
git clone https://github.com/navzar81-dev/local-voice-ai.git "$env:USERPROFILE\.local-voice-ai"; powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.local-voice-ai\scripts\install_skill.ps1"
```

```bash
# macOS / Linux:
git clone https://github.com/navzar81-dev/local-voice-ai.git ~/.local-voice-ai && bash ~/.local-voice-ai/scripts/install_skill.sh
```

Once installed, simply ask your coding agent in **any** project: *"Use the `local-voice-ai` skill to add offline voice conversation to this app."*

---

## Table of Contents

1. [Documentation Categories](#documentation-categories)
2. [Architecture & Pipeline](#architecture--pipeline)
3. [Quick Start (Windows & Cross-Platform)](#quick-start)
4. [Configuration & Models](#configuration--models)
5. [API & WebSocket Reference](#api--websocket-reference)
6. [How to Plug Into Other Projects](#how-to-plug-into-other-projects)
7. [100% In-Browser Mode (Zero Backend)](#100-in-browser-mode-zero-backend)
8. [Testing & Verification](#testing--verification)
9. [Troubleshooting](#troubleshooting)

---

## Documentation Categories

If you expand this repository with a `docs/` folder as it grows, here is the recommended category structure:

| Category | Purpose | Suggested Files |
| :--- | :--- | :--- |
| **Getting Started** | Installation, model downloads, and first conversation | `README.md`, `docs/quickstart.md` |
| **Architecture & Pipeline** | Audio VAD, streaming sentence chunking, interruption handling | `docs/architecture.md` |
| **Models & Tuning** | Swapping Whisper sizes, Ollama models, and Kokoro voices | `docs/models.md` |
| **API & Integration** | REST, WebSocket protocol, and client SDK examples | `docs/api-reference.md` |
| **Browser / Edge Mode** | WebGPU (`WebLLM`) + WASM (`kokoro-js`) offline caching | `docs/browser-mode.md` |
| **Troubleshooting** | Windows PowerShell, Ollama port/Vulkan fixes, mic permissions | `docs/troubleshooting.md` |

---

## Architecture & Pipeline

Instead of waiting for the entire LLM response before speaking, `Local Voice AI` streams LLM tokens and synthesizes **each complete sentence immediately** into WAV audio:

```mermaid
flowchart LR
    Mic["Browser Mic + RMS VAD"] -->|"WAV Audio (WebSocket)"| STT["faster-whisper (base.en, int8)"]
    STT -->|"Transcript"| LLM["Ollama (qwen2.5:1.5b, streaming)"]
    LLM -->|"Sentence Chunks"| TTS["kokoro-onnx (Kokoro-82M)"]
    TTS -->|"Base64 WAV Chunks"| Player["Gapless Web Audio Playback"]
    Mic -.->|"Speech Detected (Barge-In)"| Interrupt["Cancel Active Turn"]
```

### Core Components

| Layer | Engine / Model | Why It Was Chosen |
| :--- | :--- | :--- |
| **STT** | `faster-whisper` (`base.en`, `int8`) | Fast CPU inference with built-in Silero VAD filtering. |
| **LLM** | `Ollama` (`qwen2.5:1.5b`) | Small footprint (~986 MB), tool-calling support, fast CPU token rate. |
| **Tools & Memory** | `Agent-Reach` + SQLite FTS5 | Zero-API-key web/URL/YouTube reach + local offline note recall. |
| **Safety (HITL)** | `server/permissions.py` | First-run Human Choices modal (`allow` / `ask` / `deny`) + voice/UI approval for critical actions. |
| **TTS** | `kokoro-onnx` (`Kokoro-82M v1.0`) | Natural human prosody (`af_heart`, `af_bella`, `am_adam`, etc.) in an 82M ONNX package. |
| **Transport** | FastAPI + WebSockets | Supports hands-free barge-in interruption, HITL approval events, and REST endpoints. |

---

## Quick Start

### Prerequisites
- **Python 3.11+**
- **Ollama** installed and on `PATH` ([ollama.com](https://ollama.com))

### 1. Clone & Install Dependencies

```powershell
git clone https://github.com/<your-username>/local-voice-ai.git
cd local-voice-ai

python -m venv .venv
.\.venv\Scripts\pip.exe install -r server\requirements.txt
```

### 2. Download Offline Models (One-Time)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1
```

This downloads into `models/` (git-ignored):
- `models/kokoro/kokoro-v1.0.onnx` & `voices-v1.0.bin`
- `models/whisper/` (`faster-whisper` `base.en`)
- `models/ollama/` (`qwen2.5:1.5b`)

### 3. Start the Server

- **Windows (1-Click):** Double-click `start_server.bat` in File Explorer.
- **Terminal:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\start_server.ps1
  ```

Open **`http://127.0.0.1:8765`** in your browser and click **Start Hands-Free Conversation**.

---

## Configuration & Models

Customize behavior via environment variables before launching `start_server.ps1`:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `STT_MODEL` | `base.en` | Whisper model (`tiny.en`, `base.en`, `small.en`, `large-v3-turbo`) |
| `LLM_MODEL` | `qwen2.5:1.5b` | Any pulled Ollama model (e.g. `qwen3:1.7b`, `phi4-mini`, `llama3.2:1b`) |
| `TTS_VOICE` | `af_heart` | Kokoro voice (`af_heart`, `af_bella`, `af_nicole`, `am_adam`, `am_michael`, `bf_emma`, `bm_george`) |
| `TTS_SPEED` | `1.05` | Speech playback speed multiplier |
| `OLLAMA_URL` | `http://127.0.0.1:11435` | Dedicated Ollama endpoint used by the server |
| `OLLAMA_VULKAN` | `0` | Disables Vulkan GPU probing on integrated GPUs to prevent hangs |
| `VOICE_SYSTEM_PROMPT` | *(conversational)* | Controls assistant persona and spoken response length |

---

## API & WebSocket Reference

### `GET /health`
Returns server readiness, active model names, and available Kokoro voices.

### `POST /api/stt`
Transcribe an uploaded audio file (`multipart/form-data` field `audio`):
```json
{ "text": "What is the capital of Japan?", "elapsed_ms": 1420.5 }
```

### `POST /api/tts`
Synthesize text to `audio/wav` (`application/x-www-form-urlencoded` fields `text`, `voice`, `speed`).

### `WS /ws/voice`
Real-time conversational WebSocket:
- **Client -> Server:**
  - Binary frame: WAV audio from microphone
  - JSON `{"type": "text", "text": "..."}`: Text turn
  - JSON `{"type": "interrupt"}`: Cancel active generation/speech
  - JSON `{"type": "config", "voice": "af_bella", "llm_model": "qwen2.5:1.5b"}`: Live config update
  - JSON `{"type": "clear"}`: Reset conversation history
- **Server -> Client:**
  - `{"type": "transcript", "text": "...", "stt_ms": ...}`
  - `{"type": "audio", "text": "...", "wav_b64": "...", "tts_ms": ..., "first_audio_ms": ...}`
  - `{"type": "done", "text": "..."}` / `{"type": "interrupted"}` / `{"type": "error", "message": "..."}`

---

## How to Plug Into Other Projects

1. **As a Local Microservice:** Keep `start_server.bat` running and point any React, Electron, Python, or Node app to `ws://127.0.0.1:8765/ws/voice` or `/api/stt` + `/api/tts`.
2. **Embedded UI:** Copy `server/static/index.html` as a reference client for browser microphone VAD, WAV encoding, barge-in interruption, and gapless Web Audio playback.
3. **Antigravity Skill:** Register `SKILL.md` under `~/.gemini/config/skills/local-voice-ai/` so AI agents can automatically discover and wire this stack into any workspace.

---

## 100% In-Browser Mode (Zero Backend)

If you want a **static web app with no Python or Ollama backend**, open `browser/index.html` (served over `localhost` or HTTPS). It uses:
- **`@mlc-ai/web-llm`** (`Qwen2.5-1.5B-Instruct-q4f16_1-MLC` via WebGPU)
- **`kokoro-js`** (`Kokoro-82M-v1.0-ONNX` q8 via WASM/WebGPU)

Weights are cached in browser `IndexedDB` / `OPFS` for offline reuse after the first load.

---

## Testing & Verification

Run the automated end-to-end test (synthesizes speech via Kokoro -> transcribes via faster-whisper -> streams reply via Ollama -> synthesizes response):

```powershell
.\.venv\Scripts\python.exe -u tests\test_pipeline.py
```

---

## Troubleshooting

- **Double-clicking `.ps1` opens Notepad:** Windows opens `.ps1` files in Notepad for security. Double-click `start_server.bat` instead.
- **Ollama hangs on Windows integrated GPU:** Keep `OLLAMA_VULKAN=0` (already set in `start_server.ps1` and `download_models.ps1`).
- **System Ollama uses a missing drive (e.g. `D:\OllamaModels`):** This project runs an isolated Ollama instance on port `11435` with `OLLAMA_MODELS` pointed to `./models/ollama`.
