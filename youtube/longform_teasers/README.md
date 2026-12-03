# Long-form teaser Shorts

One file per long-form, named by the long-form's video id. Each is a 30 to 45 second
Short on the long-form's own channel that ends by pointing to the full video.

- Facts come only from the long-form's own script (`source`); the tests check every figure.
- `publish_at_ct` is Central time and must be after the long-form goes public
  (`docs/longform_releases.md`). Upload refuses anything earlier.
- Copy rules: no em dashes, no "noise" or "the work", no hearts (💪 instead), no promises
  about how often videos come out, the channel hashtag first.

Build and review with the "Long-form teaser Shorts" workflow (mode `render`), then upload
the reviewed files with mode `upload` only after the owner says yes. After upload, set each
Short's related video to its long-form in YouTube Studio.
