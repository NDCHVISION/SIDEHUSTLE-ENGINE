"""
youtube/generate_voice.py
Text-to-speech using ElevenLabs, with a free voice (Kokoro, youtube/free_voice.py)
when ElevenLabs can't be used: credits spent, key refused, outage.

VOICE_MODE: premium (default) = ElevenLabs, then the free voice; free = always the
free voice; anything else = the old gTTS path (V2 previews).

Uses eleven_multilingual_v2 (ElevenLabs' highest-quality narration model, the
same one DreamForge uses) via the with-timestamps endpoint, so word-level
timings are saved next to the audio (<voice>.mp3.words.json) for synced
captions.
Voice settings are tuned per channel personality.
"""

import base64
import os
from datetime import date, datetime, timezone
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


# Which voice made each file, and why ElevenLabs was given up on in this run.
_PROVIDERS: dict[str, str] = {}
_eleven_down = ""


def voice_provider(path: str) -> str:
    """"elevenlabs", "kokoro" or "gtts" for a file made in this run ("" if unknown)."""
    return _PROVIDERS.get(str(path), "")


def fallback_reason() -> str:
    """Why this run left ElevenLabs ("" if it didn't)."""
    return _eleven_down


def _free(script: str, output_path: str, channel: str) -> str:
    from free_voice import generate_free_voice

    try:
        out = generate_free_voice(script, output_path, channel)
    except Exception as exc:  # noqa: BLE001
        # Quality rule: robotic gTTS is never published. With both voices down, skip the video.
        why = f"ElevenLabs: {_eleven_down}; " if _eleven_down else ""
        raise RuntimeError(f"No usable voice ({why}free voice: {exc}); not falling back to gTTS.") from exc
    _PROVIDERS[out] = "kokoro"
    return out


def planned_voice(channel_config: dict, day: "date | None" = None) -> str:
    """"kokoro" or "elevenlabs": the voice this channel's Short should use today.

    Channel YAML `free_voice_alternate: true` puts the free voice on every other day (UTC),
    so both voices share the same weeks, look and topics and can be compared. Daily is on
    purpose: the 3D-object opening test (heroes.object_day) switches every two days, so each
    voice gets both openings.
    """
    if not channel_config.get("free_voice_alternate"):
        return "elevenlabs"
    day = day or datetime.now(timezone.utc).date()
    return "kokoro" if day.toordinal() % 2 == 0 else "elevenlabs"


def generate_voice(
    script: str,
    voice_id: str,
    output_path: str,
    channel: str = "",
    prefer_free: bool = False,
) -> str:
    """
    Generate a voiceover MP3 from a script and return its path.

    premium: ElevenLabs first. If it fails, the free Kokoro voice is used for the rest
    of the run (owner's decision, Dec 23, 2026: a spent ElevenLabs balance must not stop
    the channels). gTTS is never published. prefer_free (a voice-test day) tries the free
    voice first and ElevenLabs only if that fails. voice_provider(path) says which voice it was.
    """
    global _eleven_down
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    mode = os.environ.get("VOICE_MODE", "premium").strip().lower()

    if mode == "free":
        return _free(script, output_path, channel)
    if mode == "premium":
        if prefer_free:
            try:
                return _free(script, output_path, channel)
            except RuntimeError as exc:
                print(f"[generate_voice] Free voice failed on its test day ({exc}); trying ElevenLabs")
        if not _eleven_down:
            if not (api_key and voice_id):
                missing = "ELEVENLABS_API_KEY" if not api_key else f"voice id for channel '{channel or '?'}'"
                _eleven_down = f"{missing} not set"
            else:
                try:
                    out = _generate_elevenlabs(script, voice_id, output_path, channel)
                    _PROVIDERS[out] = "elevenlabs"
                    return out
                except Exception as exc:  # noqa: BLE001
                    _eleven_down = str(exc)[:200]
            print(f"[generate_voice] ElevenLabs unavailable ({_eleven_down}); using the free voice")
        return _free(script, output_path, channel)

    if api_key and voice_id:
        try:
            out = _generate_elevenlabs(script, voice_id, output_path, channel)
            _PROVIDERS[out] = "elevenlabs"
            return out
        except Exception as exc:  # noqa: BLE001
            print(f"[generate_voice] ElevenLabs failed: {exc}. Falling back to gTTS…")
    out = _generate_gtts(script, output_path)
    _PROVIDERS[out] = "gtts"
    return out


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

    generate_voice() is what youtube/pipeline.py (production) calls. This function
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
