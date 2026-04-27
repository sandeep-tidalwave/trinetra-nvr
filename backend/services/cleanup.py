from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from pathlib import Path

from backend.config import AppConfig
from backend.db.database import SQLiteStore


class CleanupManager:
    def __init__(self, config: AppConfig, store: SQLiteStore) -> None:
        self.config = config
        self.store = store
        self._task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self) -> None:
        while self._running:
            await self.run_once()
            await asyncio.sleep(max(60, self.config.cleanup_interval_seconds))

    async def run_once(self) -> dict[str, int]:
        cutoff_date = (datetime.now().date() - timedelta(days=self.config.retention_days)).isoformat()
        removed_files = await asyncio.to_thread(self._remove_expired_files, cutoff_date)
        removed_db = await asyncio.to_thread(self.store.delete_older_than_date, cutoff_date)
        missing = await asyncio.to_thread(self.store.delete_missing_files)
        return {"removed_files": removed_files, "removed_db": removed_db, "missing_records": missing}

    def _remove_expired_files(self, cutoff_date: str) -> int:
        cutoff = datetime.strptime(cutoff_date, "%Y-%m-%d").date()
        removed = 0
        root = self.config.video_root
        if not root.exists():
            return 0

        for site_dir in root.iterdir():
            if not site_dir.is_dir():
                continue
            for camera_dir in site_dir.iterdir():
                if not camera_dir.is_dir():
                    continue
                for date_dir in camera_dir.iterdir():
                    if not date_dir.is_dir():
                        continue
                    try:
                        directory_date = datetime.strptime(date_dir.name, "%Y-%m-%d").date()
                    except ValueError:
                        continue
                    if directory_date >= cutoff:
                        continue
                    for file_path in date_dir.glob("*.mp4"):
                        try:
                            file_path.unlink()
                            removed += 1
                        except FileNotFoundError:
                            pass
                    self._cleanup_empty_dirs(date_dir)
        return removed

    def _cleanup_empty_dirs(self, leaf: Path) -> None:
        current = leaf
        for _ in range(3):
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent
