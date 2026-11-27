"""End-to-end offline conversational pipeline test (TTS -> STT -> LLM -> TTS)."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "server"))

os.environ["OLLAMA_MODELS"] = str(ROOT_DIR / "models" / "ollama")
os.environ["OLLAMA_HOST"] = "127.0.0.1:11435"
os.environ["OLLAMA_URL"] = "http://127.0.0.1:11435"
os.environ["OLLAMA_VULKAN"] = "0"

import app as voice_app  # noqa: E402


def ensure_ollama() -> subprocess.Popen | None:
    """Start a dedicated Ollama server for the test if not already listening."""
    client = httpx.Client(timeout=1.5, trust_env=False)
    try:
        client.get(f"{voice_app.OLLAMA_URL}/api/tags")
        return None
    except Exception:
        env = os.environ.copy()
        proc = subprocess.Popen(
            ["ollama", "serve"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(30):
            if proc.poll() is not None:
                raise RuntimeError(f"ollama serve exited early ({proc.returncode})")
            try:
                client.get(f"{voice_app.OLLAMA_URL}/api/tags")
                return proc
            except Exception:
                time.sleep(0.5)
        proc.terminate()
        raise RuntimeError("Failed to start Ollama server on 127.0.0.1:11435")


async def run_test() -> None:
    prompt = "Hello, what is the capital of Japan? Answer in one short sentence."
    print(f"1. Synthesizing user speech via Kokoro TTS: {prompt!r}")
    user_wav, tts_ms = voice_app.synthesize_wav_bytes(prompt, voice="af_heart")
    assert len(user_wav) > 1000, "Generated WAV is unexpectedly small"
    print(f"   -> Generated {len(user_wav)} bytes in {tts_ms:.1f} ms")

    print("2. Transcribing synthesized speech via faster-whisper STT...")
    transcript, stt_ms = voice_app.transcribe_audio_bytes(user_wav)
    print(f"   -> Transcript ({stt_ms:.1f} ms): {transcript!r}")
    assert "japan" in transcript.lower(), f"Expected 'Japan' in transcript, got {transcript!r}"

    print("3. Streaming LLM reply via Ollama + synthesizing response sentences...")
    messages = [
        {"role": "system", "content": voice_app.SYSTEM_PROMPT},
        {"role": "user", "content": transcript},
    ]
    sentences = []
    async for sentence in voice_app.stream_ollama_sentences(messages):
        sentences.append(sentence)
        reply_wav, reply_tts_ms = voice_app.synthesize_wav_bytes(sentence, voice="af_bella")
        assert len(reply_wav) > 1000
        print(f"   -> Sentence ({reply_tts_ms:.1f} ms TTS): {sentence!r}")

    full_reply = " ".join(sentences)
    assert "tokyo" in full_reply.lower(), f"Expected 'Tokyo' in reply, got {full_reply!r}"
    print("PASS: Full offline STT -> LLM -> TTS conversational loop verified!")


def main() -> None:
    proc = ensure_ollama()
    try:
        asyncio.run(run_test())
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
