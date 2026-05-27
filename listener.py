"""
VoiceForge Listener — Real-time STT with global hotkey activation.

Press Ctrl+Shift+Space (configurable) to toggle recording.
Audio is captured, processed with VAD, and transcribed in real-time.
"""

import logging
import sys
import threading
import time
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# Terminal colors
try:
    from colorama import Fore, Style, init as colorama_init
    colorama_init()
except ImportError:
    class _NoColor:
        RED = GREEN = CYAN = YELLOW = MAGENTA = WHITE = BLUE = ""
        BRIGHT = RESET_ALL = DIM = ""
    Fore = Style = _NoColor()


BANNER = f"""{Fore.CYAN}
  ╔═══════════════════════════════════════════════════════════╗
  ║                                                           ║
  ║   ██╗   ██╗ ██████╗ ██╗ ██████╗███████╗                  ║
  ║   ██║   ██║██╔═══██╗██║██╔════╝██╔════╝                  ║
  ║   ██║   ██║██║   ██║██║██║     █████╗                    ║
  ║   ╚██╗ ██╔╝██║   ██║██║██║     ██╔══╝                    ║
  ║    ╚████╔╝ ╚██████╔╝██║╚██████╗███████╗                  ║
  ║     ╚═══╝   ╚═════╝ ╚═╝ ╚═════╝╚══════╝                  ║
  ║                                                           ║
  ║   {Fore.WHITE}VoiceForge — Real-Time Speech-to-Text Listener{Fore.CYAN}        ║
  ║                                                           ║
  ╚═══════════════════════════════════════════════════════════╝
{Style.RESET_ALL}"""


