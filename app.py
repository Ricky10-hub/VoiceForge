"""
VoiceForge Server — Main FastAPI application.

Serves the web frontend, REST API, and WebSocket endpoints
for real-time speech processing.
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from voiceforge.config import config
from voiceforge.engine.stt import STTEngine
from voiceforge.engine.tts import TTSEngine
from voiceforge.engine.vad import VADEngine

logger = logging.getLogger(__name__)

# ── Shared engine instances (initialized at startup) ─────────
stt_engine: STTEngine = None  # type: ignore
tts_engine: TTSEngine = None  # type: ignore
vad_engine: VADEngine = None  # type: ignore


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    global stt_engine, tts_engine, vad_engine

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL),
        format="%(asctime)s │ %(name)-20s │ %(levelname)-7s │ %(message)s",
        datefmt="%H:%M:%S",
    )

    logger.info("=" * 60)
    logger.info("  VoiceForge Server Starting...")
    logger.info("=" * 60)

    # Initialize engines
    logger.info("Initializing STT engine...")
    stt_engine = STTEngine(
        model_size=config.STT_MODEL,
        device=config.STT_DEVICE,
        compute_type=config.STT_COMPUTE_TYPE,
        language=config.STT_LANGUAGE if config.STT_LANGUAGE != "auto" else None,
    )

    logger.info("Initializing TTS engine...")
    tts_engine = TTSEngine(
        lang_code=config.TTS_LANG,
        voice=config.TTS_VOICE,
    )

    logger.info("Initializing VAD engine...")
    vad_engine = VADEngine(threshold=config.VAD_THRESHOLD)

    logger.info("All engines initialized (models load on first use)")
    logger.info(f"Server ready at http://{config.HOST}:{config.PORT}")
    logger.info("=" * 60)

    yield  # App is running

    # Shutdown
    logger.info("VoiceForge Server shutting down...")


# ── Create FastAPI app ────────────────────────────────────────
app = FastAPI(
    title="VoiceForge",
    description="Real-Time Speech-to-Text & Text-to-Speech Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS Middleware ───────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register routes and WebSocket handlers ────────────────────
from voiceforge.server.routes import router as api_router
from voiceforge.server.websocket import router as ws_router

app.include_router(api_router)
app.include_router(ws_router)

# ── Serve static web frontend ────────────────────────────────
WEB_DIR = Path(__file__).parent.parent / "web"
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="static")
    logger.info(f"Serving frontend from: {WEB_DIR}")
else:
    logger.warning(f"Web directory not found: {WEB_DIR}")
