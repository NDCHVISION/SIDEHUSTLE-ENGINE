"""
youtube/upload_instagram.py
Cross-posts a channel's Short to its Instagram account as a Reel.

Uses the Instagram API with Instagram Login (graph.instagram.com), set up Dec 6,
2026 for @ndchtech on the "NDCH DREAMFORGE ENGINE" Meta app:

  1. Put the MP4 on Vercel Blob under a random name (a short-lived public URL).
     Instagram Login can't take a direct (resumable) upload; Meta only allows
     that for apps on Facebook Login, so Meta must fetch the video by URL.
  2. Create a REELS container with that video_url.
  3. Poll the container until Instagram finishes processing it.
  4. Publish, read back the Reel's permalink, post the channel's first comment.
  5. Delete the blob, whatever happened (it only lives while Meta fetches it).

Needs BLOB_READ_WRITE_TOKEN (a public Vercel Blob store's read-write token).

Tokens: INSTAGRAM_ACCESS_TOKEN_{CHANNEL} seeds it. Instagram tokens last 60
days; youtube/instagram_token.py refreshes them weekly and keeps the newest one
in Upstash Redis, which this module reads first. A channel with no token is
skipped, so only channels with an Instagram account post there.

Per-channel settings live under `instagram:` in youtube/channels/<channel>.yaml
(hashtags, first_comment, enabled).
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import requests
import yaml

import instagram_token

API_VERSION = "v23.0"
GRAPH_BASE = f"https://graph.instagram.com/{API_VERSION}"
BLOB_API = "https://vercel.com/api/blob"   # @vercel/blob's API (packages/blob/src/helpers.ts)
BLOB_API_VERSION = "12"
BLOB_PREFIX = "ig-handoff"
REQUEST_TIMEOUT = 60
UPLOAD_TIMEOUT = 600
POLL_SECONDS = 10
POLL_MAX_SECONDS = 600
CAPTION_LIMIT = 2200
MAX_HASHTAGS = 5          # Instagram caps hashtags at 5 per post (2025 change)
CHANNELS_DIR = Path(__file__).parent / "channels"


def _channel_settings(channel: str) -> dict[str, Any]:
    try:
        cfg = yaml.safe_load((CHANNELS_DIR / f"{channel}.yaml").read_text()) or {}
    except Exception:  # noqa: BLE001
        return {}
    ig = cfg.get("instagram") or {}
    return ig if isinstance(ig, dict) else {}


def _no_em_dash(text: str) -> str:
    """House style: no em dashes in NDCH copy. 'a—b' -> 'a, b'; ' — ' -> ', '."""
    text = re.sub(r"\s*[\u2014\u2013]\s*", ", ", text)
    return re.sub(r",\s*([.,;:!?])", r"\1", text)


def build_caption(title: str, description: str, hashtags: list[str]) -> str:
    """Title line, description, then at most 5 hashtags. Never over 2,200 chars."""
    tags = []
    for t in hashtags or []:
        t = str(t).strip().lstrip("#")
        if t and f"#{t}".lower() not in (x.lower() for x in tags):
            tags.append(f"#{t}")
    tags = tags[:MAX_HASHTAGS]
    # Drop every hashtag the YouTube description carries (inline ones too, and
    # #Shorts), so only the channel's Instagram tags remain and the cap of 5 holds.
    desc = re.sub(r"(?<!\w)#\w+", "", description or "")
    desc = "\n".join(re.sub(r"[ \t]{2,}", " ", ln).rstrip() for ln in desc.splitlines())
    desc = re.sub(r"\n{3,}", "\n\n", desc).strip()
    title = (title or "").strip()
    parts = [p for p in ((title or "").strip(), desc) if p]
    if parts and parts[0] == desc:
        parts = [desc]
    body = "\n\n".join(dict.fromkeys(parts))
    tag_line = " ".join(tags)
    room = CAPTION_LIMIT - (len(tag_line) + 2 if tag_line else 0)
    body = body[:max(room, 0)].rstrip()
    body = _no_em_dash(body)
    return f"{body}\n\n{tag_line}".strip() if tag_line else body


def _err(resp: requests.Response) -> str:
    try:
        return str(resp.json().get("error", {}).get("message") or resp.text)[:300]
    except Exception:  # noqa: BLE001
        return resp.text[:300]


def _blob_token() -> str:
    """The Blob token, tolerating how it was pasted: quotes, spaces or the whole
    `BLOB_READ_WRITE_TOKEN="..."` line copied from Vercel's .env.local snippet."""
    raw = os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip()
    if raw.startswith("BLOB_READ_WRITE_TOKEN="):
        raw = raw.split("=", 1)[1]
    return raw.strip().strip('"').strip("'").strip()


