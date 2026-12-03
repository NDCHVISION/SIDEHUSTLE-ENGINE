"""
youtube/final_qa.py

Last step before upload: set loudness to the platform target, then measure
the finished file and stop the upload if it is broken.

Loudness: YouTube turns anything louder than about -14 LUFS down and never
turns quieter audio up, and Instagram/TikTok land in the same place, so
every video is normalised to -14 LUFS integrated with a -1 dBTP true-peak
ceiling (two-pass ffmpeg loudnorm, video stream copied untouched).

Blocking problems (the upload is skipped and the run fails with the reason):
  * no video or no audio stream, or audio that is effectively silent
  * true peak still over -1 dBTP after the limiter and the trim retries
  * a Short that isn't vertical, or runs past 3:00 (the Shorts limit)
  * a long video under 8:00 (no mid-roll ads) or not horizontal
Warnings (logged and sent to Discord, the upload goes ahead):
  * the first frame is black, or the opening second barely moves
    (the opening frames decide whether a viewer swipes away)
  * loudness still off target after normalising

Needs only ffmpeg/ffprobe.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

TARGET_LUFS = -14.0
TARGET_TP = -1.0           # true-peak ceiling the finished file must meet
LOUDNORM_TP = -2.0         # what loudnorm aims for: the AAC encode adds up to ~1 dB of overs,
                           # so aiming at -1.0 left finished files at -0.1 to -0.8 dBTP
LIMITER_DBFS = -2.0        # sample-peak limiter after loudnorm, at the final 48 kHz rate
TRIM_HEADROOM_DB = 0.3     # extra margin when a retry turns the level down
TP_RETRIES = 2             # re-normalise from the original this many times before blocking
TARGET_LRA = 11.0
LUFS_TOLERANCE = 1.5
SILENT_LUFS = -40.0
SHORT_MAX_SECONDS = 180.0
LONG_MIN_SECONDS = 480.0
STILL_OPENING = 0.4        # mean pixel change (0-255) below this over the first second = "barely moves"
BLACK_FIRST_FRAME = 20.0   # mean luma (0-255) below this = black first frame


def _run(cmd: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


# ---------------------------------------------------------------------------
# Parsing (pure, unit-tested)
# ---------------------------------------------------------------------------

def parse_loudnorm_json(stderr: str) -> dict[str, float] | None:
    """The JSON block loudnorm prints with print_format=json (last one in stderr)."""
    blocks = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, flags=re.S)
    if not blocks:
        return None
    try:
        data = json.loads(blocks[-1])
        return {k: float(v) for k, v in data.items() if k != "normalization_type"}
    except (ValueError, TypeError):
        return None


def parse_ebur128_summary(stderr: str) -> dict[str, float | None]:
    """Integrated loudness, LRA and true peak from ffmpeg's ebur128 summary."""
    summary = stderr.rsplit("Summary:", 1)[-1] if "Summary:" in stderr else stderr

    def grab(label: str) -> float | None:
        m = re.search(rf"{label}:\s*(-?[\d.]+|-inf)\s*(LUFS|LU|dBFS)", summary)
        if not m:
            return None
        return float("-inf") if m.group(1) == "-inf" else float(m.group(1))

    return {"integrated_lufs": grab(r"\bI"), "lra": grab("LRA"), "true_peak": grab("Peak")}


def parse_yavg(stdout: str) -> list[float]:
    return [float(x) for x in re.findall(r"YAVG=([\d.]+)", stdout)]


def loudnorm_filter(measured: dict[str, float] | None) -> str:
    base = f"loudnorm=I={TARGET_LUFS}:TP={LOUDNORM_TP}:LRA={TARGET_LRA}"
    if not measured:
        return base  # one-pass (dynamic) fallback
    return (
        f"{base}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
    )


def problems(m: dict[str, Any], kind: str) -> tuple[list[str], list[str]]:
    """(blocking, warnings) for a measured file. kind is 'short' or 'long'."""
    block: list[str] = []
    warn: list[str] = []
    if not m.get("has_video"):
        block.append("no video stream")
    if not m.get("has_audio"):
        block.append("no audio stream")
    lufs = m.get("integrated_lufs")
    if m.get("has_audio") and lufs is not None and lufs < SILENT_LUFS:
        block.append(f"audio is effectively silent ({lufs:.1f} LUFS)")
    w, h, dur = m.get("width") or 0, m.get("height") or 0, m.get("duration") or 0.0
    if kind == "short":
        if w and h and h <= w:
            block.append(f"a Short must be vertical, got {w}x{h}")
        if dur > SHORT_MAX_SECONDS:
            block.append(f"runs {dur:.0f} s, past the 3:00 Shorts limit")
    else:
        if w and h and w <= h:
            block.append(f"a long video must be horizontal, got {w}x{h}")
        if dur and dur < LONG_MIN_SECONDS:
            block.append(f"runs {int(dur) // 60}:{int(dur) % 60:02d}, under the 8:00 needed for mid-roll ads")
    first = m.get("first_frame_luma")
    if first is not None and first < BLACK_FIRST_FRAME:
        warn.append(f"first frame is black (mean luma {first:.0f})")
    motion = m.get("opening_motion")
    if motion is not None and motion < STILL_OPENING:
        warn.append(f"opening second barely moves (change {motion:.2f})")
    if lufs is not None and lufs >= SILENT_LUFS and abs(lufs - TARGET_LUFS) > LUFS_TOLERANCE:
        warn.append(f"loudness {lufs:.1f} LUFS, target {TARGET_LUFS:.0f}")
    tp = m.get("true_peak")
    if tp is not None and tp > TARGET_TP:
        block.append(f"true peak {tp:.1f} dBTP, over the {TARGET_TP:.0f} dBTP ceiling")
    return block, warn


def tp_trim_db(true_peak: float | None, current_trim: float = 0.0) -> float:
    """How far to turn the level down on the next pass so the peak lands under the ceiling."""
    if true_peak is None or true_peak <= TARGET_TP:
        return current_trim
    return round(current_trim + (true_peak - TARGET_TP) + TRIM_HEADROOM_DB, 2)


def audio_chain(measured: dict[str, float] | None, trim_db: float = 0.0) -> str:
    """loudnorm, an optional fixed trim, then a sample-peak limiter at the final 48 kHz rate.

    loudnorm works at 192 kHz and its own limiter can still leave peaks over the
    ceiling once the file is resampled and AAC-encoded, so the limiter runs last.
    level=false keeps alimiter from auto-raising the output.
    """
    chain = loudnorm_filter(measured)
    if trim_db > 0:
        chain += f",volume=-{trim_db:.2f}dB"
    limit = round(10 ** (LIMITER_DBFS / 20), 4)
    return chain + f",aresample=48000,alimiter=limit={limit}:attack=1:release=50:level=false"



# ---------------------------------------------------------------------------
# ffmpeg steps
# ---------------------------------------------------------------------------

def normalize_loudness(src: str, dst: str, trim_db: float = 0.0) -> str:
    """Two-pass loudnorm to -14 LUFS / -1 dBTP, copying the video. Returns dst, or src on failure.

    trim_db turns the result down by that much more, for the true-peak retry.
    """
    try:
        first = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-vn",
                      "-af", f"loudnorm=I={TARGET_LUFS}:TP={LOUDNORM_TP}:LRA={TARGET_LRA}:print_format=json",
                      "-f", "null", "-"])
        measured = parse_loudnorm_json(first.stderr)
        if measured and measured.get("input_i", -99) < SILENT_LUFS:
            return src  # nothing to normalise; the check reports the silence
        out = _run(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-map", "0:a:0",
                    "-c:v", "copy", "-af", audio_chain(measured, trim_db), "-ar", "48000",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", dst])
        if out.returncode != 0 or not Path(dst).exists():
            print(f"[final_qa] Loudness pass failed (keeping original): {out.stderr[-300:]}")
            return src
        return dst
    except Exception as exc:  # noqa: BLE001
        print(f"[final_qa] Loudness pass failed (keeping original): {exc}")
        return src


def measure(path: str) -> dict[str, Any]:
    m: dict[str, Any] = {}
    probe = _run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path], timeout=60)
    info = json.loads(probe.stdout or "{}")
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    m["has_video"], m["has_audio"] = video is not None, audio is not None
    m["duration"] = float(info.get("format", {}).get("duration") or 0.0)
    if video:
        m["width"], m["height"] = int(video.get("width") or 0), int(video.get("height") or 0)
    if audio:
        m["audio_channels"] = int(audio.get("channels") or 0)
        loud = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn",
                     "-af", "ebur128=peak=true", "-f", "null", "-"])
        m.update(parse_ebur128_summary(loud.stderr))
    if video:
        frames = _run(["ffmpeg", "-hide_banner", "-v", "error", "-t", "1", "-i", path, "-an",
                       "-vf", "scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
                       "-f", "null", "-"], timeout=60)
        luma = parse_yavg(frames.stdout)
        m["first_frame_luma"] = luma[0] if luma else None
        diff = _run(["ffmpeg", "-hide_banner", "-v", "error", "-t", "1", "-i", path, "-an",
                     "-vf", "scale=160:-2,format=gray,tblend=all_mode=difference,signalstats,"
                            "metadata=print:key=lavfi.signalstats.YAVG:file=-",
                     "-f", "null", "-"], timeout=60)
        d = parse_yavg(diff.stdout)[1:]  # first blended frame has no predecessor
        m["opening_motion"] = round(sum(d) / len(d), 3) if d else None
    return m


def finish(path: str, kind: str) -> tuple[str, dict[str, Any], list[str]]:
    """Normalise loudness in place, measure, and check. Returns (path, measurements, warnings).

    Raises RuntimeError with the reasons when a blocking problem is found.
    """
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("[final_qa] ffmpeg/ffprobe not found; skipping final checks.")
        return path, {}, ["final checks skipped: ffmpeg not found"]
    src = Path(path)
    tmp = src.with_name(src.stem + ".lufs" + src.suffix)
    orig = src.with_name(src.stem + ".orig" + src.suffix)
    shutil.copyfile(src, orig)  # every retry starts again from the untouched render
    trim = 0.0
    try:
        for attempt in range(TP_RETRIES + 1):
            normalized = normalize_loudness(str(orig), str(tmp), trim)
            if normalized == str(tmp):  # keep the file name: it is the upload's keyword filename
                tmp.replace(src)
                normalized = path
            else:
                shutil.copyfile(orig, src)
                normalized = path
            m = measure(normalized)
            tp = m.get("true_peak")
            if tp is None or tp <= TARGET_TP or attempt == TP_RETRIES:
                break
            trim = tp_trim_db(tp, trim)
            print(f"[final_qa] true peak {tp} dBTP is over {TARGET_TP}; re-normalising {trim} dB lower")
    finally:
        orig.unlink(missing_ok=True)
    if trim:
        m["tp_trim_db"] = trim
    block, warn = problems(m, kind)
    lufs, tp = m.get("integrated_lufs"), m.get("true_peak")
    print(f"[final_qa] {Path(normalized).name}: {m.get('width')}x{m.get('height')}, "
          f"{m.get('duration', 0):.1f} s, {lufs} LUFS, {tp} dBTP, opening motion {m.get('opening_motion')}")
    if block:
        raise RuntimeError("final check failed: " + "; ".join(block))
    return normalized, m, warn


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Normalise loudness and check a finished video.")
    ap.add_argument("video")
    ap.add_argument("--kind", choices=["short", "long"], default="short")
    ap.add_argument("--measure-only", action="store_true", help="measure and check without writing a file")
    a = ap.parse_args()
    if a.measure_only:
        meas = measure(a.video)
        b, w = problems(meas, a.kind)
        print(json.dumps({"measurements": meas, "blocking": b, "warnings": w}, indent=2))
        raise SystemExit(1 if b else 0)
    final, meas, w = finish(a.video, a.kind)
    print(json.dumps({"final": final, "warnings": w}, indent=2))
