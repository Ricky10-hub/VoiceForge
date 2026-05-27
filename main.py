"""
VoiceForge CLI — Command-line entry point.

Usage:
    voiceforge serve   — Start the web server
    voiceforge listen  — Real-time STT with hotkey
    voiceforge speak   — Text-to-Speech
"""

import click
import logging


@click.group()
@click.version_option("1.0.0", prog_name="VoiceForge")
def cli():
    """VoiceForge — Real-Time Speech-to-Text & Text-to-Speech"""
    pass


@cli.command()
@click.option("--host", default="0.0.0.0", help="Server host")
@click.option("--port", default=8000, type=int, help="Server port")
@click.option("--model", default="small", help="Whisper model size (tiny/base/small/medium/large-v3)")
@click.option("--reload", is_flag=True, help="Enable auto-reload for development")
def serve(host, port, model, reload):
    """Start the VoiceForge web server."""
    import os
    os.environ["VOICEFORGE_STT_MODEL"] = model

    import uvicorn
    click.echo(click.style("\n  ╔═══════════════════════════════════════╗", fg="cyan"))
    click.echo(click.style("  ║        VoiceForge Server v1.0.0       ║", fg="cyan"))
    click.echo(click.style("  ╚═══════════════════════════════════════╝\n", fg="cyan"))
    click.echo(f"  Model:  {click.style(model, fg='yellow', bold=True)}")
    click.echo(f"  URL:    {click.style(f'http://{host}:{port}', fg='green', bold=True)}")
    click.echo()

    uvicorn.run(
        "voiceforge.server.app:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info",
    )


@cli.command()
@click.option("--hotkey", default="ctrl+shift+space", help="Hotkey to toggle recording")
@click.option("--language", default="auto", help="Transcription language (auto/en/hi/ta/...)")
@click.option("--model", default="small", help="Whisper model size")
def listen(hotkey, language, model):
    """Start real-time speech-to-text with hotkey activation."""
    from voiceforge.cli.listener import Listener

    listener = Listener(
        hotkey=hotkey,
        language=language if language != "auto" else None,
        model_size=model,
    )
    listener.start()


@cli.command()
@click.argument("text", required=False)
@click.option("--file", "-f", type=click.Path(exists=True), help="Read text from file")
@click.option("--voice", default="af_heart", help="Voice ID")
@click.option("--speed", default=1.0, type=float, help="Speech speed (0.5–2.0)")
@click.option("--output", "-o", type=click.Path(), help="Save audio to WAV file")
@click.option("--list-voices", is_flag=True, help="List available voices")
def speak(text, file, voice, speed, output, list_voices):
    """Convert text to speech."""
    from voiceforge.cli.speaker import Speaker

    speaker = Speaker(voice=voice, speed=speed)

    if list_voices:
        speaker.list_voices()
        return

    # Get text from argument or file
    if file:
        with open(file, "r", encoding="utf-8") as f:
            text = f.read()
    elif not text:
        click.echo(click.style("Error: Provide text as argument or use --file", fg="red"))
        raise SystemExit(1)

    if output:
        speaker.speak_to_file(text, output)
    else:
        speaker.speak(text)


def main():
    """Entry point for the CLI."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s │ %(name)-18s │ %(levelname)-7s │ %(message)s",
        datefmt="%H:%M:%S",
    )
    cli()


if __name__ == "__main__":
    main()
