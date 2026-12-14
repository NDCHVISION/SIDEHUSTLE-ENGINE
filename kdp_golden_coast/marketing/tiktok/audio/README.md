# TikTok audio (narration + Suno bed)

Built Dec 14, 2026 for the Bessie Coleman video (`black-history-coloring-book-adults-tiktok-narrated.mp4`). Free route: no Suno download unlocks used.

## Music bed (Suno, owner's Premier account)

- Title "Color History Bed", v5.1, instrumental (lyrics left empty). Styles prompt:
  `instrumental, warm hopeful soul-gospel piano bed for spoken narration, soft strings, light brushed drums, upright bass, 78 BPM, steady and dignified, gentle swell, no vocals, no choir, no sudden drops, clean mix with space in the mids for a voice, documentary warmth`
- Takes: https://suno.com/song/6ac606f3-d59e-4d4d-ade7-2d9d297adad2 (used, take 1) and https://suno.com/song/eace2692-f4dc-4e80-8672-bf874c50ef25 (unused).
- `color-history-bed-take1-first27s.webm`: the first 27 s of take 1, recorded from Suno's player in Chrome (MediaRecorder, Opus 128 kbps) and moved here through GitHub's upload page, because the Suno CDN blocks the cloud workspace and downloads use limited unlocks.

## Narration

Piper TTS, voice `en_US-ryan-high`, length scale 0.92. Lines in `coleman_vo_lines.txt`, placed at 0.2, 4.1, 8.4, 14.0, 17.7 s.

## Mix

Bed from 0.3 s, volume 0.55, sidechain-ducked under the voice (threshold 0.03, ratio 6, attack 20 ms, release 350 ms), fade out from 20.0 s, then loudnorm to -14 LUFS, TP -1.5. Result: -13.8 LUFS integrated, bed about 9 dB under the voice between lines.