def host_video(video_path: str, ttl_days: int = 1) -> str:
    """Upload the MP4 to Vercel Blob under a random name; returns its public URL.
    ttl_days: how long the blob may live if nobody deletes it (trial variants
    wait up to 3 days for their posting slot)."""
    token = _blob_token()
    if not token:
        raise RuntimeError("no BLOB_READ_WRITE_TOKEN: nowhere to host the video for Instagram")
    name = f"{BLOB_PREFIX}/{os.urandom(12).hex()}.mp4"
    with open(video_path, "rb") as fh:
        resp = requests.put(
            f"{BLOB_API}/",
            params={"pathname": name},
            headers={"authorization": f"Bearer {token}", "x-api-version": BLOB_API_VERSION,
                     "x-vercel-blob-access": "public", "x-content-type": "video/mp4",
                     "x-add-random-suffix": "1", "x-cache-control-max-age": "60",
                     "x-ttl-days": str(max(1, int(ttl_days)))},  # expires on its own even if the delete below fails
            data=fh,
            timeout=UPLOAD_TIMEOUT,
        )
    if not resp.ok:
        raise RuntimeError(f"blob upload failed ({resp.status_code}): {resp.text[:200]}")
    url = resp.json().get("url")
    if not url:
        raise RuntimeError("blob upload returned no url")
    return url


def unhost_video(url: str) -> None:
    """Delete the hosted copy. Never raises."""
    token = _blob_token()
    if not (url and token):
        return
    try:
        resp = requests.post(f"{BLOB_API}/delete", json={"urls": [url]},
                             headers={"authorization": f"Bearer {token}", "x-api-version": BLOB_API_VERSION},
                             timeout=REQUEST_TIMEOUT)
        if not resp.ok:
            print(f"[upload_instagram] Could not delete the hosted video (non-fatal): {resp.status_code}")
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] Could not delete the hosted video (non-fatal): {type(exc).__name__}")


TRIAL_STRATEGIES = ("MANUAL", "SS_PERFORMANCE")


class TrialUnavailable(RuntimeError):
    """Instagram refused the trial_params (account not eligible yet, or the API
    does not offer trials to it). The caller posts a normal Reel instead."""


def _create_container(ig_user_id: str, token: str, caption: str, video_url: str,
                      trial: str | None = None) -> str:
    data = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token,
    }
    if trial:
        if trial not in TRIAL_STRATEGIES:
            raise ValueError(f"trial must be one of {TRIAL_STRATEGIES}, not {trial!r}")
        # Trial Reel: shown to non-followers first, kept off the grid until it
        # graduates (Content Publishing API, Dec 2025). MANUAL = the owner taps
        # "Share to everyone"; SS_PERFORMANCE = Instagram shares it if it does well.
        data["trial_params"] = json.dumps({"graduation_strategy": trial})
        data.pop("share_to_feed")
    resp = requests.post(f"{GRAPH_BASE}/{ig_user_id}/media", data=data, timeout=REQUEST_TIMEOUT)
    if trial and not resp.ok:
        # Any refusal of a trial container is treated as "trials not available":
        # the caller retries once as a normal Reel, which surfaces a real error.
        raise TrialUnavailable(_err(resp))
    if not resp.ok:
        raise RuntimeError(f"container: {_err(resp)}")
    container_id = resp.json().get("id")
    if not container_id:
        raise RuntimeError(f"container: no id in {resp.json()}")
    return container_id


def _wait_until_ready(container_id: str, token: str, sleep=time.sleep) -> None:
    waited = 0
    while waited <= POLL_MAX_SECONDS:
        resp = requests.get(
            f"{GRAPH_BASE}/{container_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.ok:
            code = resp.json().get("status_code")
            if code == "FINISHED":
                return
            if code in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"processing {code}: {resp.json().get('status')}")
        sleep(POLL_SECONDS)
        waited += POLL_SECONDS
    raise RuntimeError(f"processing not finished after {POLL_MAX_SECONDS}s")


def _publish(ig_user_id: str, token: str, container_id: str) -> str:
    resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": container_id, "access_token": token},
        timeout=REQUEST_TIMEOUT,
    )
    if not resp.ok:
        raise RuntimeError(f"publish: {_err(resp)}")
    return str(resp.json().get("id") or "")


def permalink(media_id: str, token: str) -> str:
    try:
        resp = requests.get(f"{GRAPH_BASE}/{media_id}", params={"fields": "permalink", "access_token": token},
                            timeout=REQUEST_TIMEOUT)
        return str(resp.json().get("permalink") or "") if resp.ok else ""
    except Exception:  # noqa: BLE001
        return ""


