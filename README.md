<div align="center">

# 🎙️ VoiceForge

### Real-Time Speech-to-Text & Text-to-Speech Platform

[![Python 3.9+](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Whisper](https://img.shields.io/badge/STT-faster--whisper-orange.svg)](https://github.com/SYSTRAN/faster-whisper)
[![Kokoro](https://img.shields.io/badge/TTS-Kokoro--82M-purple.svg)](https://huggingface.co/hexgrad/Kokoro-82M)

*Open-source speech processing powered by faster-whisper & Kokoro AI — transcribe, synthesize, and interact in real time.*

---

</div>

## ✨ Features

| Feature | Description |
|:---|:---|
| 🎤 **Real-Time STT** | Live speech-to-text with <500ms latency using faster-whisper |
| 🔊 **High-Quality TTS** | Natural speech synthesis with Kokoro TTS (82M parameters) |
| 🌐 **Web Interface** | Premium glassmorphic UI with waveform visualization |
| ⌨️ **CLI Tool** | Global hotkey (Ctrl+Shift+Space) for instant transcription |
| 🚀 **GPU Accelerated** | CUDA-optimized for NVIDIA GPUs with float16 inference |
| 🔇 **Smart VAD** | Silero VAD filters silence and prevents hallucinations |
| 🌏 **99 Languages** | Multilingual support including Hindi, Tamil, Telugu, and more |
| 🐳 **Docker Ready** | One-command deployment with Docker Compose |

## 🏗️ Architecture

```
┌──────────────────────┐     ┌──────────────────────┐
│   🌐 Web Frontend    │     │   ⌨️ CLI Tool        │
│  (HTML/CSS/JS)       │     │  (pynput + sounddev) │
└──────────┬───────────┘     └──────────┬───────────┘
           │ WebSocket (ws://)          │ Direct API
           ▼                            ▼
┌───────────────────────────────────────────────────┐
│              ⚡ FastAPI Server                     │
│  ┌─────────────┐  ┌──────────┐  ┌──────────────┐ │
│  │ WS /ws/stt  │  │ REST API │  │ WS /ws/tts   │ │
│  └──────┬──────┘  └────┬─────┘  └──────┬───────┘ │
│         │              │               │          │
│  ┌──────▼──────────────▼───────────────▼───────┐  │
│  │            AI Engine Layer                   │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │  │
│  │  │ STT      │ │ VAD      │ │ TTS          │ │  │
│  │  │ (Whisper)│ │ (Silero) │ │ (Kokoro 82M) │ │  │
│  │  └──────────┘ └──────────┘ └──────────────┘ │  │
│  └─────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- **Python** 3.9+
- **NVIDIA GPU** (recommended) with CUDA for acceleration
- **Microphone** for speech input

### 1. Clone & Install

```bash
git clone https://github.com/yourusername/voiceforge.git
cd voiceforge

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Install VoiceForge CLI
pip install -e .
```

### 2. Start the Web Server

```bash
voiceforge serve --model small --port 8000
```

Open **http://localhost:8000** in your browser.

### 3. Use the CLI Listener

```bash
# Real-time transcription with hotkey
voiceforge listen --model small --language auto

# Press Ctrl+Shift+Space to start/stop recording
```

### 4. Text-to-Speech

```bash
# Speak text aloud
voiceforge speak "Hello, welcome to VoiceForge!"

# Save to file
voiceforge speak "Hello world" --output output.wav --voice am_adam

# List available voices
voiceforge speak --list-voices
```

## 🐳 Docker Deployment

```bash
# CPU mode
docker-compose up -d

# GPU mode (requires NVIDIA Container Toolkit)
# Uncomment the voiceforge-gpu service in docker-compose.yml
docker-compose up -d voiceforge-gpu
```

## 🔧 Configuration

Configuration via environment variables or `.env` file:

```bash
cp .env.example .env
# Edit .env with your preferences
```

| Variable | Default | Description |
|:---|:---|:---|
| `VOICEFORGE_STT_MODEL` | `small` | Whisper model (tiny/base/small/medium/large-v3) |
| `VOICEFORGE_STT_DEVICE` | `auto` | Device (auto/cuda/cpu) |
| `VOICEFORGE_STT_COMPUTE_TYPE` | `float16` | Precision (float16/int8/float32) |
| `VOICEFORGE_TTS_VOICE` | `af_heart` | Default TTS voice |
| `VOICEFORGE_PORT` | `8000` | Server port |
| `VOICEFORGE_HOTKEY` | `ctrl+shift+space` | CLI recording hotkey |

## 📡 API Reference

### WebSocket Endpoints

**STT** — `ws://localhost:8000/ws/stt`
```
Client → Server: Binary Float32 PCM audio (16kHz mono)
Server → Client: {"type": "partial|final", "text": "...", "language": "en"}
```

**TTS** — `ws://localhost:8000/ws/tts`
```
Client → Server: {"text": "...", "voice": "af_heart", "speed": 1.0}
Server → Client: {"type": "info", "sample_rate": 24000}
                  Binary Float32 audio chunks
                  {"type": "done"}
```

### REST Endpoints

| Method | Endpoint | Description |
|:---|:---|:---|
| GET | `/api/status` | Server health and engine status |
| GET | `/api/voices` | List available TTS voices |
| GET | `/api/languages` | List supported STT languages |
| POST | `/api/transcribe` | Upload audio file for transcription |
| POST | `/api/synthesize` | Generate speech from text |

## 🗂️ Project Structure

```
voiceforge/
├── engine/          # AI/ML core
│   ├── stt.py       # faster-whisper STT engine
│   ├── tts.py       # Kokoro TTS engine
│   ├── vad.py       # Silero VAD
│   └── audio.py     # Audio utilities
├── server/          # FastAPI backend
│   ├── app.py       # Main application
│   ├── websocket.py # WebSocket handlers
│   └── routes.py    # REST API
├── cli/             # Command-line tool
│   ├── main.py      # CLI entry point
│   ├── listener.py  # Real-time STT
│   └── speaker.py   # TTS playback
└── web/             # Frontend
    ├── index.html
    ├── css/style.css
    └── js/          # App, STT, TTS, Visualizer
```

## 🌏 Supported Languages

VoiceForge supports **99 languages** via Whisper, with optimized support for Indic languages:

English • Hindi • Tamil • Telugu • Kannada • Malayalam • Bengali • Gujarati • Marathi • Punjabi • Urdu • Spanish • French • German • Japanese • Chinese • Korean • Arabic • Russian • Portuguese • Italian • and more...

## 🔮 Future Roadmap

- [ ] Fine-tuned Indic language models for higher accuracy
- [ ] Indic TTS with Piper voice models
- [ ] Intent recognition with local LLMs
- [ ] Speaker diarization (who's speaking)
- [ ] Real-time translation between languages
- [ ] Auto-punctuation and formatting
- [ ] SRT/VTT subtitle export
- [ ] Mobile-responsive PWA

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<div align="center">
<sub>Built with ❤️ using faster-whisper, Kokoro TTS, and FastAPI</sub>
</div>
