"""
VoiceForge TTS Engine — Text-to-Speech using Kokoro TTS (82M).

High-quality, lightweight speech synthesis with streaming support
and multiple voice presets.
"""

import io
import logging
import time
from typing import Dict, Generator, List, Optional

import numpy as np
import torch

logger = logging.getLogger(__name__)

# Available Kokoro voices
KOKORO_VOICES = [
    {"id": "af_heart", "name": "Heart", "gender": "female", "accent": "American"},
    {"id": "af_bella", "name": "Bella", "gender": "female", "accent": "American"},
    {"id": "af_sarah", "name": "Sarah", "gender": "female", "accent": "American"},
    {"id": "af_nicole", "name": "Nicole", "gender": "female", "accent": "American"},
    {"id": "af_sky", "name": "Sky", "gender": "female", "accent": "American"},
    {"id": "am_adam", "name": "Adam", "gender": "male", "accent": "American"},
    {"id": "am_michael", "name": "Michael", "gender": "male", "accent": "American"},
    {"id": "bf_emma", "name": "Emma", "gender": "female", "accent": "British"},
    {"id": "bf_isabella", "name": "Isabella", "gender": "female", "accent": "British"},
    {"id": "bm_george", "name": "George", "gender": "male", "accent": "British"},
    {"id": "bm_lewis", "name": "Lewis", "gender": "male", "accent": "British"},
]


class TTSEngine:
    """
    Text-to-Speech engine wrapping Kokoro TTS.

    Features:
        - Lazy model loading
        - Multiple voice presets (male/female, American/British)
        - Speed control (0.5x – 2.0x)
        - Streaming chunk generation
        - 24kHz output sample rate
    """

    SAMPLE_RATE = 24000

    def __init__(self, lang_code: str = "a", voice: str = "af_heart"):
        """
        Initialize TTS engine.

        Args:
            lang_code: Language code ('a' = American English, 'b' = British English).
            voice: Voice ID from KOKORO_VOICES.
        """
        self.lang_code = lang_code
        self.voice = voice
        self._pipeline = None
        self._loaded = False
        logger.info(f"TTS Engine initialized: lang={lang_code}, voice={voice}")

    def _load_model(self) -> None:
        """Lazy-load the Kokoro TTS pipeline."""
        if self._loaded:
            return

        logger.info("Loading Kokoro TTS pipeline...")
        start = time.time()

        try:
            from kokoro import KPipeline

            self._pipeline = KPipeline(lang_code=self.lang_code)
            self._loaded = True
            elapsed = time.time() - start
            logger.info(f"Kokoro TTS loaded in {elapsed:.1f}s")
        except Exception as e:
            logger.error(f"Failed to load TTS model: {e}")
            raise RuntimeError(f"TTS model loading failed: {e}") from e

    def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
    ) -> np.ndarray:
        """
        Synthesize speech from text.

        Args:
            text: Input text to speak.
            voice: Voice ID override (None = use default).
            speed: Playback speed (0.5 – 2.0).

        Returns:
            Float32 numpy array of audio samples at 24kHz.
        """
        self._load_model()
        voice = voice or self.voice
        speed = max(0.5, min(2.0, speed))

        try:
            audio_parts = []
            generator = self._pipeline(text, voice=voice, speed=speed)

            for _graphemes, _phonemes, audio in generator:
                if audio is not None:
                    audio_parts.append(self._to_numpy(audio))

            if audio_parts:
                return np.concatenate(audio_parts).astype(np.float32)
            else:
                logger.warning("TTS produced no audio output")
                return np.array([], dtype=np.float32)

        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            raise RuntimeError(f"Speech synthesis failed: {e}") from e

    def synthesize_streaming(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
    ) -> Generator[np.ndarray, None, None]:
        """
        Generate speech in streaming chunks.

        Args:
            text: Input text.
            voice: Voice ID override.
            speed: Playback speed.

        Yields:
            Float32 numpy arrays of audio chunks.
        """
        self._load_model()
        voice = voice or self.voice
        speed = max(0.5, min(2.0, speed))

        try:
            generator = self._pipeline(text, voice=voice, speed=speed)

            for _graphemes, _phonemes, audio in generator:
                if audio is not None:
                    yield self._to_numpy(audio).astype(np.float32)

        except Exception as e:
            logger.error(f"TTS streaming failed: {e}")
            raise RuntimeError(f"Streaming synthesis failed: {e}") from e

    @staticmethod
    def _to_numpy(audio) -> np.ndarray:
        """Convert audio output to numpy array (handles both Tensor and ndarray)."""
        if isinstance(audio, torch.Tensor):
            return audio.detach().cpu().numpy()
        return np.asarray(audio)

    def set_voice(self, voice_id: str) -> None:
        """Change the active voice."""
        valid_ids = [v["id"] for v in KOKORO_VOICES]
        if voice_id not in valid_ids:
            raise ValueError(f"Unknown voice '{voice_id}'. Available: {valid_ids}")
        self.voice = voice_id
        logger.info(f"TTS voice changed to: {voice_id}")

    def list_voices(self) -> List[Dict]:
        """Return list of available voices."""
        return KOKORO_VOICES.copy()

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def get_status(self) -> dict:
        """Return engine status info."""
        return {
            "loaded": self._loaded,
            "voice": self.voice,
            "lang_code": self.lang_code,
            "sample_rate": self.SAMPLE_RATE,
            "available_voices": len(KOKORO_VOICES),
        }
