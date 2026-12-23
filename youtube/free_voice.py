"""
youtube/free_voice.py
Free narration for when ElevenLabs can't be used (credits spent, key refused, outage).

Kokoro-82M (Apache 2.0) runs on the build machine: no account, no per-character
cost. The model (about 350 MB) is downloaded only when this voice is needed and
checked against a pinned SHA-256.

Kokoro reads "$50,000" as "dollar fifty thousand" and "FDIC" as a word, so the
script is turned into its spoken form first, one written word at a time. That
keeps a link from every written word to its audio, which is what the synced
captions need (<voice>.mp3.words.json, the same file ElevenLabs timings go in).
"""

import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path

import requests

from media_quality import write_words_sidecar

MODEL_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
MODEL_FILES = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
# American voices only: the channels are US-based and target a US audience.
CHANNEL_VOICES = {"finance": "am_michael", "tech": "am_puck", "luxury": "am_fenrir"}
DEFAULT_VOICE = "am_michael"
SENTENCE_GAP = 0.22  # seconds of air between sentences

_engine = None


# ---------------------------------------------------------------------------
# Written form -> spoken form
# ---------------------------------------------------------------------------

_SPELL = {"FDIC", "NCUA", "IRA", "APR", "APY", "ETF", "HSA", "FSA", "RSU", "HYSA", "CD", "ACH", "SMS", "VPN",
          "USB", "GPS", "NFC", "QR", "MFA", "OTP", "SSN", "IRS", "SEC", "FTC", "CFPB", "DTI", "PMI", "LLC",
          "ATM", "TSA", "AI", "NDCH", "URL", "IP", "EV", "MSRP", "VIP", "US", "UK", "TV", "ID", "AGI", "WPA", "WPS", "AES", "TKIP", "PDF", "FAQ", "HOA", "RMD", "LTV", "BNPL", "EIN", "ITIN", "SSD"}
_FIXED = {"401(k)": "four oh one kay", "401k": "four oh one kay", "403(b)": "four oh three bee",
          "457(b)": "four fifty seven bee", "529": "five twenty nine", "1099": "ten ninety nine",
          "1040": "ten forty", "W-2": "W two", "W-4": "W four", "W-9": "W nine", "2FA": "two F eh",
          "eSIM": "ee sim", "24/7": "twenty four seven", "&": "and", "vs.": "versus", "vs": "versus",
          "AT&T": "eh T and T", "iOS": "eye O S", "HELOC": "hee lock", "w/": "with"}
_SCALE_WORDS = {"thousand", "million", "billion", "trillion"}
_SCALE_SUFFIX = {"k": "thousand", "m": "million", "b": "billion", "t": "trillion"}
_ADJ_BEFORE = {"a", "an", "the", "this", "that", "every", "each", "your", "my", "his", "her", "their", "our",
               "one", "another", "same", "first", "second", "any", "no"}
# After a dollar amount these mean it is a sum ("the $500 is gone"), not a label ("a $500 fee").
_NOT_NOUN = {"is", "was", "are", "were", "in", "on", "at", "of", "for", "to", "from", "with", "and", "or", "but",
             "a", "an", "the", "you", "they", "he", "she", "it", "we", "i", "per", "by", "if", "when", "that",
             "than", "then", "goes", "went", "comes", "came", "has", "had", "gets", "got", "can", "could", "will",
             "would", "doesn't", "didn't", "isn't", "wasn't", "just", "still", "every", "each", "into", "out",
             "over", "because", "so", "as", "up", "now", "left", "extra", "more", "once", "total", "before", "after"}
_PER = {"month": "a month", "mo": "a month", "year": "a year", "yr": "a year", "week": "a week", "day": "a day",
        "night": "a night", "hour": "an hour", "hr": "an hour", "person": "a person", "bag": "a bag"}
_EDGE = re.compile(r"^([\"'“‘(\[]*)(.*?)([\"'”’)\],.!?:;…]*)$", re.S)
_MONEY = re.compile(r"\$(\d[\d,]*)(\.\d+)?([KkMmBbTt])?(\+)?$")


def _core(token: str) -> tuple[str, str, str]:
    if token.rstrip(",.!?:;\"'”’") in _FIXED:  # keep the closing bracket of 401(k)
        core = token.rstrip(",.!?:;\"'”’")
        return "", core, token[len(core):]
    m = _EDGE.match(token)
    return (m.group(1), m.group(2), m.group(3)) if m else ("", token, "")


