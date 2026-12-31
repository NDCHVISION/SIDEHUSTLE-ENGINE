# Saved ChatGPT long-form scripts

Scripts drafted in ChatGPT with the pipeline's own long-form prompt, then edited and
fact-checked (each file's `source` field records what was checked), for when the OpenAI
API can't be used. Nothing here is written from scratch by a person.

When this folder has no unused script for a channel, the scheduled run uses the API
route instead: Perplexity research (`youtube/research.py`), a draft from the OpenAI
script model, then a revision pass (`revise_script` in `youtube/longform.py`) that audits
every claim against the research brief, tightens the first 15 seconds and the open loop,
keeps a retention rhythm through the body, and enforces the copy rules. If the revision
breaks any check, the draft is used unchanged. One JSON file per video, under the channel's folder:

    youtube/handmade_longform/<channel>/<slug>.json

Keys: the same ones the script model returns (`title_a`, `title_b`, `description`,
`tags`, `sections` with `title`/`text`/`broll`, `thumbnail_texts`, `thumbnail_query`),
plus `channel` and `topic`. Each file must pass the same checks as a generated
script and already run 8+ minutes (about 1,450+ words), because the
deepen-and-revoice step needs the API.

Make one: Actions → "Long-form Video (private for review)" → Run workflow, with the
channel and `script_file` set to the file's path. It uploads PRIVATE like every
long-form; a person reviews and schedules it.

## Rules for every long-form (from the Dec 3, 2026 review)

The owner rated *Luxury Handbags vs. Cars* (gxc8Ukp4vxo, public Dec 2) the best of the
first long-forms. These rules carry what worked in it into every new script, hand-written
or generated (`SYSTEM_PROMPT_LONGFORM` in `youtube/longform.py` says the same):

1. **Title is a question or head-to-head the viewer can picture.** "Luxury Handbags vs.
   Cars: Which Holds Value?" beats a list of three product names. Keep the search phrase
   in it, under 70 characters.
2. **Cover and title tell the same story.** The first `thumbnail_texts` option asks the
   video's question in 2 to 3 words ("BAG OR CAR?"): one hero object, the NDCH logo, no
   real brand marks.
3. **Open on something the viewer can see**: two things side by side, or a stake in their
   own money, address or belongings. Not a statistic about an agency, a state or an industry.
4. **One section explains the biggest number** in plain words ("What 282% Really Means").
5. **End the body with a test the viewer can run** before deciding ("A Practical Buying Test").
6. **Tight sections.** Every section teaches one thing; reach 8:00 with more specifics,
   never with padding.
7. **Copy rules:** no em dashes, never "noise" or "the work", no promises about how often
   videos come out, a short dark closing line ending with 💪, then 7 hashtags with the
   channel's own tag first (#NDCHFinance, #NDCHTech or #NDCHLuxury). US audience only.
8. **Audio:** -14 LUFS (±1), true peak at or under -1 dBTP. `youtube/final_qa.py` now
   fails the build if the peak is still over after its limiter and retries.

9. **From the Gemini review (Dec 30, 2026).** Say each step once. The first cover text is answered in
   the opening. Footage searches name what is really there, with the right time of day and era. Give
   menus, documents and lists a `graphics` entry (format in `youtube/screens.py`). A saved script that
   misses these still builds; the run prints a warning.

When a long-form is scheduled or goes public, add it to `docs/longform_releases.md`.
