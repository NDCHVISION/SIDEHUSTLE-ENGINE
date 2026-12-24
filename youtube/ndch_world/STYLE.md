# NDCH World: the house look for Blender scenes

Status: look approved by the owner Dec 24, 2026. Not used in any published video yet; first use waits for the Feb 4 verdict.
Test case: Jan 14, "What Happens Inside a Hotel When a Billionaire Checks In".

## The idea

A matte clay world at night, almost no color. When color shows up, it means something.

| Color | Hex | Job | Limit |
| --- | --- | --- | --- |
| Black | `#1A1A1A` | The world: walls, suits, streets, shadow. Clay values run lighter and darker around it | Most of every frame |
| Bone | `#F5F2EB` | What everyone can see: shirts, paper, trim, key tags, plain light | Supporting |
| Gold | `#C6A94F` | The planted detail: the one object or light the story comes back to | One gold source per shot |
| Crimson | `#DC143C` | The turn: the moment the viewer sees it differently | One sequence per video |

This follows the story rules in `youtube/longform.py`: gold is PLANT AND PAY OFF, crimson is ONE TURN.
If a script has no planted detail or no turn, fix the script before building scenes.

Skin is the only thing outside the four colors. It stays real and varied.

## Rules

1. **One subject.** If the frame needs a second look to find the point, simplify it.
2. **Matte world, one shiny thing.** Clay everywhere; polish is saved for the planted object, glass and cars.
3. **People stand, walk or work.** Upright and purposeful. No dancing, no soft poses. Mixed casting in every video.
4. **Light has a source.** A window, a door, a lamp. No glow without a reason.
5. **Slow camera.** Push, slide or crane, tied to the story beat. Transitions carry an object, a light or a direction across the cut.
6. **No text built into scenes.** Captions and headlines are set in code. No em dashes.
7. **No real brands, hotels or people** in the models.
8. Covers carry the NDCH mark, as on every channel.

## Technical

- Blender 5.3, Cycles, view transform **Standard**. AgX and Filmic wash out the gold and crimson.
- Gold *objects* use `#C6A94F`. Gold *light* uses the gel `#E2A33C`, because brand gold as light turns olive on black.
- `kit.finish()` adds the bloom, vignette and grain. Use it on every frame so shots match.
- Delivery: 1080p H.264 at 10 Mbps or more, audio at -14 LUFS, true peak at or below -1 dBTP.

```
pip install bpy opencv-python-headless      # Python 3.13
python youtube/ndch_world/hotel.py --shot keys --out keys.png --scale 50 --samples 24   # draft
python youtube/ndch_world/hotel.py --shot keys --out keys.png                           # full
```

## Shots built

| Shot | Beat | Color |
| --- | --- | --- |
| `arrival` | The hotel is asleep except one window | Gold |
| `corridor` | One door is open, and he already knows which | Gold |
| `keys` | Every key is on its hook except one | Gold bell planted, crimson turn |

## Rollout: keep it out of the January pilot

The pilot (`docs/channel_reviews/2026-12-23_longform_bend_pilot.md`) tests one thing: story format against the
explainer, read Feb 4. A new look on Jan 14, 21 or 28 would make that result unreadable.

1. **Now to Feb 4:** build and approve the look. Nothing published on the pilot videos.
2. **After the verdict:** if story format wins, the look is the next single change, on one Luxury long-form,
   with a change-log line in `docs/CADENCE_AND_TREND_RULES.md`.
3. **Mix, don't replace:** Blender scenes for the opening, the planted object and the turn. Footage carries the rest.
4. Finance and Tech wait until Luxury shows a result.

Look-test frames: `docs/ndch_world/`.

## Motion test: gold bell to missing key (Dec 24, 2026)

- `bell_to_key.py` renders 120 frames (`blender -b --factory-startup -P bell_to_key.py -- full`, beside `kit.py`
  and `hotel.py`, with a `frames/` folder). `finish_clip.py 0 120` adds motion blur and the house finish.
- Cost on the owner's Ryzen 7 8840HS, CPU and Radeon together: about 80 minutes for 5 seconds at 1080p.
- Lower the bloom to 0.25 when a crimson area fills much of the frame, or it drifts pink.
- Fast moves need motion blur. Without it a 50 px per frame glide stutters.

## Key-shot plan for the first video after Feb 4

The topic isn't chosen yet: it follows the pilot verdict. Whatever wins, the video gets four built shots, about
20 seconds in total, and footage carries the rest. At the measured rate that is roughly 5 to 6 hours of rendering, overnight.

| # | Where | Job | Color | Length |
| --- | --- | --- | --- | --- |
| 1 | First seconds | Set the place and the one thing that is off | Gold | 5 s |
| 2 | Early | Close on the planted detail | Gold | 4 s |
| 3 | The turn | Same place or object, seen differently | Crimson | 6 s |
| 4 | Last line | Back to the detail, now understood | Gold | 5 s |

Raise the bar before then:

- [ ] Real surface detail on hero objects: brushed metal, stone veining, wear, dust in the light.
- [ ] Sound: room tone, the bell, one low hit on the turn.
- [ ] Slower middle on camera moves, so the eye can count the keys.
- [ ] Better people, or keep them distant and from behind.
- [ ] Gather reference frames for the chosen topic before modeling.
