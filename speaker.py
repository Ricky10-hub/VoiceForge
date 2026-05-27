"""
VoiceForge Speaker — CLI text-to-speech with playback and file saving.
"""

import sys
import time

import numpy as np

try:
    from colorama import Fore, Style, init as colorama_init
    colorama_init()
except ImportError:
    class _NoColor:
        RED = GREEN = CYAN = YELLOW = MAGENTA = WHITE = ""
        BRIGHT = RESET_ALL = DIM = ""
    Fore = Style = _NoColor()


class Speaker:
    """CLI text-to-speech tool."""

    def __init__(self, voice: str = "af_heart", speed: float = 1.0):
        self.voice = voice
        self.speed = speed
        self._engine = None

    def _load_engine(self):
        """Lazy-load the TTS engine."""
        if self._engine:
            return

        print(f"\n  {Fore.YELLOW}⏳ Loading TTS engine...{Style.RESET_ALL}")

        from voiceforge.engine.tts import TTSEngine
        self._engine = TTSEngine(voice=self.voice)

        print(f"  {Fore.GREEN}✅ TTS engine ready!{Style.RESET_ALL}\n")

    def speak(self, text: str):
        """Synthesize text and play through speakers."""
        self._load_engine()

        print(f"  {Fore.CYAN}🔊 Synthesizing speech...{Style.RESET_ALL}")
        print(f"  {Style.DIM}Text: \"{text[:80]}{'...' if len(text) > 80 else ''}\"{Style.RESET_ALL}")
        print(f"  {Style.DIM}Voice: {self.voice} | Speed: {self.speed}x{Style.RESET_ALL}\n")

        start = time.time()
        audio = self._engine.synthesize(text, speed=self.speed)
        elapsed = time.time() - start

        duration = len(audio) / self._engine.SAMPLE_RATE
        print(f"  {Fore.GREEN}✅ Generated {duration:.1f}s audio in {elapsed:.2f}s{Style.RESET_ALL}")
        print(f"  {Fore.CYAN}▶  Playing...{Style.RESET_ALL}\n")

        try:
            import sounddevice as sd
            sd.play(audio, samplerate=self._engine.SAMPLE_RATE)
            sd.wait()
            print(f"  {Fore.GREEN}✅ Playback complete!{Style.RESET_ALL}\n")
        except ImportError:
            print(f"  {Fore.RED}Error: sounddevice not installed. Run: pip install sounddevice{Style.RESET_ALL}")
        except Exception as e:
            print(f"  {Fore.RED}Playback error: {e}{Style.RESET_ALL}")

    def speak_to_file(self, text: str, output_path: str):
        """Synthesize text and save to WAV file."""
        self._load_engine()

        print(f"  {Fore.CYAN}🔊 Synthesizing to file...{Style.RESET_ALL}")
        print(f"  {Style.DIM}Text: \"{text[:80]}{'...' if len(text) > 80 else ''}\"{Style.RESET_ALL}")
        print(f"  {Style.DIM}Voice: {self.voice} | Speed: {self.speed}x{Style.RESET_ALL}")
        print(f"  {Style.DIM}Output: {output_path}{Style.RESET_ALL}\n")

        start = time.time()
        audio = self._engine.synthesize(text, speed=self.speed)
        elapsed = time.time() - start

        try:
            import soundfile as sf
            sf.write(output_path, audio, self._engine.SAMPLE_RATE)

            duration = len(audio) / self._engine.SAMPLE_RATE
            print(f"  {Fore.GREEN}✅ Saved {duration:.1f}s audio to: {output_path}{Style.RESET_ALL}")
            print(f"  {Style.DIM}Processing time: {elapsed:.2f}s{Style.RESET_ALL}\n")
        except ImportError:
            print(f"  {Fore.RED}Error: soundfile not installed. Run: pip install soundfile{Style.RESET_ALL}")
        except Exception as e:
            print(f"  {Fore.RED}File save error: {e}{Style.RESET_ALL}")

    def list_voices(self):
        """Print available voices in a formatted table."""
        from voiceforge.engine.tts import KOKORO_VOICES

        print(f"\n  {Fore.CYAN}{Style.BRIGHT}Available Voices{Style.RESET_ALL}")
        print(f"  {'─' * 55}")
        print(f"  {Fore.WHITE}{'ID':<16} {'Name':<12} {'Gender':<10} {'Accent':<12}{Style.RESET_ALL}")
        print(f"  {'─' * 55}")

        for v in KOKORO_VOICES:
            marker = f" {Fore.GREEN}◄{Style.RESET_ALL}" if v["id"] == self.voice else ""
            print(
                f"  {Fore.YELLOW}{v['id']:<16}{Style.RESET_ALL} "
                f"{v['name']:<12} "
                f"{v['gender']:<10} "
                f"{v['accent']:<12}"
                f"{marker}"
            )

        print(f"  {'─' * 55}")
        print(f"  {Style.DIM}Use --voice <ID> to select a voice{Style.RESET_ALL}\n")
