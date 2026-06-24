from __future__ import annotations

import logging
from dataclasses import dataclass

from yt_dlp import YoutubeDL

logger = logging.getLogger(__name__)

# Channel tabs that together cover regular uploads, shorts, and past
# livestream VODs. Each is listed separately because yt-dlp's combined
# channel URL doesn't reliably surface shorts/streams in one pass.
TABS = {
    "videos": "videos",
    "short": "shorts",
    "stream": "streams",
}


@dataclass
class DiscoveredVideo:
    video_id: str
    title: str
    url: str
    kind: str
    upload_date: str  # YYYYMMDD, may be empty if yt-dlp can't determine it yet


def _flat_list(channel_url: str, tab: str) -> list[dict]:
    base = channel_url.rstrip("/")
    tab_url = f"{base}/{tab}"
    opts = {
        "extract_flat": True,
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": True,
    }
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(tab_url, download=False)
    if not info:
        return []
    return info.get("entries") or []


def list_channel_videos(channel_url: str) -> list[DiscoveredVideo]:
    """Enumerate all videos, shorts, and stream VODs on a channel.

    Uses extract_flat so this is fast even for channels with thousands of
    videos -- it does not resolve per-video metadata like exact upload_date,
    which is instead filled in lazily at download time and used only for
    best-effort ordering until then.
    """
    discovered: list[DiscoveredVideo] = []
    seen: set[str] = set()

    for kind, tab in TABS.items():
        try:
            entries = _flat_list(channel_url, tab)
        except Exception as exc:
            logger.warning("Could not list %s tab for %s: %s", tab, channel_url, exc)
            continue

        for entry in entries:
            if not entry:
                continue
            video_id = entry.get("id")
            if not video_id or video_id in seen:
                continue
            seen.add(video_id)
            discovered.append(
                DiscoveredVideo(
                    video_id=video_id,
                    title=entry.get("title") or video_id,
                    url=entry.get("url") or f"https://www.youtube.com/watch?v={video_id}",
                    kind=kind,
                    upload_date=entry.get("upload_date") or "",
                )
            )

    logger.info("Discovered %d videos across %s", len(discovered), channel_url)
    return discovered
