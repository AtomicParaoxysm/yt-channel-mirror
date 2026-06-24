from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass

from yt_dlp import YoutubeDL

logger = logging.getLogger(__name__)


@dataclass
class DownloadedVideo:
    video_path: str
    thumbnail_path: str | None
    description: str
    title: str
    upload_date: str
    dir_path: str


def download_video(url: str, video_id: str, work_dir: str) -> DownloadedVideo:
    """Download a single video plus its assets (thumbnail, description, subs)
    into its own subdirectory of work_dir, so the whole thing can be deleted
    as one unit once it's been mirrored.
    """
    video_dir = os.path.join(work_dir, video_id)
    os.makedirs(video_dir, exist_ok=True)

    outtmpl = os.path.join(video_dir, "%(id)s.%(ext)s")
    opts = {
        "outtmpl": outtmpl,
        "format": "bv*+ba/b",
        "merge_output_format": "mp4",
        "writethumbnail": True,
        "writedescription": True,
        "writeinfojson": True,
        "writesubtitles": True,
        "writeautomaticsub": False,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": False,
        "retries": 5,
    }

    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)

    video_path = None
    thumbnail_path = None
    for fname in os.listdir(video_dir):
        full = os.path.join(video_dir, fname)
        if fname.startswith(info["id"]):
            if fname.endswith((".jpg", ".jpeg", ".png", ".webp")):
                thumbnail_path = full
            elif fname.endswith((".mp4", ".mkv", ".webm")):
                video_path = full

    if not video_path:
        raise RuntimeError(f"Download for {video_id} completed but no video file was found in {video_dir}")

    return DownloadedVideo(
        video_path=video_path,
        thumbnail_path=thumbnail_path,
        description=info.get("description") or "",
        title=info.get("title") or video_id,
        upload_date=info.get("upload_date") or "",
        dir_path=video_dir,
    )


def cleanup(dir_path: str) -> None:
    """Delete a video's downloaded file(s) and assets after they've been mirrored."""
    if os.path.isdir(dir_path):
        shutil.rmtree(dir_path, ignore_errors=True)
        logger.info("Deleted local copy: %s", dir_path)
