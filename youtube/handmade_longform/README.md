# Hand-written long-form scripts

Scripts written in ChatGPT, with the pipeline's own long-form prompt, for when the
OpenAI API can't be used. One JSON file per video, under the channel's folder:

    youtube/handmade_longform/<channel>/<slug>.json

Keys: the same ones the script model returns (`title_a`, `title_b`, `description`,
`tags`, `sections` with `title`/`text`/`broll`, `thumbnail_texts`, `thumbnail_query`),
plus `channel` and `topic`. Each file must pass the same checks as a generated
script and already run 8+ minutes (about 1,450+ words), because the
deepen-and-revoice step needs the API.

Make one: Actions → "Long-form Video (private for review)" → Run workflow, with the
channel and `script_file` set to the file's path. It uploads PRIVATE like every
long-form; a person reviews and schedules it.
