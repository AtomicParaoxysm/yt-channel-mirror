from __future__ import annotations

import logging
import os
import time

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


class QuotaExceededError(Exception):
    """Raised when the YouTube Data API daily quota (default 10,000 units,
    ~6 uploads/day since insert costs 1,600) has been used up. Not a fatal
    error -- the caller should wait for the next quota reset and retry."""


def _is_quota_exceeded(exc: HttpError) -> bool:
    if exc.resp.status != 403:
        return False
    try:
        content = exc.content.decode("utf-8") if isinstance(exc.content, bytes) else str(exc.content)
    except Exception:
        content = str(exc)
    return "quotaExceeded" in content or "dailyLimitExceeded" in content


def get_authenticated_service(client_secret_file: str, token_file: str):
    creds = None
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(client_secret_file):
                raise FileNotFoundError(
                    f"OAuth client secret file not found: {client_secret_file}\n"
                    "Create one in Google Cloud Console (APIs & Services > Credentials > "
                    "OAuth client ID > Desktop app) and point youtube_client_secret_file at it."
                )
            flow = InstalledAppFlow.from_client_secrets_file(client_secret_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w", encoding="utf-8") as f:
            f.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def upload_video(
    service,
    video_path: str,
    title: str,
    description: str,
    privacy_status: str,
    thumbnail_path: str | None = None,
) -> str:
    """Upload a video to the authenticated channel. Returns the new video id."""
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    retries = 0
    while response is None:
        try:
            status, response = request.next_chunk()
        except HttpError as exc:
            if _is_quota_exceeded(exc):
                raise QuotaExceededError("YouTube API daily quota exceeded") from exc
            if exc.resp.status in (500, 502, 503, 504) and retries < 5:
                retries += 1
                logger.warning("Upload chunk failed (%s), retrying (%d/5)", exc.resp.status, retries)
                time.sleep(2**retries)
                continue
            raise

    video_id = response["id"]
    logger.info("Uploaded to destination channel as video id %s", video_id)

    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            service.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(thumbnail_path)).execute()
        except HttpError as exc:
            logger.warning("Could not set thumbnail for %s: %s", video_id, exc)

    return video_id
