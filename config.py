"""
VoiceForge Configuration — Centralized settings with environment variable overrides.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


def _env(key: str, default, cast=str):
    """Read an environment variable with type casting."""
    val = os.environ.get(key)
    if val is None:
        return default
    if cast is bool:
        return val.lower() in ("1", "true", "yes")
    return cast(val)


@dataclass
class Config:
    """Application-wide configuration with sensible defaults."""

    # ── Server ──────────────────────────────────────────────
    HOST: str = _env("VOICEFORGE_HOST", "0.0.0.0")
    PORT: int = _env("VOICEFORGE_PORT", 8000, int)

    # ── STT Engine ──────────────────────────────────────────
    STT_MODEL: str = _env("VOICEFORGE_STT_MODEL", "small")
    STT_DEVICE: str = _env("VOICEFORGE_STT_DEVICE", "auto")
    STT_COMPUTE_TYPE: str = _env("VOICEFORGE_STT_COMPUTE_TYPE", "float16")
    STT_LANGUAGE: str = _env("VOICEFORGE_STT_LANGUAGE", "auto")

    # ── TTS Engine ──────────────────────────────────────────
    TTS_LANG: str = _env("VOICEFORGE_TTS_LANG", "a")
    TTS_VOICE: str = _env("VOICEFORGE_TTS_VOICE", "af_heart")
    TTS_SPEED: float = _env("VOICEFORGE_TTS_SPEED", 1.0, float)

    # ── Audio ───────────────────────────────────────────────
    SAMPLE_RATE: int = _env("VOICEFORGE_SAMPLE_RATE", 16000, int)
    TTS_SAMPLE_RATE: int = 24000  # Kokoro native rate
    CHUNK_DURATION_MS: int = _env("VOICEFORGE_CHUNK_DURATION_MS", 500, int)
    SILENCE_DURATION_MS: int = _env("VOICEFORGE_SILENCE_DURATION_MS", 1000, int)
    VAD_THRESHOLD: float = _env("VOICEFORGE_VAD_THRESHOLD", 0.5, float)
    BUFFER_MAX_SECONDS: float = 30.0  # Max audio buffer before forced transcription

    # ── CLI ─────────────────────────────────────────────────
    DEFAULT_HOTKEY: str = _env("VOICEFORGE_HOTKEY", "ctrl+shift+space")

    # ── Logging ─────────────────────────────────────────────
    LOG_LEVEL: str = _env("VOICEFORGE_LOG_LEVEL", "INFO")

    @property
    def chunk_samples(self) -> int:
        """Number of audio samples per chunk."""
        return int(self.SAMPLE_RATE * self.CHUNK_DURATION_MS / 1000)

    @property
    def silence_chunks(self) -> int:
        """Number of silent chunks before considering speech ended."""
        return max(1, self.SILENCE_DURATION_MS // self.CHUNK_DURATION_MS)


# Singleton config instance
config = Config()
