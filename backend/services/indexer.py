from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from backend.config import AppConfig
from backend.db.database import SQLiteStore
from backend.utils.media import probe_duration_seconds
from backend.utils.paths import parse_clip_path, parse_clip_timestamp


class _WatchHandler(FileSystemEventHandler):
    def __init__(self, indexer: "FileIndexer") -> None:
        self.indexer = indexer

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self.indexer.enqueue(Path(event.src_path))

    def on_moved(self, event):
        if not event.is_directory:
            self.indexer.delete(Path(event.src_path))
            self.indexer.enqueue(Path(event.dest_path))

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self.indexer.enqueue(Path(event.src_path))

    def on_deleted(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self.indexer.delete(Path(event.src_path))


class FileIndexer:
    def __init__(self, config: AppConfig, store: SQLiteStore) -> None:
        self.config = config
        self.store = store
        self._observer: Observer | None = None
        self._periodic_task: asyncio.Task | None = None
        self._queue: asyncio.Queue[Path] = asyncio.Queue()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._running = False

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._loop = asyncio.get_running_loop()
        await self.rescan_recent()
        handler = _WatchHandler(self)
        self._observer = Observer()
        self._observer.schedule(handler, str(self.config.video_root), recursive=True)
        self._observer.start()
        self._periodic_task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._running = False
        if self._periodic_task:
            self._periodic_task.cancel()
            try:
                await self._periodic_task
            except asyncio.CancelledError:
                pass
            self._periodic_task = None
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None

    def enqueue(self, path: Path) -> None:
        if not self._running or self._loop is None:
            return
        self._loop.call_soon_threadsafe(self._queue.put_nowait, path)

    def delete(self, path: Path) -> None:
        if not self._running or self._loop is None:
            return
        self._loop.call_soon_threadsafe(self.store.delete_by_filepath, str(path))

    async def _run(self) -> None:
        scan_interval = max(10, self.config.index_scan_interval_seconds)
        while self._running:
            await self._drain_queue()
            await self.rescan_recent()
            await asyncio.sleep(scan_interval)

    async def _drain_queue(self) -> None:
        processed = 0
        while processed < 500 and not self._queue.empty():
            path = await self._queue.get()
            await self._index_path(path)
            processed += 1

    async def rescan_recent(self) -> None:
        if not self.config.video_root.exists():
            return
        cutoff_date = datetime.now().date() - timedelta(days=self.config.retention_days + 1)
        for file_path in self._iter_recent_files(cutoff_date):
            await self._index_path(file_path)

    def _iter_recent_files(self, cutoff_date) -> Iterable[Path]:
        for site_dir in self.config.video_root.iterdir():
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
                    if directory_date < cutoff_date:
                        continue
                    for file_path in date_dir.glob("*.mp4"):
                        yield file_path

    async def _index_path(self, path: Path) -> None:
        if not path.exists() or path.suffix.lower() != ".mp4":
            return
        parts = parse_clip_path(path, self.config.video_root)
        if parts is None:
            return
        timestamp = parse_clip_timestamp(parts.clip_date, parts.clip_time)
        if timestamp is None:
            return
        file_size = path.stat().st_size
        duration_seconds = probe_duration_seconds(str(path)) or 0.0
        if duration_seconds <= 0.0:
            duration_seconds = 60.0
        end_ts = int(timestamp.timestamp() + duration_seconds)
        await asyncio.to_thread(
            self.store.upsert_clip,
            site=parts.site,
            camera=parts.camera,
            clip_date=parts.clip_date,
            clip_time=parts.clip_time,
            filepath=str(path),
            start_ts=int(timestamp.timestamp()),
            end_ts=end_ts,
            file_size=file_size,
            duration_seconds=duration_seconds,
        )
