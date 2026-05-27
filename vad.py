"""
VoiceForge VAD — Voice Activity Detection using Silero VAD.

Filters silence from audio streams to reduce unnecessary processing
and prevent Whisper hallucinations on empty audio.
"""

import logging
from typing import Optional

import numpy as np
import torch

logger = logging.getLogger(__name__)


class VADEngine:
    """Voice Activity Detection engine wrapping Silero VAD."""

    def __init__(self, threshold: float = 0.5):
        """
        Initialize the VAD engine.

        Args:
            threshold: Speech probability threshold (0.0-1.0).
                       Higher = stricter (fewer false positives).
        """
        self.threshold = threshold
        self._model = None
        self._utils = None
        self._loaded = False
        logger.info(f"VAD Engine initialized (threshold={threshold})")

    def _load_model(self) -> None:
        """Lazy-load the Silero VAD model."""
        if self._loaded:
            return
        try:
            model, utils = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                force_reload=False,
                trust_repo=True,
            )
            self._model = model
            self._utils = utils
            self._loaded = True
            logger.info("Silero VAD model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Silero VAD: {e}")
            raise RuntimeError(f"VAD model loading failed: {e}") from e

    def get_speech_probability(
        self, audio_chunk: np.ndarray, sample_rate: int = 16000
    ) -> float:
        """
        Get the probability that the audio chunk contains speech.

        Args:
            audio_chunk: Float32 audio data, mono.
            sample_rate: Sample rate (must be 8000 or 16000 for Silero).

        Returns:
            Float probability between 0.0 and 1.0.
        """
        self._load_model()

        if sample_rate not in (8000, 16000):
            raise ValueError("Silero VAD requires 8000 or 16000 Hz sample rate")

        # Convert to torch tensor
        tensor = torch.from_numpy(audio_chunk.astype(np.float32))

        # Run inference
        with torch.no_grad():
            prob = self._model(tensor, sample_rate).item()

        return prob

    def is_speech(
        self, audio_chunk: np.ndarray, sample_rate: int = 16000
    ) -> bool:
        """
        Determine if the audio chunk contains speech.

        Args:
            audio_chunk: Float32 audio data, mono.
            sample_rate: Sample rate.

        Returns:
            True if speech is detected above the threshold.
        """
        prob = self.get_speech_probability(audio_chunk, sample_rate)
        return prob >= self.threshold

    def reset(self) -> None:
        """Reset the VAD model state (call between utterances)."""
        if self._model is not None:
            self._model.reset_states()

    @property
    def is_loaded(self) -> bool:
        return self._loaded
