from __future__ import annotations

import datetime
import logging
import time
from zoneinfo import ZoneInfo

from . import downloader, source, terabox_uploader, youtube_uploader
from .config import Config, TeraboxAccount, save_terabox_accounts
from .state import (
    COMPLETE,
    DEST_SKIPPED,
    DOWNLOADED,
    FAILED,
    PENDING,
    TERABOX_DONE,
    TERABOX_SKIPPED,
    UPLOADED_DEST,
    StateStore,
)
from .youtube_uploader import QuotaExceededError

logger = logging.getLogger(__name__)


def _seconds_until_quota_reset() -> float:
    """YouTube API quota resets at midnight Pacific time. Adds a 5 minute
    buffer since Google's reset isn't always exactly on the second."""
    pacific = ZoneInfo("America/Los_Angeles")
    now = datetime.datetime.now(pacific)
    reset = (now + datetime.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return max((reset - now).total_seconds(), 60)


def discover_new_videos(cfg: Config, state: StateStore) -> int:
    known = state.known_video_ids()
    found = source.list_channel_videos(cfg.source_channel_url)
    new_count = 0
    counts: dict[str, int] = {}
    for v in found:
        counts[v.kind] = counts.get(v.kind, 0) + 1
        if v.video_id not in known:
            state.add_discovered(v.video_id, v.title, v.url, v.kind, v.upload_date)
            new_count += 1
    state.save_catalog_snapshot(counts)
    if new_count:
        logger.info("Added %d newly discovered video(s) to the queue", new_count)
    return new_count


def _do_terabox_upload(cfg: Config, video_file: str, request_new_terabox_account) -> terabox_uploader.TeraboxResult:
    """Uploads to the first non-full Terabox account. When an account turns
    out to be full, it's marked full (persisted to config.yaml) and rotation
    moves to the next account, requesting a brand new one from the caller
    (a GUI dialog or a CLI prompt) if every known account is full.
    """
    accounts = cfg.terabox.accounts
    max_attempts = len(accounts) + 5  # bound the loop even as new accounts keep getting added
    for _ in range(max_attempts):
        account = next((a for a in accounts if not a.full), None)

        if account is None:
            if request_new_terabox_account is None:
                return terabox_uploader.TeraboxResult(
                    uploaded=False, reason="all known Terabox accounts are full", reason_code=terabox_uploader.ERROR
                )
            logger.info("All Terabox accounts are full -- requesting a new one")
            creds = request_new_terabox_account()
            if not creds:
                return terabox_uploader.TeraboxResult(
                    uploaded=False, reason="no new Terabox account provided", reason_code=terabox_uploader.ERROR
                )
            account = TeraboxAccount(username=creds[0], password=creds[1], full=False)
            accounts.append(account)
            save_terabox_accounts(cfg.source_path, accounts)

        result = terabox_uploader.upload_with_space_check(account.username, account.password, video_file, cfg.terabox.min_free_mb)
        if result.uploaded:
            return result

        if result.reason_code == terabox_uploader.INSUFFICIENT_SPACE:
            logger.warning("Terabox account %s is full; rotating to a new account", account.username)
            account.full = True
            save_terabox_accounts(cfg.source_path, accounts)
            continue

        # Any other failure (login error, automation hiccup, etc.) isn't
        # evidence the account is full -- don't burn it, just skip Terabox
        # for this one video.
        return result

    return terabox_uploader.TeraboxResult(
        uploaded=False, reason="exhausted Terabox account attempts", reason_code=terabox_uploader.ERROR
    )


def process_one(cfg: Config, state: StateStore, yt_service, request_new_terabox_account=None) -> bool:
    """Advance exactly one video by one or more pipeline stages, resuming
    from wherever it last left off. Returns False if there was nothing to do.
    """
    record = state.next_unfinished(cfg.process_order)
    if record is None:
        return False

    video_id = record.video_id
    logger.info("Processing %s (%s) [status=%s]", video_id, record.title, record.status)

    try:
        if record.status == PENDING:
            dl = downloader.download_video(record.url, video_id, cfg.paths.work_dir)
            state.set_status(video_id, DOWNLOADED, local_path=dl.dir_path, title=dl.title)
            record.local_path = dl.dir_path

        if record.status in (PENDING, DOWNLOADED):
            if cfg.youtube_upload_enabled:
                dl_dir = record.local_path
                video_file, thumb_file, description = _resolve_assets(dl_dir, video_id)
                dest_id = youtube_uploader.upload_video(
                    yt_service,
                    video_path=video_file,
                    title=record.title,
                    description=description,
                    privacy_status=cfg.upload_privacy,
                    thumbnail_path=thumb_file,
                )
                state.set_status(video_id, UPLOADED_DEST, dest_video_id=dest_id)
                record.status = UPLOADED_DEST
            else:
                # Destination-channel upload is disabled for this profile --
                # skip straight to Terabox. dest_video_id stays NULL, so
                # uploaded_count() correctly reports 0 uploaded.
                state.set_status(video_id, DEST_SKIPPED)
                record.status = DEST_SKIPPED

        if record.status in (UPLOADED_DEST, DEST_SKIPPED):
            if cfg.terabox.enabled:
                video_file, _, _ = _resolve_assets(record.local_path, video_id)
                result = _do_terabox_upload(cfg, video_file, request_new_terabox_account)
                if result.uploaded:
                    state.set_status(video_id, TERABOX_DONE)
                else:
                    logger.info("Terabox skipped for %s: %s", video_id, result.reason)
                    state.set_status(video_id, TERABOX_SKIPPED, error=result.reason)
            else:
                state.set_status(video_id, TERABOX_SKIPPED, error="terabox disabled in config")

        downloader.cleanup(record.local_path)
        state.set_status(video_id, COMPLETE, local_path=None)
        logger.info("Finished %s", video_id)
        return True

    except QuotaExceededError:
        # Not a real failure -- the video's progress so far (e.g. already
        # downloaded) is left as-is in the DB, and the same video will be
        # retried automatically once the caller waits out the quota reset.
        raise

    except Exception as exc:
        logger.exception("Failed processing %s: %s", video_id, exc)
        state.set_status(video_id, FAILED, error=str(exc))
        return True


def _resolve_assets(dl_dir: str, video_id: str) -> tuple[str, str | None, str]:
    import os

    video_file = None
    thumb_file = None
    description = ""
    if not dl_dir or not os.path.isdir(dl_dir):
        raise RuntimeError(f"Local files for {video_id} are missing (dir={dl_dir}); cannot resume upload step")

    for fname in os.listdir(dl_dir):
        full = os.path.join(dl_dir, fname)
        if fname.endswith((".mp4", ".mkv", ".webm")):
            video_file = full
        elif fname.endswith((".jpg", ".jpeg", ".png", ".webp")):
            thumb_file = full
        elif fname.endswith(".description"):
            with open(full, "r", encoding="utf-8") as f:
                description = f.read()

    if not video_file:
        raise RuntimeError(f"No video file found in {dl_dir}")
    return video_file, thumb_file, description


def run_forever(cfg: Config, state: StateStore, stop_event=None, request_new_terabox_account=None) -> None:
    """Drive the queue until caught up, or until stop_event is set.

    stop_event (a threading.Event, optional) lets a GUI's Stop button
    interrupt cleanly between videos and during long quota-reset waits,
    rather than killing the thread mid-upload.

    request_new_terabox_account (optional, zero-arg callable) is invoked
    when every known Terabox account is full. It should block until the
    user supplies new credentials and return (username, password), or
    return None to skip Terabox for the current video instead. The GUI
    implements this with a modal dialog; the CLI with a terminal prompt.
    """
    yt_service = None
    if cfg.youtube_upload_enabled:
        yt_service = youtube_uploader.get_authenticated_service(
            cfg.youtube_client_secret_file, cfg.youtube_oauth_token_file
        )
    else:
        logger.info(
            "youtube_upload_enabled is false for this profile -- downloading and backing up to "
            "Terabox only, with no YouTube Data API quota limit."
        )

    def sleep_interruptible(seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if stop_event is not None and stop_event.is_set():
                return False
            time.sleep(min(1.0, deadline - time.monotonic()))
        return True

    while True:
        if stop_event is not None and stop_event.is_set():
            logger.info("Stop requested; exiting.")
            return

        if not state.has_more_pending(cfg.process_order):
            logger.info("Queue is empty -- checking source channel for new uploads")
            added = discover_new_videos(cfg, state)
            if added == 0:
                logger.info("No new videos found. Done for now.")
                return

        try:
            did_work = process_one(cfg, state, yt_service, request_new_terabox_account)
        except QuotaExceededError:
            wait_s = _seconds_until_quota_reset()
            logger.warning(
                "YouTube API daily quota exceeded; sleeping %.1f hours until reset", wait_s / 3600
            )
            if not sleep_interruptible(wait_s):
                logger.info("Stop requested during quota wait; exiting.")
                return
            continue

        if not did_work:
            return
        if not sleep_interruptible(cfg.delay_between_videos_sec):
            return


def run_once_initial_scan(cfg: Config, state: StateStore) -> int:
    return discover_new_videos(cfg, state)