def _first_comment(media_id: str, token: str, message: str) -> bool:
    if not (media_id and message):
        return False
    try:
        resp = requests.post(
            f"{GRAPH_BASE}/{media_id}/comments",
            data={"message": message, "access_token": token},
            timeout=REQUEST_TIMEOUT,
        )
        if not resp.ok:
            print(f"[upload_instagram] First comment failed (non-fatal): {_err(resp)}")
        return resp.ok
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] First comment failed (non-fatal): {exc}")
        return False


def publish_reel(channel: str, caption_text: str, *, video_path: str = "", video_url: str = "",
                 trial: str | None = None, first_comment: bool = True) -> dict[str, Any]:
    """Publish one Reel (optionally as a Trial Reel) from a local file or an
    already-hosted URL. ``caption_text`` is the finished caption.

    Returns {"media_id", "permalink"}. Raises on failure; raises TrialUnavailable
    when Instagram refuses trial_params. A file this function hosts is deleted
    afterwards; a URL passed in is left for the caller to delete.
    """
    token = instagram_token.get_token(channel)
    if not token:
        raise RuntimeError(f"no Instagram token for {channel}")
    hosted = ""
    try:
        ig_user_id = instagram_token.get_user_id(token)
        if not video_url:
            hosted = video_url = host_video(video_path)
        container_id = _create_container(ig_user_id, token, caption_text, video_url, trial=trial)
        print(f"[upload_instagram] Container {container_id}{' (trial ' + trial + ')' if trial else ''}; Instagram is fetching the video…")
        _wait_until_ready(container_id, token)
        media_id = _publish(ig_user_id, token, container_id)
    finally:
        if hosted:
            unhost_video(hosted)
    link = permalink(media_id, token)
    print(f"[upload_instagram] Published {'Trial ' if trial else ''}Reel media_id={media_id} channel={channel} permalink={link or '?'}")
    if first_comment:
        _first_comment(media_id, token, str(_channel_settings(channel).get("first_comment") or "").strip())
    return {"media_id": media_id, "permalink": link}


def upload_to_instagram(video_path: str, caption: str, channel: str, title: str = "") -> bool:
    """
    Post the video as a Reel on the channel's Instagram account.

    ``caption`` is the YouTube description; ``title`` (optional) leads the caption.
    Returns True when the Reel is published. Never raises.
    """
    settings = _channel_settings(channel)
    if settings.get("enabled") is False:
        print(f"[upload_instagram] Instagram disabled for {channel} — skipping.")
        return False

    token = instagram_token.get_token(channel)
    if not token:
        print(f"[upload_instagram] No Instagram token for {channel} — skipping.")
        return False

    hosted = ""
    try:
        ig_user_id = instagram_token.get_user_id(token)
        text = build_caption(title, caption, settings.get("hashtags") or [])
        hosted = host_video(video_path)
        container_id = _create_container(ig_user_id, token, text, hosted)
        print(f"[upload_instagram] Container {container_id}; Instagram is fetching the video…")
        _wait_until_ready(container_id, token)
        media_id = _publish(ig_user_id, token, container_id)
        link = permalink(media_id, token)
        print(f"[upload_instagram] Published Reel media_id={media_id} channel={channel} permalink={link or '?'}")
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] Instagram upload failed for {channel}: {exc}")
        return False
    finally:
        unhost_video(hosted)

    _first_comment(media_id, token, str(settings.get("first_comment") or "").strip())
    return True


def dry_check(channel: str, video_path: str) -> bool:
    """Every step up to publishing, then stop: token, account, Blob hosting, and
    Meta fetching + processing the video. Publishes nothing; deletes the blob."""
    token = instagram_token.get_token(channel)
    if not token:
        print(f"[check] FAIL: no Instagram token for {channel}")
        return False
    hosted = ""
    try:
        ig_user_id = instagram_token.get_user_id(token)
        print(f"[check] token OK, Instagram account id {ig_user_id}")
        hosted = host_video(video_path)
        print("[check] Vercel Blob hosting OK")
        container_id = _create_container(ig_user_id, token, "dry run (never published)", hosted)
        print(f"[check] container {container_id} created; waiting for Meta to fetch and process it")
        _wait_until_ready(container_id, token)
        print("[check] PASS: Meta fetched and processed the video. Not published (dry run).")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[check] FAIL: {exc}")
        return False
    finally:
        unhost_video(hosted)
        print("[check] hosted copy deleted")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Post one MP4 to a channel's Instagram as a Reel.")
    p.add_argument("channel")
    p.add_argument("video")
    p.add_argument("--title", default="")
    p.add_argument("--caption", default="")
    p.add_argument("--dry-check", action="store_true", help="every step except publishing")
    a = p.parse_args()
    if a.dry_check:
        raise SystemExit(0 if dry_check(a.channel, a.video) else 1)
    raise SystemExit(0 if upload_to_instagram(a.video, a.caption, a.channel, title=a.title) else 1)