class Listener:
    """Real-time STT listener with global hotkey toggle."""

    def __init__(
        self,
        hotkey: str = "ctrl+shift+space",
        language: Optional[str] = None,
        model_size: str = "small",
    ):
        self.hotkey = hotkey
        self.language = language
        self.model_size = model_size

        self.is_recording = False
        self.is_running = True
        self.audio_buffer = []
        self.audio_lock = threading.Lock()

        # Engines (lazy loaded)
        self._stt = None
        self._vad = None

        # Audio config
        self.sample_rate = 16000
        self.chunk_duration = 0.5  # seconds
        self.chunk_samples = int(self.sample_rate * self.chunk_duration)
        self.silence_threshold = 2  # consecutive silent chunks before processing

    def _load_engines(self):
        """Load STT and VAD engines."""
        print(f"\n  {Fore.YELLOW}⏳ Loading STT model '{self.model_size}'...{Style.RESET_ALL}")

        from voiceforge.engine.stt import STTEngine
        from voiceforge.engine.vad import VADEngine

        self._stt = STTEngine(
            model_size=self.model_size,
            device="auto",
            language=self.language,
        )

        self._vad = VADEngine(threshold=0.5)

        # Warm up models
        print(f"  {Fore.YELLOW}⏳ Warming up models...{Style.RESET_ALL}")
        dummy = np.zeros(self.sample_rate, dtype=np.float32)
        self._stt.transcribe_buffer(dummy)
        print(f"  {Fore.GREEN}✅ Models loaded and ready!{Style.RESET_ALL}\n")

    def start(self):
        """Main entry point — start the listener."""
        print(BANNER)

        # Load engines
        self._load_engines()

        hotkey_display = self.hotkey.replace("+", " + ").title()
        print(f"  {Fore.GREEN}●{Style.RESET_ALL} Press {Fore.CYAN}{Style.BRIGHT}[ {hotkey_display} ]{Style.RESET_ALL} to start/stop recording")
        print(f"  {Fore.RED}●{Style.RESET_ALL} Press {Fore.CYAN}{Style.BRIGHT}[ Ctrl + C ]{Style.RESET_ALL} to exit")
        lang_display = self.language or "Auto-detect"
        print(f"  {Fore.BLUE}●{Style.RESET_ALL} Language: {Fore.YELLOW}{lang_display}{Style.RESET_ALL}")
        print(f"\n  {Style.DIM}{'─' * 55}{Style.RESET_ALL}\n")

        # Start hotkey listener
        self._start_hotkey_listener()

    def _start_hotkey_listener(self):
        """Start the global hotkey listener."""
        try:
            from pynput import keyboard

            # Parse hotkey
            hotkey_parts = self.hotkey.lower().replace(" ", "").split("+")
            keys = set()
            for part in hotkey_parts:
                if part == "ctrl":
                    keys.add(keyboard.Key.ctrl_l)
                elif part == "shift":
                    keys.add(keyboard.Key.shift)
                elif part == "alt":
                    keys.add(keyboard.Key.alt_l)
                elif part == "space":
                    keys.add(keyboard.Key.space)
                else:
                    keys.add(keyboard.KeyCode.from_char(part))

            current_keys = set()

            def on_press(key):
                current_keys.add(key)
                # Check for modifier match (handle left/right variants)
                matched = True
                for k in keys:
                    found = k in current_keys
                    if not found and hasattr(k, 'name'):
                        # Check right-side variants
                        name = k.name
                        if name == 'ctrl_l':
                            found = any(
                                getattr(ck, 'name', '') in ('ctrl_l', 'ctrl_r')
                                for ck in current_keys
                            )
                        elif name == 'shift':
                            found = any(
                                getattr(ck, 'name', '') in ('shift', 'shift_r')
                                for ck in current_keys
                            )
                        elif name == 'alt_l':
                            found = any(
                                getattr(ck, 'name', '') in ('alt_l', 'alt_r')
                                for ck in current_keys
                            )
                    if not found:
                        matched = False
                        break
                if matched:
                    self._on_hotkey()
                    current_keys.clear()

            def on_release(key):
                current_keys.discard(key)

            with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
                try:
                    listener.join()
                except KeyboardInterrupt:
                    self._shutdown()

        except ImportError:
            print(f"  {Fore.RED}Error: pynput not installed. Run: pip install pynput{Style.RESET_ALL}")
            sys.exit(1)
        except KeyboardInterrupt:
            self._shutdown()

    def _on_hotkey(self):
        """Handle hotkey press — toggle recording."""
        if self.is_recording:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self):
        """Start capturing audio."""
        if self.is_recording:
            return

        self.is_recording = True
        self.audio_buffer = []

        print(f"  {Fore.RED}🔴 RECORDING{Style.RESET_ALL}  Speak now...\n")

        # Start audio capture in background thread
        self._capture_thread = threading.Thread(target=self._capture_audio, daemon=True)
        self._capture_thread.start()

    def _stop_recording(self):
        """Stop recording and process remaining audio."""
        if not self.is_recording:
            return

        self.is_recording = False
        print(f"\n  {Fore.YELLOW}⏸️  STOPPED{Style.RESET_ALL}  Processing final audio...\n")

        # Process remaining buffer
        with self.audio_lock:
            if self.audio_buffer:
                audio = np.concatenate(self.audio_buffer)
                self.audio_buffer = []
                self._transcribe_and_print(audio, is_final=True)

        print(f"  {Fore.GREEN}✅ DONE{Style.RESET_ALL}\n")
        print(f"  {Style.DIM}{'─' * 55}{Style.RESET_ALL}\n")
        print(f"  {Fore.GREEN}●{Style.RESET_ALL} Ready — press hotkey to record again\n")

    def _capture_audio(self):
        """Capture audio from microphone in a background thread."""
        try:
            import sounddevice as sd

            silence_count = 0

            def audio_callback(indata, frames, time_info, status):
                if status:
                    logger.warning(f"Audio status: {status}")

                if not self.is_recording:
                    return

                chunk = indata[:, 0].copy().astype(np.float32)

                # VAD check
                try:
                    is_speech = self._vad.is_speech(chunk, self.sample_rate)
                except Exception:
                    is_speech = True

                with self.audio_lock:
                    if is_speech:
                        nonlocal silence_count
                        silence_count = 0
                        self.audio_buffer.append(chunk)
                    else:
                        silence_count += 1
                        if self.audio_buffer:
                            self.audio_buffer.append(chunk)

                        # If enough silence and we have speech, transcribe
                        if silence_count >= self.silence_threshold and self.audio_buffer:
                            audio = np.concatenate(self.audio_buffer)
                            self.audio_buffer = []
                            silence_count = 0

                            # Transcribe in separate thread
                            threading.Thread(
                                target=self._transcribe_and_print,
                                args=(audio, False),
                                daemon=True,
                            ).start()

            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
                blocksize=self.chunk_samples,
                callback=audio_callback,
            ):
                while self.is_recording:
                    time.sleep(0.1)

        except ImportError:
            print(f"  {Fore.RED}Error: sounddevice not installed. Run: pip install sounddevice{Style.RESET_ALL}")
        except Exception as e:
            print(f"  {Fore.RED}Audio capture error: {e}{Style.RESET_ALL}")

    def _transcribe_and_print(self, audio: np.ndarray, is_final: bool = False):
        """Transcribe audio and print results."""
        if len(audio) < self.sample_rate * 0.3:
            return

        segments = self._stt.transcribe_buffer(audio)

        for seg in segments:
            text = seg.text.strip()
            if not text:
                continue

            lang_tag = f" [{seg.language}]" if seg.language else ""

            if is_final:
                print(f"  {Fore.GREEN}█{Style.RESET_ALL} {Fore.WHITE}{Style.BRIGHT}{text}{Style.RESET_ALL}{Fore.BLUE}{lang_tag}{Style.RESET_ALL}")
            else:
                print(f"  {Fore.CYAN}▸{Style.RESET_ALL} {text}{Fore.BLUE}{lang_tag}{Style.RESET_ALL}")

    def _shutdown(self):
        """Clean shutdown."""
        self.is_running = False
        self.is_recording = False
        print(f"\n  {Fore.YELLOW}Shutting down VoiceForge...{Style.RESET_ALL}")
        sys.exit(0)
