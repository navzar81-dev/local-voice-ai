"""Local Offline Conversational Voice AI Server (STT + LLM + TTS).

Pipeline:
  - STT: faster-whisper (int8 CPU with Silero VAD filtering)
  - LLM: Ollama local chat API (streaming sentence-by-sentence)
  - TTS: kokoro-onnx (Kokoro-82M natural voices)
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import re
import time
from pathlib import Path
from typing import AsyncGenerator

import httpx
import numpy as np
import soundfile as sf
from fastapi import FastAPI, File, Form, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from faster_whisper import WhisperModel
from kokoro_onnx import Kokoro

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
STATIC_DIR = Path(__file__).resolve().parent / "static"

STT_MODEL = os.getenv("STT_MODEL", "base.en")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:1.5b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
TTS_VOICE = os.getenv("TTS_VOICE", "af_heart")
TTS_SPEED = float(os.getenv("TTS_SPEED", "1.05"))

SYSTEM_PROMPT = os.getenv(
    "VOICE_SYSTEM_PROMPT",
    (
        "You are a helpful, natural-sounding voice assistant running locally. "
        "Keep replies concise, conversational, and easy to listen to (1-3 sentences "
        "unless asked for detail). Never use markdown formatting, bullet points, or "
        "code blocks in spoken replies."
    ),
)

SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+|\n+")

app = FastAPI(title="Local Voice AI", version="1.0.0")

_whisper: WhisperModel | None = None
_kokoro: Kokoro | None = None


def get_whisper() -> WhisperModel:
    global _whisper
    if _whisper is None:
        whisper_dir = MODELS_DIR / "whisper"
        whisper_dir.mkdir(parents=True, exist_ok=True)
        _whisper = WhisperModel(
            STT_MODEL,
            device="cpu",
            compute_type="int8",
            download_root=str(whisper_dir),
        )
    return _whisper


def get_kokoro() -> Kokoro:
    global _kokoro
    if _kokoro is None:
        kokoro_dir = MODELS_DIR / "kokoro"
        model_path = kokoro_dir / "kokoro-v1.0.onnx"
        voices_path = kokoro_dir / "voices-v1.0.bin"
        if not model_path.exists() or not voices_path.exists():
            raise FileNotFoundError(
                f"Kokoro model files not found in {kokoro_dir}. "
                "Run scripts/download_models.ps1 first."
            )
        _kokoro = Kokoro(str(model_path), str(voices_path))
    return _kokoro


def transcribe_audio_bytes(audio_bytes: bytes) -> tuple[str, float]:
    """Transcribe WAV/PCM audio bytes to text and return (text, elapsed_ms)."""
    t0 = time.perf_counter()
    audio_data, sample_rate = sf.read(io.BytesIO(audio_bytes), dtype="float32")
    if audio_data.ndim > 1:
        audio_data = np.mean(audio_data, axis=1)

    # Resample to 16kHz if needed using linear interpolation (fast, dependency-free)
    if sample_rate != 16000:
        duration = len(audio_data) / sample_rate
        target_len = int(duration * 16000)
        if target_len > 0:
            audio_data = np.interp(
                np.linspace(0, len(audio_data) - 1, target_len),
                np.arange(len(audio_data)),
                audio_data,
            ).astype(np.float32)

    segments, _ = get_whisper().transcribe(
        audio_data,
        beam_size=1,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 350},
    )
    text = " ".join(seg.text.strip() for seg in segments).strip()
    text = re.sub(r"(?:\s*/+)+\s*$", "", text).strip()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return text, elapsed_ms


def synthesize_wav_bytes(
    text: str, voice: str = TTS_VOICE, speed: float = TTS_SPEED
) -> tuple[bytes, float]:
    """Synthesize speech to WAV bytes and return (wav_bytes, elapsed_ms)."""
    t0 = time.perf_counter()
    samples, sample_rate = get_kokoro().create(
        text, voice=voice, speed=speed, lang="en-us"
    )
    buf = io.BytesIO()
    sf.write(buf, samples, sample_rate, format="WAV")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    return buf.getvalue(), elapsed_ms


async def stream_ollama_sentences(
    messages: list[dict[str, str]], model: str = LLM_MODEL
) -> AsyncGenerator[str, None]:
    """Stream Ollama chat response and yield complete sentences as they form."""
    buffer = ""
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(180.0, connect=10.0), trust_env=False
    ) as client:
        async with client.stream(
            "POST",
            f"{OLLAMA_URL}/api/chat",
            json={"model": model, "messages": messages, "stream": True},
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                chunk = json.loads(line)
                token = chunk.get("message", {}).get("content", "")
                if token:
                    buffer += token
                    parts = SENTENCE_END_RE.split(buffer)
                    if len(parts) > 1:
                        for complete in parts[:-1]:
                            clean = complete.strip()
                            if clean:
                                yield clean
                        buffer = parts[-1]
                if chunk.get("done"):
                    break
    if buffer.strip():
        yield buffer.strip()


@app.on_event("startup")
async def warm_models() -> None:
    """Pre-load STT and TTS models on startup so the first turn has zero cold-start."""
    await asyncio.to_thread(get_whisper)
    await asyncio.to_thread(get_kokoro)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health() -> JSONResponse:
    voices = []
    try:
        voices = list(get_kokoro().get_voices())
    except Exception:
        pass
    return JSONResponse(
        {
            "status": "ok",
            "stt_model": STT_MODEL,
            "llm_model": LLM_MODEL,
            "tts_voice": TTS_VOICE,
            "available_voices": voices[:20],
        }
    )


@app.post("/api/stt")
async def api_stt(audio: UploadFile = File(...)) -> JSONResponse:
    raw = await audio.read()
    text, ms = await asyncio.to_thread(transcribe_audio_bytes, raw)
    return JSONResponse({"text": text, "elapsed_ms": round(ms, 1)})


@app.post("/api/tts")
async def api_tts(
    text: str = Form(...),
    voice: str = Form(TTS_VOICE),
    speed: float = Form(TTS_SPEED),
) -> Response:
    wav_bytes, _ = await asyncio.to_thread(synthesize_wav_bytes, text, voice, speed)
    return Response(content=wav_bytes, media_type="audio/wav")


@app.websocket("/ws/voice")
async def ws_voice(ws: WebSocket) -> None:
    await ws.accept()
    history: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    voice = TTS_VOICE
    llm_model = LLM_MODEL
    active_task: asyncio.Task | None = None

    async def handle_turn(audio_bytes: bytes | None, text_override: str | None) -> None:
        try:
            if text_override is not None:
                user_text = text_override.strip()
                stt_ms = 0.0
            else:
                assert audio_bytes is not None
                user_text, stt_ms = await asyncio.to_thread(
                    transcribe_audio_bytes, audio_bytes
                )

            if not user_text:
                await ws.send_json({"type": "empty"})
                return

            await ws.send_json(
                {
                    "type": "transcript",
                    "text": user_text,
                    "stt_ms": round(stt_ms, 1),
                }
            )
            history.append({"role": "user", "content": user_text})

            full_reply: list[str] = []
            t_llm = time.perf_counter()
            first_audio = True

            async for sentence in stream_ollama_sentences(history, model=llm_model):
                full_reply.append(sentence)
                wav_bytes, tts_ms = await asyncio.to_thread(
                    synthesize_wav_bytes, sentence, voice, TTS_SPEED
                )
                first_byte_ms = (
                    round((time.perf_counter() - t_llm) * 1000, 1)
                    if first_audio
                    else None
                )
                first_audio = False
                await ws.send_json(
                    {
                        "type": "audio",
                        "text": sentence,
                        "wav_b64": base64.b64encode(wav_bytes).decode("ascii"),
                        "tts_ms": round(tts_ms, 1),
                        "first_audio_ms": first_byte_ms,
                    }
                )

            assistant_msg = " ".join(full_reply).strip()
            if assistant_msg:
                history.append({"role": "assistant", "content": assistant_msg})
            await ws.send_json({"type": "done", "text": assistant_msg})
        except asyncio.CancelledError:
            await ws.send_json({"type": "interrupted"})
            raise
        except Exception as exc:
            await ws.send_json({"type": "error", "message": str(exc)})

    try:
        while True:
            msg = await ws.receive()
            if "bytes" in msg and msg["bytes"]:
                if active_task and not active_task.done():
                    active_task.cancel()
                active_task = asyncio.create_task(handle_turn(msg["bytes"], None))
            elif "text" in msg and msg["text"]:
                payload = json.loads(msg["text"])
                kind = payload.get("type")
                if kind == "interrupt" and active_task and not active_task.done():
                    active_task.cancel()
                elif kind == "config":
                    voice = payload.get("voice", voice)
                    llm_model = payload.get("llm_model", llm_model)
                elif kind == "clear":
                    history = [{"role": "system", "content": SYSTEM_PROMPT}]
                    await ws.send_json({"type": "cleared"})
                elif kind == "text":
                    if active_task and not active_task.done():
                        active_task.cancel()
                    active_task = asyncio.create_task(
                        handle_turn(None, payload.get("text", ""))
                    )
    except WebSocketDisconnect:
        if active_task and not active_task.done():
            active_task.cancel()
