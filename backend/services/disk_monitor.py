from __future__ import annotations

import asyncio
import shutil

from backend.config import AppConfig
from backend.db.database import SQLiteStore
from backend.services.cleanup import CleanupManager


class DiskMonitor:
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
            await self.check_once()
            await asyncio.sleep(max(60, self.config.disk_monitor_interval_seconds))

    async def check_once(self) -> dict[str, float]:
        usage = shutil.disk_usage(self.config.video_root)
        free_percent = (usage.free / usage.total) * 100 if usage.total else 0.0
        if free_percent < self.config.disk_low_watermark_percent:
            cleanup = CleanupManager(self.config, self.store)
            await cleanup.run_once()
        return {"free_percent": free_percent}
