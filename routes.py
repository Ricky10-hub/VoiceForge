"""
VoiceForge REST API Routes — Status, voices, languages, and file-based endpoints.
"""

import io
import logging
import time
from typing import Optional

import numpy as np
from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse

from voiceforge.config import config
from voiceforge.engine.audio import audio_to_wav_bytes

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)


# ── Supported languages (Whisper multilingual) ────────────────
SUPPORTED_LANGUAGES = [
    {"code": "auto", "name": "Auto-detect"},
    {"code": "en", "name": "English"},
    {"code": "hi", "name": "Hindi"},
    {"code": "ta", "name": "Tamil"},
    {"code": "te", "name": "Telugu"},
    {"code": "kn", "name": "Kannada"},
    {"code": "ml", "name": "Malayalam"},
    {"code": "bn", "name": "Bengali"},
    {"code": "gu", "name": "Gujarati"},
    {"code": "mr", "name": "Marathi"},
    {"code": "pa", "name": "Punjabi"},
    {"code": "ur", "name": "Urdu"},
    {"code": "es", "name": "Spanish"},
    {"code": "fr", "name": "French"},
    {"code": "de", "name": "German"},
    {"code": "ja", "name": "Japanese"},
    {"code": "zh", "name": "Chinese"},
    {"code": "ko", "name": "Korean"},
    {"code": "ar", "name": "Arabic"},
    {"code": "ru", "name": "Russian"},
    {"code": "pt", "name": "Portuguese"},
    {"code": "it", "name": "Italian"},
]


@router.get("/status")
async def get_status():
    """Server health and engine status."""
    from voiceforge.server.app import stt_engine, tts_engine, vad_engine

    return {
        "status": "ready",
        "version": "1.0.0",
        "stt": stt_engine.get_status() if stt_engine else {"loaded": False},
        "tts": tts_engine.get_status() if tts_engine else {"loaded": False},
        "vad": {"loaded": vad_engine.is_loaded if vad_engine else False},
        "config": {
            "sample_rate": config.SAMPLE_RATE,
            "chunk_duration_ms": config.CHUNK_DURATION_MS,
        },
    }


@router.get("/voices")
async def get_voices():
    """List available TTS voices."""
    from voiceforge.server.app import tts_engine

    voices = tts_engine.list_voices() if tts_engine else []
    return {"voices": voices, "default": config.TTS_VOICE}


@router.get("/languages")
async def get_languages():
    """List supported STT languages."""
    return {
        "languages": SUPPORTED_LANGUAGES,
        "default": config.STT_LANGUAGE,
    }


@router.post("/transcribe")
async def transcribe_file(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
):
    """
    Transcribe an uploaded audio file (non-streaming).

    Accepts WAV, MP3, FLAC, OGG files.
    """
    from voiceforge.server.app import stt_engine

    try:
        import soundfile as sf

        # Read uploaded file
        content = await file.read()
        buf = io.BytesIO(content)

        # Decode audio
        audio, sr = sf.read(buf, dtype="float32")

        # Ensure mono
        if audio.ndim == 2:
            audio = audio.mean(axis=1)

        # Resample to 16kHz if needed
        if sr != config.SAMPLE_RATE:
            from voiceforge.engine.audio import resample

            audio = resample(audio, sr, config.SAMPLE_RATE)

        # Transcribe
        start = time.time()
        segments = stt_engine.transcribe_buffer(audio, language=language)
        elapsed = time.time() - start

        results = [
            {
                "text": seg.text,
                "start": seg.start,
                "end": seg.end,
                "language": seg.language,
            }
            for seg in segments
        ]

        full_text = " ".join(seg.text for seg in segments)

        return {
            "text": full_text,
            "segments": results,
            "duration_seconds": len(audio) / config.SAMPLE_RATE,
            "processing_time": round(elapsed, 2),
            "language": segments[0].language if segments else "unknown",
        }

    except Exception as e:
        logger.error(f"File transcription failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)},
        )


@router.post("/synthesize")
async def synthesize_speech(
    text: str = Form(...),
    voice: str = Form("af_heart"),
    speed: float = Form(1.0),
):
    """
    Synthesize speech from text (non-streaming).

    Returns a WAV audio file.
    """
    from voiceforge.server.app import tts_engine

    try:
        start = time.time()
        audio = tts_engine.synthesize(text, voice=voice, speed=speed)
        elapsed = time.time() - start

        if len(audio) == 0:
            return JSONResponse(
                status_code=500,
                content={"error": "TTS produced no audio"},
            )

        # Convert to WAV bytes
        wav_bytes = audio_to_wav_bytes(audio, sample_rate=tts_engine.SAMPLE_RATE)

        logger.info(
            f"Synthesized {len(audio)/tts_engine.SAMPLE_RATE:.1f}s audio "
            f"in {elapsed:.2f}s"
        )

        return StreamingResponse(
            io.BytesIO(wav_bytes),
            media_type="audio/wav",
            headers={
                "Content-Disposition": "attachment; filename=voiceforge_output.wav",
                "X-Processing-Time": str(round(elapsed, 3)),
            },
        )

    except Exception as e:
        logger.error(f"Synthesis failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"error": str(e)},
        )
