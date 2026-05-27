"""
VoiceForge Audio Utilities — Format conversion, buffering, and device management.
"""

import io
import logging
import struct
from typing import Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class AudioBuffer:
    """Thread-safe rolling audio buffer for streaming transcription."""

    def __init__(self, max_seconds: float = 30.0, sample_rate: int = 16000):
        self.sample_rate = sample_rate
        self.max_samples = int(max_seconds * sample_rate)
        self._buffer = np.array([], dtype=np.float32)

    def append(self, chunk: np.ndarray) -> None:
        """Append audio chunk to buffer, trimming if over max."""
        self._buffer = np.concatenate([self._buffer, chunk.astype(np.float32)])
        if len(self._buffer) > self.max_samples:
            self._buffer = self._buffer[-self.max_samples:]

    def get_audio(self) -> np.ndarray:
        """Return the current buffer contents."""
        return self._buffer.copy()

    def get_duration(self) -> float:
        """Return buffer duration in seconds."""
        return len(self._buffer) / self.sample_rate

    def clear(self) -> None:
        """Clear the buffer."""
        self._buffer = np.array([], dtype=np.float32)

    @property
    def is_empty(self) -> bool:
        return len(self._buffer) == 0

    def __len__(self) -> int:
        return len(self._buffer)


def pcm16_to_float32(pcm_bytes: bytes) -> np.ndarray:
    """Convert 16-bit PCM bytes to float32 numpy array in [-1, 1]."""
    samples = np.frombuffer(pcm_bytes, dtype=np.int16)
    return samples.astype(np.float32) / 32768.0


def float32_to_pcm16(audio: np.ndarray) -> bytes:
    """Convert float32 numpy array to 16-bit PCM bytes."""
    audio = np.clip(audio, -1.0, 1.0)
    pcm = (audio * 32767).astype(np.int16)
    return pcm.tobytes()


def float32_bytes_to_array(raw_bytes: bytes) -> np.ndarray:
    """Convert raw float32 bytes (from browser) to numpy array."""
    return np.frombuffer(raw_bytes, dtype=np.float32)


def resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Simple linear interpolation resampling."""
    if orig_sr == target_sr:
        return audio
    ratio = target_sr / orig_sr
    n_samples = int(len(audio) * ratio)
    indices = np.linspace(0, len(audio) - 1, n_samples)
    return np.interp(indices, np.arange(len(audio)), audio).astype(np.float32)


def ensure_mono(audio: np.ndarray) -> np.ndarray:
    """Convert stereo to mono by averaging channels."""
    if audio.ndim == 2:
        return audio.mean(axis=1).astype(np.float32)
    return audio


def normalize_audio(audio: np.ndarray) -> np.ndarray:
    """Normalize audio to [-1, 1] range."""
    peak = np.abs(audio).max()
    if peak > 0:
        return (audio / peak).astype(np.float32)
    return audio


def audio_to_wav_bytes(audio: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Convert float32 audio array to WAV file bytes."""
    audio = np.clip(audio, -1.0, 1.0)
    pcm = (audio * 32767).astype(np.int16)
    buf = io.BytesIO()

    # WAV header
    n_channels = 1
    sample_width = 2  # 16-bit
    data_size = len(pcm) * sample_width
    file_size = 36 + data_size

    buf.write(b'RIFF')
    buf.write(struct.pack('<I', file_size))
    buf.write(b'WAVE')
    buf.write(b'fmt ')
    buf.write(struct.pack('<I', 16))  # chunk size
    buf.write(struct.pack('<H', 1))   # PCM format
    buf.write(struct.pack('<H', n_channels))
    buf.write(struct.pack('<I', sample_rate))
    buf.write(struct.pack('<I', sample_rate * n_channels * sample_width))
    buf.write(struct.pack('<H', n_channels * sample_width))
    buf.write(struct.pack('<H', sample_width * 8))
    buf.write(b'data')
    buf.write(struct.pack('<I', data_size))
    buf.write(pcm.tobytes())

    return buf.getvalue()


def get_audio_devices() -> dict:
    """List available audio input/output devices."""
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        inputs = []
        outputs = []
        for i, d in enumerate(devices):
            info = {"id": i, "name": d["name"], "sample_rate": d["default_samplerate"]}
            if d["max_input_channels"] > 0:
                inputs.append(info)
            if d["max_output_channels"] > 0:
                outputs.append(info)
        return {"inputs": inputs, "outputs": outputs}
    except Exception as e:
        logger.warning(f"Could not enumerate audio devices: {e}")
        return {"inputs": [], "outputs": []}
