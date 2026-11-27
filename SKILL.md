---
name: local-voice-ai
description: >-
  Pre-made, tested offline conversational voice AI package (faster-whisper STT +
  Ollama streaming LLM + Kokoro-82M TTS + Agent-Reach web/URL tools + Hermes-style
  SQLite FTS5 memory + Nod-style Human-in-the-Loop permissions). Use this skill
  whenever the user asks to add offline speech-to-text, natural text-to-speech,
  voice conversation, or a local/browser voice assistant to any project.
---

# Local Voice AI Skill

A self-contained, tested offline conversational voice + action package.
Source repository: `https://github.com/navzar81-dev/local-voice-ai`

## What Is Included
- **Offline STT:** `faster-whisper` (`base.en`, `int8` CPU with Silero VAD filtering)
- **Offline TTS:** `kokoro-onnx` (`Kokoro-82M v1.0`, natural voices: `af_heart`, `af_bella`, `af_nicole`, `am_adam`, `am_michael`, `bf_emma`, `bm_george`)
- **Streaming LLM + Tool Calling:** `Ollama` (`qwen2.5:1.5b` on isolated `127.0.0.1:11435` with `OLLAMA_VULKAN=0`)
- **Embedded Agent-Reach (`agent-reach`):** Zero-API-key `web_search` and `read_webpage` (web, GitHub, YouTube)
- **Embedded Hermes-Style Memory:** Local offline SQLite FTS5 (`remember_note`, `recall_notes` in `models/memory.db`)
- **Nod-Style Human-in-the-Loop (HITL) Gate:** First-setup Human Choices modal (`allow` / `ask` / `deny`) in `config/permissions.json`; critical actions (`open_url`, `write_workspace_file`, `run_local_command`) default to `ask` and require spoken (`yes`/`no`) or UI button approval
- **100% Browser WebGPU/WASM Template:** `browser/index.html` (`@mlc-ai/web-llm` + `kokoro-js`, zero backend)

## Quick Start (Where Repo Is Cloned Locally)
Default local path on this machine (if installed there): `C:\Users\User\.gemini\antigravity\scratch\local-voice-ai`

### Start the Local Voice Server
- **Windows (1-Click):** Double-click `start_server.bat`
- **PowerShell:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/start_server.ps1
  ```
- Open `http://127.0.0.1:8765` (uses `AudioWorkletNode` VAD + hands-free barge-in).

## Plug Into Any Project
- **REST STT:** `POST http://127.0.0.1:8765/api/stt` (multipart `audio` -> `{"text": "...", "elapsed_ms": ...}`)
- **REST TTS:** `POST http://127.0.0.1:8765/api/tts` (form `text`, `voice`, `speed` -> `audio/wav`)
- **Permissions API:** `GET /api/permissions` and `POST /api/permissions`
- **Full-Duplex-Style WebSocket:** `ws://127.0.0.1:8765/ws/voice`
  - Send binary WAV frames or JSON `{"type": "text", "text": "..."}`
  - Send `{"type": "approve"}` / `{"type": "deny"}` for pending HITL actions, or `{"type": "interrupt"}`
  - Receive `transcript`, `permission_request`, `tool_result`, `audio` (`wav_b64` + `text`), `done`, `interrupted`, `error`

## Verify Setup
```powershell
.\.venv\Scripts\python.exe -u tests\test_actions.py
.\.venv\Scripts\python.exe -u tests\test_pipeline.py
```
