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

## Word search video (Dec 15, 2026)

Same bed (take 1) and voice. Lines in `wordsearch_vo_lines.txt`, placed at 0.3, 8.3, 12.9, 16.9 s; the silent video's last frame is held 0.6 s so the call to action finishes (21.6 s total). Same duck and loudnorm chain. Result: -14.5 LUFS, peak -1.4 dBFS. Output `black-history-word-search-books-tiktok-narrated.mp4` (not committed; mp4s are gitignored). Cover: `covers/cover-word-search-challenge-mlk.png` via make_cover.py with AT/CROP/PW/TOP (see its docstring).

## Chisholm video (Dec 15, 2026)

Sign variant B (red sign, cream letters), chosen for feed contrast against her blue suit. Necklace fixed: pearl regions 187 and 193-197 had been left dark, so half the strand was cream and half dark; all now one cream. Lines in `chisholm_vo_lines.txt` at 0.2, 5.5, 8.4, 14.0, 17.7 s; same bed and chain. Result -13.8 LUFS, peak -1.3 dBFS. Rebuild: `SIGN=red SCENE=chisholm python marketing/tiktok/make_tiktok_bhc.py`.

## Tubman video (Dec 19, 2026)

First video with the payoff opening (`OPEN=payoff`). Lines in `tubman_vo_lines.txt` at 0.2, 1.9, 8.6, 14.0, 17.7 s (ends 1.65, 7.79, 13.77, 17.11, 20.82). Same bed (from 0.3 s, 0.55) and duck/loudnorm chain. Result -14.0 LUFS, peak -1.4 dBFS, 21.5 s, 1080x1920. Page colors: night sky, canopies and trunks masked by geometry (`trees` boxes; the outlines are open to the sky), lantern glass glowing, stars gold. Rebuild: `SCENE=tubman OPEN=payoff python marketing/tiktok/make_tiktok_bhc.py`.

## Morgan video (Dec 19, 2026)

Payoff opening. Lines in `morgan_vo_lines.txt` (0.2, 1.9, 8.6, 14.0, 17.7 s; last ends 20.7). Same bed and chain: -13.9 LUFS, peak -1.5 dBFS. Facade and car body filled by `polys` (outlines open to the sky). Rebuild: `SCENE=morgan OPEN=payoff python marketing/tiktok/make_tiktok_bhc.py`.
