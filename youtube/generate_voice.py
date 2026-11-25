"""
youtube/generate_voice.py
Text-to-speech using ElevenLabs (primary) with gTTS fallback.

Uses eleven_multilingual_v2 (ElevenLabs' highest-quality narration model, the
same one DreamForge uses) via the with-timestamps endpoint, so word-level
timings are saved next to the audio (<voice>.mp3.words.json) for synced
captions. Falls back to the plain endpoint, then gTTS.
Voice settings are tuned per channel personality.
"""

import base64
import os
from pathlib import Path

import requests

from media_quality import word_timings_from_alignment, write_words_sidecar

ELEVENLABS_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
REQUEST_TIMEOUT = 90  # Turbo model is faster but keep generous timeout

# Highest-quality narration model (Turbo was the fast/cheap tier).
ELEVENLABS_MODEL = "eleven_multilingual_v2"

# Per-channel voice personality settings
# stability:        0.0 (expressive/variable) → 1.0 (consistent/robotic)
# similarity_boost: how closely to match the cloned voice
# style:            0.0 (neutral) → 1.0 (exaggerated style)
# use_speaker_boost: ElevenLabs AI enhancement — always True for best quality
CHANNEL_VOICE_SETTINGS: dict[str, dict] = {
    "finance": {
        # Authoritative, confident, measured — sounds like a financial expert
        "stability": 0.65,
        "similarity_boost": 0.80,
        "style": 0.20,
        "use_speaker_boost": True,
    },
    "tech": {
        # Energetic, enthusiastic, clear — sounds like an excited tech creator
        "stability": 0.55,
        "similarity_boost": 0.75,
        "style": 0.45,
        "use_speaker_boost": True,
    },
    "luxury": {
        # Smooth, aspirational, polished — sounds premium and confident
        "stability": 0.68,
        "similarity_boost": 0.82,
        "style": 0.30,
        "use_speaker_boost": True,
    },
}

# Default if channel not in map
DEFAULT_VOICE_SETTINGS = {
    "stability": 0.60,
    "similarity_boost": 0.78,
    "style": 0.30,
    "use_speaker_boost": True,
}


