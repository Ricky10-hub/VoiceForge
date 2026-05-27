"""
VoiceForge WebSocket Handlers — Real-time audio streaming for STT and TTS.

Protocol:
    STT (/ws/stt):
        Client → Server: binary Float32 PCM audio chunks (16kHz mono)
        Server → Client: JSON {"type": "partial"|"final", "text": "...", "language": "en"}

    TTS (/ws/tts):
        Client → Server: JSON {"text": "...", "voice": "af_heart", "speed": 1.0}
        Server → Client: JSON {"type": "info", "sample_rate": 24000}
                          then binary Float32 audio chunks
                          then JSON {"type": "done"}
"""

import asyncio
import json
import logging
import time
from typing import Optional

import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from voiceforge.config import config
from voiceforge.engine.audio import AudioBuffer, float32_bytes_to_array

router = APIRouter()
logger = logging.getLogger(__name__)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  STT WebSocket — Real-time Speech-to-Text
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.websocket("/ws/stt")
async def stt_websocket(websocket: WebSocket):
    """
    Real-time speech-to-text WebSocket endpoint.

    Receives audio chunks, applies VAD, buffers speech segments,
    and returns transcription results.
    """
    await websocket.accept()
    client_id = id(websocket)
    logger.info(f"STT WebSocket connected: client={client_id}")

    # Import engines from app module
    from voiceforge.server.app import stt_engine, vad_engine

    # Audio buffer for accumulating speech
    audio_buffer = AudioBuffer(
        max_seconds=config.BUFFER_MAX_SECONDS,
        sample_rate=config.SAMPLE_RATE,
    )

    # State tracking
    silence_count = 0
    is_speaking = False
    last_transcription_time = time.time()
    min_transcription_interval = 1.5  # seconds between transcriptions
    min_speech_duration = 0.5  # minimum speech to attempt transcription

    try:
        while True:
            # Receive binary audio data
            data = await websocket.receive_bytes()

            # Convert Float32 bytes to numpy array
            audio_chunk = float32_bytes_to_array(data)

            if len(audio_chunk) == 0:
                continue

            # Run VAD to check for speech
            try:
                speech_detected = vad_engine.is_speech(audio_chunk, config.SAMPLE_RATE)
            except Exception:
                # If VAD fails, assume speech
                speech_detected = True

            if speech_detected:
                silence_count = 0
                is_speaking = True
                audio_buffer.append(audio_chunk)

                # Send partial transcription periodically during speech
                now = time.time()
                buffer_duration = audio_buffer.get_duration()

                if (
                    buffer_duration >= min_speech_duration
                    and now - last_transcription_time >= min_transcription_interval
                ):
                    # Run transcription in a thread to avoid blocking
                    audio_data = audio_buffer.get_audio()
                    segments = await asyncio.to_thread(
                        stt_engine.transcribe_buffer, audio_data
                    )

                    if segments:
                        text = " ".join(seg.text for seg in segments)
                        lang = segments[0].language if segments else ""
                        await websocket.send_json(
                            {
                                "type": "partial",
                                "text": text,
                                "language": lang,
                                "timestamp": time.time(),
                            }
                        )
                    last_transcription_time = now

            else:
                silence_count += 1

                if is_speaking and silence_count >= config.silence_chunks:
                    # Speech ended — run final transcription
                    is_speaking = False

                    if audio_buffer.get_duration() >= min_speech_duration:
                        audio_data = audio_buffer.get_audio()
                        segments = await asyncio.to_thread(
                            stt_engine.transcribe_buffer, audio_data
                        )

                        if segments:
                            text = " ".join(seg.text for seg in segments)
                            lang = segments[0].language if segments else ""
                            await websocket.send_json(
                                {
                                    "type": "final",
                                    "text": text,
                                    "language": lang,
                                    "timestamp": time.time(),
                                }
                            )

                    # Reset for next utterance
                    audio_buffer.clear()
                    vad_engine.reset()
                    silence_count = 0
                    last_transcription_time = time.time()

                elif not is_speaking:
                    # Still in silence, don't buffer
                    pass
                else:
                    # Brief pause during speech — keep buffering
                    audio_buffer.append(audio_chunk)

    except WebSocketDisconnect:
        logger.info(f"STT WebSocket disconnected: client={client_id}")

        # Process any remaining audio
        if not audio_buffer.is_empty and audio_buffer.get_duration() >= min_speech_duration:
            try:
                audio_data = audio_buffer.get_audio()
                segments = await asyncio.to_thread(
                    stt_engine.transcribe_buffer, audio_data
                )
                if segments:
                    text = " ".join(seg.text for seg in segments)
                    lang = segments[0].language if segments else ""
                    await websocket.send_json(
                        {
                            "type": "final",
                            "text": text,
                            "language": lang,
                            "timestamp": time.time(),
                        }
                    )
            except Exception:
                pass

    except Exception as e:
        logger.error(f"STT WebSocket error: {e}", exc_info=True)
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TTS WebSocket — Real-time Text-to-Speech
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.websocket("/ws/tts")
async def tts_websocket(websocket: WebSocket):
    """
    Real-time text-to-speech WebSocket endpoint.

    Receives text and streams back audio chunks for playback.
    """
    await websocket.accept()
    client_id = id(websocket)
    logger.info(f"TTS WebSocket connected: client={client_id}")

    from voiceforge.server.app import tts_engine

    try:
        while True:
            # Receive text request
            raw = await websocket.receive_text()
            request = json.loads(raw)

            text = request.get("text", "").strip()
            voice = request.get("voice", config.TTS_VOICE)
            speed = float(request.get("speed", config.TTS_SPEED))

            if not text:
                await websocket.send_json(
                    {"type": "error", "message": "No text provided"}
                )
                continue

            logger.info(
                f"TTS request: voice={voice}, speed={speed}, "
                f"text_len={len(text)}, client={client_id}"
            )

            # Send info header
            await websocket.send_json(
                {
                    "type": "info",
                    "sample_rate": tts_engine.SAMPLE_RATE,
                }
            )

            # Stream audio chunks
            try:
                chunk_count = 0

                def _generate():
                    return list(
                        tts_engine.synthesize_streaming(text, voice=voice, speed=speed)
                    )

                audio_chunks = await asyncio.to_thread(_generate)

                for chunk in audio_chunks:
                    # Send as raw float32 bytes
                    await websocket.send_bytes(chunk.astype(np.float32).tobytes())
                    chunk_count += 1

                # Signal completion
                await websocket.send_json(
                    {"type": "done", "chunks": chunk_count}
                )

                logger.info(
                    f"TTS complete: {chunk_count} chunks sent, client={client_id}"
                )

            except Exception as e:
                logger.error(f"TTS generation failed: {e}")
                await websocket.send_json(
                    {"type": "error", "message": str(e)}
                )

    except WebSocketDisconnect:
        logger.info(f"TTS WebSocket disconnected: client={client_id}")
    except Exception as e:
        logger.error(f"TTS WebSocket error: {e}", exc_info=True)
