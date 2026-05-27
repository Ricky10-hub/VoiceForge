"""
VoiceForge STT Engine — Real-time speech-to-text using faster-whisper.

Supports streaming transcription with VAD-based speech segmentation,
automatic language detection, and GPU acceleration.
"""

import logging
import time
from dataclasses import dataclass
from typing import Generator, List, Optional

import numpy as np
import torch

logger = logging.getLogger(__name__)


@dataclass
class TranscriptionSegment:
    """A single transcription segment with timing info."""
    text: str
    start: float
    end: float
    language: str = ""
    probability: float = 0.0


class STTEngine:
    """
    Speech-to-Text engine wrapping faster-whisper (CTranslate2).

    Features:
        - Lazy model loading with auto GPU/CPU detection
        - Configurable model sizes (tiny → large-v3)
        - Streaming-compatible buffer transcription
        - Integrated VAD for speech segmentation
        - Automatic and forced language modes
    """

    SUPPORTED_MODELS = ["tiny", "base", "small", "medium", "large-v3"]

    def __init__(
        self,
        model_size: str = "small",
        device: str = "auto",
        compute_type: str = "float16",
        language: Optional[str] = None,
    ):
        """
        Initialize the STT engine.

        Args:
            model_size: Whisper model size (tiny/base/small/medium/large-v3).
            device: "cuda", "cpu", or "auto" (auto-detect GPU).
            compute_type: Quantization type (float16/int8/float32).
            language: Force transcription language (None = auto-detect).
        """
        if model_size not in self.SUPPORTED_MODELS:
            raise ValueError(
                f"Model '{model_size}' not supported. Use: {self.SUPPORTED_MODELS}"
            )

        self.model_size = model_size
        self.compute_type = compute_type
        self.language = language
        self._model = None
        self._loaded = False

        # Resolve device
        if device == "auto":
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        # Adjust compute type for CPU
        if self.device == "cpu" and compute_type == "float16":
            self.compute_type = "int8"
            logger.info("CPU detected — switching compute_type to int8")

        logger.info(
            f"STT Engine initialized: model={model_size}, "
            f"device={self.device}, compute_type={self.compute_type}"
        )

    def _load_model(self) -> None:
        """Lazy-load the faster-whisper model."""
        if self._loaded:
            return

        logger.info(f"Loading faster-whisper model '{self.model_size}'...")
        start = time.time()

        try:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            self._loaded = True
            elapsed = time.time() - start
            logger.info(f"Model loaded in {elapsed:.1f}s")
        except Exception as e:
            logger.error(f"Failed to load STT model: {e}")
            raise RuntimeError(f"STT model loading failed: {e}") from e

    def transcribe_buffer(
        self,
        audio_data: np.ndarray,
        language: Optional[str] = None,
    ) -> List[TranscriptionSegment]:
        """
        Transcribe an audio buffer.

        Args:
            audio_data: Float32 numpy array of audio samples (16kHz mono).
            language: Override language for this call (None = use default).

        Returns:
            List of TranscriptionSegment objects.
        """
        self._load_model()

        lang = language or self.language
        if lang == "auto":
            lang = None

        try:
            segments_gen, info = self._model.transcribe(
                audio_data,
                language=lang,
                beam_size=5,
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                    speech_pad_ms=200,
                ),
            )

            detected_lang = info.language if info else ""

            results = []
            for seg in segments_gen:
                text = seg.text.strip()
                if text:
                    results.append(
                        TranscriptionSegment(
                            text=text,
                            start=seg.start,
                            end=seg.end,
                            language=detected_lang,
                            probability=seg.avg_logprob,
                        )
                    )

            return results

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return []

    def transcribe_streaming(
        self,
        audio_data: np.ndarray,
        language: Optional[str] = None,
    ) -> Generator[TranscriptionSegment, None, None]:
        """
        Generator-based streaming transcription — yields segments as found.

        Args:
            audio_data: Float32 numpy array.
            language: Override language.

        Yields:
            TranscriptionSegment objects one at a time.
        """
        self._load_model()

        lang = language or self.language
        if lang == "auto":
            lang = None

        try:
            segments_gen, info = self._model.transcribe(
                audio_data,
                language=lang,
                beam_size=5,
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                    speech_pad_ms=200,
                ),
            )

            detected_lang = info.language if info else ""

            for seg in segments_gen:
                text = seg.text.strip()
                if text:
                    yield TranscriptionSegment(
                        text=text,
                        start=seg.start,
                        end=seg.end,
                        language=detected_lang,
                        probability=seg.avg_logprob,
                    )

        except Exception as e:
            logger.error(f"Streaming transcription failed: {e}")

    def detect_language(self, audio_data: np.ndarray) -> str:
        """
        Detect the language of an audio sample.

        Args:
            audio_data: Float32 audio (at least 1 second recommended).

        Returns:
            ISO language code string (e.g., "en", "hi", "ta").
        """
        self._load_model()
        try:
            _, info = self._model.transcribe(
                audio_data[:16000 * 30],  # max 30 seconds
                language=None,
            )
            return info.language
        except Exception as e:
            logger.error(f"Language detection failed: {e}")
            return "unknown"

    def set_language(self, lang_code: Optional[str]) -> None:
        """Set the forced transcription language (None for auto-detect)."""
        self.language = lang_code
        logger.info(f"STT language set to: {lang_code or 'auto'}")

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def get_status(self) -> dict:
        """Return engine status info."""
        return {
            "loaded": self._loaded,
            "model": self.model_size,
            "device": self.device,
            "compute_type": self.compute_type,
            "language": self.language or "auto",
            "gpu_available": torch.cuda.is_available(),
            "gpu_name": (
                torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
            ),
        }
