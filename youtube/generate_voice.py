"""
youtube/generate_voice.py
Text-to-speech using ElevenLabs (primary) with gTTS fallback.
"""

import os
from pathlib import Path

import requests

ELEVENLABS_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
REQUEST_TIMEOUT = 60  # TTS can be slow


def _generate_elevenlabs(script: str, voice_id: str, output_path: str) -> str:
    """Generate voice audio using ElevenLabs API."""
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("ELEVENLABS_API_KEY not set.")
    if not voice_id:
        raise ValueError("voice_id must not be empty for ElevenLabs.")

    url = f"{ELEVENLABS_BASE}/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": script,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.8,
            "style": 0.3,
            "use_speaker_boost": True,
        },
    }

    resp = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(resp.content)
    print(f"[generate_voice] ElevenLabs audio saved → {out}")
    return str(out)


def _generate_gtts(script: str, output_path: str) -> str:
    """Generate voice audio using gTTS as fallback."""
    from gtts import gTTS  # type: ignore[import]

    tts = gTTS(text=script, lang="en", slow=False)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tts.save(str(out))
    print(f"[generate_voice] gTTS audio saved → {out}")
    return str(out)


def generate_voice(script: str, voice_id: str, output_path: str) -> str:
    """
    Generate a voiceover MP3 from a script.

    Tries ElevenLabs first (if ELEVENLABS_API_KEY is set and voice_id is provided).
    Falls back to gTTS on any failure.

    Args:
        script:      The plain-text script to convert to speech.
        voice_id:    ElevenLabs voice ID (can be empty — will trigger gTTS fallback).
        output_path: Destination file path for the MP3.

    Returns:
        Absolute path to the generated MP3 file.
    """
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()

    if api_key and voice_id:
        try:
            return _generate_elevenlabs(script, voice_id, output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[generate_voice] ElevenLabs failed: {exc}. Falling back to gTTS…")

    return _generate_gtts(script, output_path)


if __name__ == "__main__":
    import sys

    test_script = (
        "The one money habit that separates the rich from everyone else is simple: "
        "they pay themselves first. Before bills, before fun, before anything. "
        "Ten percent of every paycheck goes straight into an investment account. "
        "Not a savings account — an investment account. "
        "Do this for ten years and compound interest does the rest. "
        "Start with Acorns — get twenty dollars free when you invest your first five. "
        "Link in bio. Follow for more wealth hacks."
    )
    out = generate_voice(test_script, voice_id="", output_path="/tmp/test_voice.mp3")
    print(f"Output: {out}")
    sys.exit(0)