def _money(core: str, unit: str) -> str | None:
    m = _MONEY.match(core)
    if not m:
        return None
    whole, frac, suffix, plus = m.group(1).replace(",", ""), m.group(2) or "", m.group(3), m.group(4)
    if suffix:
        said = f"{whole}{frac} {_SCALE_SUFFIX[suffix.lower()]} {unit}"
    elif len(frac) == 3:  # cents
        cents = int(frac[1:])
        coins = f"{cents} {'cent' if cents == 1 else 'cents'}"
        if not int(whole):
            said = coins
        else:
            head = f"{whole} {'dollar' if int(whole) == 1 else 'dollars'}"
            said = head if not cents else f"{head} and {coins}"
    else:
        said = f"{whole}{frac} {'dollar' if whole == '1' and not frac else unit}"
    return said + (" or more" if plus else "")


def _year(core: str) -> str | None:
    m = re.fullmatch(r"(1[1-9]|20)(\d\d)(s?)", core)
    if not m or (m.group(1) == "20" and int(m.group(2)) < 10):
        return None
    if m.group(2) == "00":
        return f"{m.group(1)} hundred{m.group(3)}"
    return f"{m.group(1)} {'oh ' + m.group(2)[1] if m.group(2)[0] == '0' else m.group(2)}{m.group(3)}"


def spoken_words(tokens: list[str]) -> list[str]:
    """What the voice should say for each written word (same length as tokens)."""
    out: list[str] = []
    pending = ""  # "$2.5 million": the unit is said after the scale word
    for i, token in enumerate(tokens):
        lead, core, tail = _core(token)
        nxt = _core(tokens[i + 1])[1] if i + 1 < len(tokens) else ""
        prev = _core(tokens[i - 1])[1].lower() if i else ""

        def unit(after: str, closed: bool, before: str = prev) -> str:
            label = (before in _ADJ_BEFORE and not closed and after[:1].isalpha()
                     and after.lower() not in _NOT_NOUN)
            return "dollar" if label else "dollars"

        if pending and core.lower() in _SCALE_WORDS:
            said = f"{core} {unit(nxt, bool(tail), pending)}"
            pending = ""
            out.append(lead + said + tail)
            continue
        pending = ""
        said = core
        if core in _FIXED:
            said = _FIXED[core]
        elif core.startswith("$"):
            per = re.fullmatch(r"(\$[^/]+)/(\w+)", core)
            span = re.fullmatch(r"\$([\d,.]+)[-–]\$?([\d,.]+[KkMmBb]?)", core)
            if span:
                said = f"{span.group(1)} to {_money('$' + span.group(2), 'dollars')}"
            elif per:
                money = _money(per.group(1), "dollars")
                said = f"{money} {_PER.get(per.group(2).lower(), 'per ' + per.group(2))}" if money else core
            elif nxt.lower() in _SCALE_WORDS and not tail:
                said, pending = core[1:], prev or "-"
            else:
                said = _money(core, unit(nxt, bool(tail))) or core.replace("$", "")
        elif _year(core):
            said = _year(core)
        elif re.fullmatch(r"\d[\d,.]*[-–]\d[\d,.]*%?", core):
            said = re.sub(r"[-–]", " to ", core)
        elif re.fullmatch(r"\d{1,2}:\d\d", core):
            hour, minute = core.split(":")
            said = hour if minute == "00" else f"{hour} {'oh ' + minute[1] if minute[0] == '0' else minute}"
        elif re.fullmatch(r"\d+(\.\d+){2,}", core):  # an IP address or a version
            said = core.replace(".", " dot ")
        elif re.fullmatch(r"[A-Za-z]+(/[A-Za-z]+)+", core):
            said = core.replace("/", " ")
        elif re.fullmatch(r"#\d+", core):
            said = f"number {core[1:]}"
        else:
            m = re.fullmatch(r"([A-Z]{2,5})('s|’s|s)?(-.+)?", core)
            if m and m.group(1) in _SPELL:
                # A lone "A" is read as the article "uh"; "eh" comes out as the letter.
                said = (" ".join("eh" if c == "A" else c for c in m.group(1))
                        + ("'s" if m.group(2) else "") + (m.group(3) or "").replace("-", " "))
        out.append(lead + said.replace("—", ", ").replace("–", ", ") + tail)
    return out


def _sentences(tokens: list[str]) -> list[tuple[int, int]]:
    spans, start = [], 0
    for i, t in enumerate(tokens):
        if re.search(r"[.!?…][\"'”’)]*$", t) and t.lower() not in ("vs.", "mr.", "mrs.", "ms.", "dr.", "st.", "u.s."):
            spans.append((start, i + 1))
            start = i + 1
    if start < len(tokens):
        spans.append((start, len(tokens)))
    return spans


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

