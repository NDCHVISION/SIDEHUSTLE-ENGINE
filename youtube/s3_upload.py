"""
youtube/s3_upload.py
Uploads a video to S3 and returns a pre-signed URL for temporary public access.

This is used by upload_instagram.py so the Instagram Graph API can fetch the
video from a publicly accessible URL without needing a dedicated video host.

Required env vars (all optional — module skips gracefully when absent):
    AWS_ACCESS_KEY_ID
    AWS_SECRET_ACCESS_KEY
    AWS_S3_BUCKET          — bucket name (must exist, versioning optional)
    AWS_REGION             — e.g. "us-east-1" (defaults to "us-east-1")

Optional env vars:
    AWS_S3_PRESIGN_EXPIRY  — seconds the pre-signed URL stays valid (default: 3600)
    AWS_S3_PREFIX          — key prefix inside the bucket (default: "sidehustle-engine/videos")
"""

import os
from pathlib import Path
from typing import Optional


def upload_and_presign(video_path: str) -> Optional[str]:
    """
    Upload a local video file to S3 and return a pre-signed HTTPS URL.

    The URL is valid for AWS_S3_PRESIGN_EXPIRY seconds (default 1 hour), which
    is long enough for Instagram to transcode and publish the Reel.

    Args:
        video_path: Absolute or relative local path to the MP4 file.

    Returns:
        Pre-signed HTTPS URL string, or None if credentials are missing or
        the upload fails for any reason.
    """
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        print("[s3_upload] boto3 not installed — cannot upload to S3.")
        return None

    access_key = os.environ.get("AWS_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY", "").strip()
    bucket = os.environ.get("AWS_S3_BUCKET", "").strip()
    region = os.environ.get("AWS_REGION", "us-east-1").strip()
    expiry = int(os.environ.get("AWS_S3_PRESIGN_EXPIRY", "3600"))
    prefix = os.environ.get("AWS_S3_PREFIX", "sidehustle-engine/videos").strip("/")

    if not (access_key and secret_key and bucket):
        print("[s3_upload] AWS credentials or bucket not configured — skipping.")
        return None

    filename = Path(video_path).name
    s3_key = f"{prefix}/{filename}"

    try:
        s3 = boto3.client(
            "s3",
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        s3.upload_file(
            video_path,
            bucket,
            s3_key,
            ExtraArgs={"ContentType": "video/mp4"},
        )
        url: str = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": s3_key},
            ExpiresIn=expiry,
        )
        print(f"[s3_upload] Uploaded → s3://{bucket}/{s3_key}")
        print(f"[s3_upload] Pre-signed URL valid for {expiry}s.")
        return url
    except (BotoCoreError, ClientError) as exc:
        print(f"[s3_upload] Upload failed: {exc}")
        return None
    except Exception as exc:  # noqa: BLE001
        print(f"[s3_upload] Unexpected error during upload: {exc}")
        return None


def delete_from_s3(video_path: str) -> None:
    """
    Delete a previously uploaded video from S3. Non-fatal — errors are logged only.

    Call this after the Instagram Reel has been published to avoid accumulating
    stale video files in the bucket.

    Args:
        video_path: Local path whose filename matches the S3 key suffix.
    """
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        return

    access_key = os.environ.get("AWS_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY", "").strip()
    bucket = os.environ.get("AWS_S3_BUCKET", "").strip()
    region = os.environ.get("AWS_REGION", "us-east-1").strip()
    prefix = os.environ.get("AWS_S3_PREFIX", "sidehustle-engine/videos").strip("/")

    if not (access_key and secret_key and bucket):
        return

    filename = Path(video_path).name
    s3_key = f"{prefix}/{filename}"

    try:
        s3 = boto3.client(
            "s3",
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        s3.delete_object(Bucket=bucket, Key=s3_key)
        print(f"[s3_upload] Deleted s3://{bucket}/{s3_key}")
    except (BotoCoreError, ClientError) as exc:
        print(f"[s3_upload] S3 delete failed (non-fatal): {exc}")
    except Exception as exc:  # noqa: BLE001
        print(f"[s3_upload] Unexpected error during delete (non-fatal): {exc}")
