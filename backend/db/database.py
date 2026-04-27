from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
import sqlite3
from typing import Iterator

from backend.models.clip import ClipRecord


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS video_clips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site TEXT NOT NULL,
    camera TEXT NOT NULL,
    clip_date TEXT NOT NULL,
    clip_time TEXT NOT NULL,
    filepath TEXT NOT NULL UNIQUE,
    start_ts INTEGER NOT NULL,
    end_ts INTEGER NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    duration_seconds REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_video_clips_site_camera_date ON video_clips(site, camera, clip_date);
CREATE INDEX IF NOT EXISTS idx_video_clips_start_ts ON video_clips(start_ts);
CREATE INDEX IF NOT EXISTS idx_video_clips_filepath ON video_clips(filepath);
"""


class SQLiteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA_SQL)

    def upsert_clip(
        self,
        *,
        site: str,
        camera: str,
        clip_date: str,
        clip_time: str,
        filepath: str,
        start_ts: int,
        end_ts: int,
        file_size: int,
        duration_seconds: float,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO video_clips (
                    site, camera, clip_date, clip_time, filepath, start_ts, end_ts, file_size, duration_seconds, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(filepath) DO UPDATE SET
                    site=excluded.site,
                    camera=excluded.camera,
                    clip_date=excluded.clip_date,
                    clip_time=excluded.clip_time,
                    start_ts=excluded.start_ts,
                    end_ts=excluded.end_ts,
                    file_size=excluded.file_size,
                    duration_seconds=excluded.duration_seconds,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (site, camera, clip_date, clip_time, filepath, start_ts, end_ts, file_size, duration_seconds),
            )

    def delete_by_filepath(self, filepath: str) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM video_clips WHERE filepath = ?", (filepath,))

    def delete_older_than_date(self, cutoff_date: str) -> int:
        with self.connect() as connection:
            cursor = connection.execute("DELETE FROM video_clips WHERE clip_date < ?", (cutoff_date,))
            return cursor.rowcount or 0

    def delete_missing_files(self) -> int:
        with self.connect() as connection:
            cursor = connection.execute("SELECT filepath FROM video_clips")
            paths = [row[0] for row in cursor.fetchall()]
            removed = 0
            for path in paths:
                if not Path(path).exists():
                    connection.execute("DELETE FROM video_clips WHERE filepath = ?", (path,))
                    removed += 1
            return removed

    def list_sites(self) -> list[str]:
        with self.connect() as connection:
            cursor = connection.execute("SELECT DISTINCT site FROM video_clips ORDER BY site")
            return [row[0] for row in cursor.fetchall()]

    def list_cameras(self, site: str) -> list[str]:
        with self.connect() as connection:
            cursor = connection.execute(
                "SELECT DISTINCT camera FROM video_clips WHERE site = ? ORDER BY camera",
                (site,),
            )
            return [row[0] for row in cursor.fetchall()]

    def list_dates(self, site: str, camera: str) -> list[str]:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                SELECT DISTINCT clip_date
                FROM video_clips
                WHERE site = ? AND camera = ?
                ORDER BY clip_date DESC
                """,
                (site, camera),
            )
            return [row[0] for row in cursor.fetchall()]

    def list_clips(
        self,
        *,
        site: str,
        camera: str,
        clip_date: str,
        start_ts: int | None = None,
        end_ts: int | None = None,
    ) -> list[ClipRecord]:
        clauses = ["site = ?", "camera = ?", "clip_date = ?"]
        params: list[object] = [site, camera, clip_date]
        if start_ts is not None:
            clauses.append("end_ts >= ?")
            params.append(start_ts)
        if end_ts is not None:
            clauses.append("start_ts <= ?")
            params.append(end_ts)
        query = f"""
            SELECT id, site, camera, clip_date, clip_time, filepath, start_ts, end_ts, file_size, duration_seconds
            FROM video_clips
            WHERE {' AND '.join(clauses)}
            ORDER BY start_ts ASC, id ASC
        """
        with self.connect() as connection:
            cursor = connection.execute(query, params)
            return [ClipRecord(**dict(row)) for row in cursor.fetchall()]

    def get_clip(self, clip_id: int) -> ClipRecord | None:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                SELECT id, site, camera, clip_date, clip_time, filepath, start_ts, end_ts, file_size, duration_seconds
                FROM video_clips
                WHERE id = ?
                """,
                (clip_id,),
            )
            row = cursor.fetchone()
            return ClipRecord(**dict(row)) if row else None

    def get_clips_for_day(self, site: str, camera: str, clip_date: str) -> list[ClipRecord]:
        return self.list_clips(site=site, camera=camera, clip_date=clip_date)