def _model_dir() -> Path:
    return Path(os.environ.get("KOKORO_DIR") or Path.home() / ".cache" / "ndch-kokoro")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _fetch_model() -> list[str]:
    folder = _model_dir()
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, want in MODEL_FILES.items():
        path = folder / name
        for attempt in range(3):
            if path.exists() and _sha256(path) == want:
                break
            part = path.with_suffix(".part")
            try:
                with requests.get(f"{MODEL_BASE}/{name}", stream=True, timeout=120) as r:
                    r.raise_for_status()
                    with part.open("wb") as f:
                        for block in r.iter_content(1 << 20):
                            f.write(block)
                part.replace(path)
            except (requests.RequestException, OSError) as exc:
                print(f"[free_voice] Download of {name} failed (try {attempt + 1}/3): {exc}")
        if not path.exists() or _sha256(path) != want:
            raise RuntimeError(f"free voice model {name} is missing or failed its checksum")
        paths.append(str(path))
    return paths


def _get_engine():
    global _engine
    if _engine is None:
        from kokoro_onnx import Kokoro
        _engine = Kokoro(*_fetch_model())
    return _engine


# ---------------------------------------------------------------------------
# Narration
# ---------------------------------------------------------------------------

def _pauses(audio, rate: int) -> tuple[float, float, list[tuple[float, float]]]:
    """(speech start, speech end, [(pause start, pause end), ...]) in seconds."""
    import numpy as np

    hop = int(rate * 0.01)
    frames = audio[: audio.size // hop * hop].reshape(-1, hop)
    loud = np.sqrt((frames ** 2).mean(axis=1)) if len(frames) else np.zeros(0)
    voiced = np.flatnonzero(loud > max(loud.max(initial=0) * 0.04, 1e-4))
    if not voiced.size:
        return 0.0, audio.size / rate, []
    gaps = [(a * 0.01 + 0.01, b * 0.01) for a, b in zip(voiced, voiced[1:]) if b - a >= 12]
    return voiced[0] * 0.01, voiced[-1] * 0.01 + 0.01, gaps


def _word_starts(audio, rate: int, spoken: list[str], engine) -> list[float]:
    """Start time of each word in one sentence, plus the end of the last.

    Kokoro gives no word times. The clauses are pinned to the pauses heard in the audio,
    then each clause is shared out by how long its words are to say.
    """
    weights = [len(re.sub(r"[\s,.;:!?]", "", engine.tokenizer.phonemize(s, "en-us"))) + 1.0 for s in spoken]
    first, last, gaps = _pauses(audio, rate)
    breaks = [i + 1 for i, s in enumerate(spoken[:-1]) if re.search(r"[,;:][\"'”’)]*$", s)]
    total, talk = sum(weights), (last - first) - sum(b - a for a, b in gaps)
    marks = [(0, first, first)]  # (word index, previous clause ends, this clause starts)
    for i in breaks:
        # Where this break should fall, counting the pauses already passed.
        done = sum(weights[:i]) / total * talk
        best = None
        for a, b in gaps:
            if a <= marks[-1][2]:
                continue
            passed = sum(y - x for x, y in gaps if y <= a)
            miss = abs((a - first - passed) - done)
            if miss < 0.6 and (best is None or miss < best[0]):
                best = (miss, a, b)
        if best:
            marks.append((i, best[1], best[2]))
    marks.append((len(spoken), last, last))
    starts: list[float] = []
    for (i, _, begin), (j, stop, _) in zip(marks, marks[1:]):
        at, step = begin, (stop - begin) / sum(weights[i:j])
        for w in weights[i:j]:
            starts.append(at)
            at += w * step
    return starts + [last]


def generate_free_voice(script: str, output_path: str, channel: str = "") -> str:
    """Narrate the script to an MP3 with word timings saved alongside. Raises on failure."""
    import numpy as np

    tokens = script.split()
    if not tokens:
        raise ValueError("free voice: empty script")
    engine = _get_engine()
    voice = CHANNEL_VOICES.get(channel.lower(), DEFAULT_VOICE)
    spoken = spoken_words(tokens)

    pieces, words, clock, rate = [], [], 0.0, 24000
    for start, end in _sentences(tokens):
        audio, rate = engine.create(" ".join(spoken[start:end]), voice=voice, speed=1.0, lang="en-us")
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if not audio.size:
            raise RuntimeError("free voice: a sentence came back silent")
        length = audio.size / rate
        starts = _word_starts(audio, rate, spoken[start:end], engine)
        words += [{"word": t, "start": round(clock + a, 3), "end": round(clock + b, 3)}
                  for t, a, b in zip(tokens[start:end], starts, starts[1:])]
        pieces += [audio, np.zeros(int(SENTENCE_GAP * rate), dtype=np.float32)]
        clock += length + int(SENTENCE_GAP * rate) / rate

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(np.concatenate(pieces[:-1]), -1, 1) * 32767).astype("<i2").tobytes()
    with tempfile.NamedTemporaryFile(suffix=".pcm") as raw:
        raw.write(pcm)
        raw.flush()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", raw.name,
                        "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(out)], check=True)
    write_words_sidecar(str(out), words)
    print(f"[free_voice] Kokoro ({voice}) audio + {len(words)} word timings → {out}")
    return str(out)
