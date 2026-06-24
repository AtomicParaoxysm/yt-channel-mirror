from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, Optional

# Pipeline stages a video moves through, in order. The "status" column always
# holds the last stage that completed successfully, so a restart can resume
# from the next stage instead of starting the video over.
PENDING = "pending"
DOWNLOADED = "downloaded"
UPLOADED_DEST = "uploaded_dest"
DEST_SKIPPED = "dest_skipped"  # youtube_upload_enabled is false for this profile
TERABOX_DONE = "terabox_done"
TERABOX_SKIPPED = "terabox_skipped"
COMPLETE = "complete"
FAILED = "failed"

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    video_id TEXT PRIMARY KEY,
    title TEXT,
    url TEXT,
    kind TEXT,            -- video | short | stream
    upload_date TEXT,      -- yt-dlp's YYYYMMDD string, used for ordering
    status TEXT NOT NULL DEFAULT 'pending',
    dest_video_id TEXT,    -- video id on the destination channel, once uploaded
    local_path TEXT,       -- working dir while in-flight, for crash recovery
    error TEXT,
    discovered_at REAL,
    updated_at REAL
);
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(status);

-- A single-row snapshot of the source channel's catalog as of the most
-- recent scan: how many videos/shorts/streams it has, and when that count
-- was taken. Shown in the GUI so the user can see catalog size and
-- freshness without triggering a fresh (network-bound) scan.
CREATE TABLE IF NOT EXISTS catalog_snapshot (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    scanned_at REAL NOT NULL,
    counts_json TEXT NOT NULL
);
"""


@dataclass
class CatalogSnapshot:
    scanned_at: float
    counts: dict[str, int]  # kind ("video" | "short" | "stream") -> count

    @property
    def total(self) -> int:
        return sum(self.counts.values())


@dataclass
class VideoRecord:
    video_id: str
    title: str
    url: str
    kind: str
    upload_date: str
    status: str
    dest_video_id: Optional[str]
    local_path: Optional[str]
    error: Optional[str]


class StateStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def _cursor(self) -> Iterator[sqlite3.Cursor]:
        cur = self._conn.cursor()
        try:
            yield cur
            self._conn.commit()
        finally:
            cur.close()

    def known_video_ids(self) -> set[str]:
        with self._cursor() as cur:
            cur.execute("SELECT video_id FROM videos")
            return {row["video_id"] for row in cur.fetchall()}

    def add_discovered(self, video_id: str, title: str, url: str, kind: str, upload_date: str) -> None:
        now = time.time()
        with self._cursor() as cur:
            cur.execute(
                """INSERT OR IGNORE INTO videos
                   (video_id, title, url, kind, upload_date, status, discovered_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (video_id, title, url, kind, upload_date, PENDING, now, now),
            )

    def next_unfinished(self, order: str) -> Optional[VideoRecord]:
        sort = "ASC" if order == "oldest" else "DESC"
        with self._cursor() as cur:
            cur.execute(
                f"""SELECT * FROM videos
                    WHERE status NOT IN (?, ?)
                    ORDER BY upload_date {sort}, discovered_at {sort}
                    LIMIT 1""",
                (COMPLETE, FAILED),
            )
            row = cur.fetchone()
            return self._row_to_record(row) if row else None

    def set_status(self, video_id: str, status: str, **fields) -> None:
        cols = ["status = ?", "updated_at = ?"]
        vals: list = [status, time.time()]
        for key, value in fields.items():
            cols.append(f"{key} = ?")
            vals.append(value)
        vals.append(video_id)
        with self._cursor() as cur:
            cur.execute(f"UPDATE videos SET {', '.join(cols)} WHERE video_id = ?", vals)

    def has_more_pending(self, order: str) -> bool:
        return self.next_unfinished(order) is not None

    def status_counts(self) -> dict[str, int]:
        with self._cursor() as cur:
            cur.execute("SELECT status, COUNT(*) as n FROM videos GROUP BY status")
            return {row["status"]: row["n"] for row in cur.fetchall()}

    def uploaded_count(self) -> int:
        """Videos that have actually made it onto the destination channel
        (dest_video_id is set the moment a YouTube upload succeeds),
        regardless of how their Terabox backup step turned out."""
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM videos WHERE dest_video_id IS NOT NULL")
            return cur.fetchone()["n"]

    def save_catalog_snapshot(self, counts: dict[str, int]) -> None:
        with self._cursor() as cur:
            cur.execute(
                """INSERT INTO catalog_snapshot (id, scanned_at, counts_json) VALUES (1, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET scanned_at = excluded.scanned_at, counts_json = excluded.counts_json""",
                (time.time(), json.dumps(counts)),
            )

    def get_catalog_snapshot(self) -> Optional[CatalogSnapshot]:
        with self._cursor() as cur:
            cur.execute("SELECT scanned_at, counts_json FROM catalog_snapshot WHERE id = 1")
            row = cur.fetchone()
        if not row:
            return None
        return CatalogSnapshot(scanned_at=row["scanned_at"], counts=json.loads(row["counts_json"]))

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> VideoRecord:
        return VideoRecord(
            video_id=row["video_id"],
            title=row["title"],
            url=row["url"],
            kind=row["kind"],
            upload_date=row["upload_date"] or "",
            status=row["status"],
            dest_video_id=row["dest_video_id"],
            local_path=row["local_path"],
            error=row["error"],
        )