def _generate_elevenlabs(
    script: str,
    voice_id: str,
    output_path: str,
    channel: str = "",
) -> str:
    """Generate voice audio with ElevenLabs (word timings saved alongside when available)."""
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("ELEVENLABS_API_KEY not set.")
    if not voice_id:
        raise ValueError("voice_id must not be empty for ElevenLabs.")

    voice_settings = CHANNEL_VOICE_SETTINGS.get(channel.lower(), DEFAULT_VOICE_SETTINGS)

    url = f"{ELEVENLABS_BASE}/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": script,
        "model_id": ELEVENLABS_MODEL,
        "voice_settings": voice_settings,
    }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    # Preferred: with-timestamps → audio + character alignment for synced captions.
    try:
        ts_resp = requests.post(
            f"{url}/with-timestamps",
            json=payload,
            headers={**headers, "Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        ts_resp.raise_for_status()
        data = ts_resp.json()
        out.write_bytes(base64.b64decode(data["audio_base64"]))
        words = word_timings_from_alignment(data.get("alignment") or data.get("normalized_alignment"))
        if words:
            write_words_sidecar(str(out), words)
        print(f"[generate_voice] ElevenLabs ({ELEVENLABS_MODEL}) audio + {len(words)} word timings → {out}")
        return str(out)
    except Exception as exc:  # noqa: BLE001
        print(f"[generate_voice] with-timestamps failed ({exc}); using plain endpoint")

    resp = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    out.write_bytes(resp.content)
    print(f"[generate_voice] ElevenLabs ({ELEVENLABS_MODEL}) audio saved → {out}")
    return str(out)


def _generate_gtts(script: str, output_path: str) -> str:
    """Generate voice audio using gTTS as fallback."""
    from gtts import gTTS  # type: ignore[import]

    tts = gTTS(text=script, lang="en", slow=False)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tts.save(str(out))
    print(f"[generate_voice] gTTS fallback audio saved → {out}")
    return str(out)


def generate_voice(
    script: str,
    voice_id: str,
    output_path: str,
    channel: str = "",
) -> str:
    """
    Generate a voiceover MP3 from a script.

    Tries ElevenLabs Turbo v2.5 first.
    Falls back to gTTS on any failure.

    Args:
        script:       Plain-text script to convert to speech.
        voice_id:     ElevenLabs voice ID (empty means gTTS, allowed only when
                      VOICE_MODE is not premium).
        output_path:  Destination file path for the MP3.
        channel:      Channel name for per-channel voice tuning ("finance", "tech", "luxury").

    Returns:
        Absolute path to the generated MP3 file.
    """
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    premium = os.environ.get("VOICE_MODE", "premium").strip().lower() == "premium"

    if api_key and voice_id:
        try:
            return _generate_elevenlabs(script, voice_id, output_path, channel)
        except Exception as exc:  # noqa: BLE001
            if premium:
                # Quality rule: in premium mode a robotic gTTS voice is never published.
                # Failing here skips this channel's upload for the day instead.
                raise RuntimeError(
                    f"ElevenLabs failed in premium mode; not falling back to gTTS: {exc}"
                ) from exc
            print(f"[generate_voice] ElevenLabs failed: {exc}. Falling back to gTTS…")
    elif premium:
        # Same rule when the setup is incomplete: a missing key or a missing
        # voice id (e.g. an unset ELEVENLABS_VOICE_<CHANNEL> secret) used to
        # drop silently to gTTS and publish a robotic voice.
        missing = "ELEVENLABS_API_KEY" if not api_key else f"voice id for channel '{channel or '?'}'"
        raise RuntimeError(f"{missing} not set in premium mode; not falling back to gTTS.")

    return _generate_gtts(script, output_path)


def generate_voice_with_provenance(
    script: str,
    voice_id: str,
    output_path: str,
    channel: str = "",
    mode: str = "premium",
) -> tuple[str, str, "str | None"]:
    """
    Same ElevenLabs-first, gTTS-fallback behavior as generate_voice(), but
    returns real provenance instead of silently absorbing the decision:
    (output_path, provider_used, fallback_reason). provider_used is only
    ever "elevenlabs" when the ElevenLabs call actually succeeded — unlike
    generate_voice()'s caller-side callers previously having to *infer*
    which provider ran from input presence alone (wrong whenever
    ElevenLabs was attempted but failed inside the call), this reports
    what genuinely happened.

    fallback_reason is one of: None (elevenlabs succeeded, no fallback),
    "mode_not_premium" (V2 free-tier mode requested — not a failure),
    "missing_api_key", "missing_voice_id", or
    "elevenlabs_call_failed:<error>" (attempted, real exception).

    Purely additive — generate_voice() itself is completely unchanged and
    remains what youtube/pipeline.py (production) calls. This function
    exists for youtube/v2/providers.py's V2 wrapper only.
    """
    if mode != "premium":
        return _generate_gtts(script, output_path), "gtts", "mode_not_premium"

    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        return _generate_gtts(script, output_path), "gtts", "missing_api_key"
    if not voice_id:
        return _generate_gtts(script, output_path), "gtts", "missing_voice_id"

    try:
        path = _generate_elevenlabs(script, voice_id, output_path, channel)
        return path, "elevenlabs", None
    except Exception as exc:  # noqa: BLE001
        print(f"[generate_voice] ElevenLabs failed: {exc}. Falling back to gTTS…")
        return _generate_gtts(script, output_path), "gtts", f"elevenlabs_call_failed:{exc}"


if __name__ == "__main__":
    import sys

    test_script = (
        "Most people with a savings account are unknowingly losing money every single month. "
        "The average big bank pays 0.4% interest — but inflation is running at 3%. "
        "That means your money loses purchasing power every year it sits there. "
        "High-yield savings accounts pay 4 to 5 percent — ten times more — with the exact same "
        "FDIC protection. Switching takes under ten minutes online. "
        "I use Marcus by Goldman Sachs — link in bio. Follow for more."
    )
    out = generate_voice(test_script, voice_id="", output_path="/tmp/test_voice.mp3", channel="finance")
    print(f"Output: {out}")
    sys.exit(0)
