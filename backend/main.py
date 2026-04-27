from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import router
from backend.config import AppConfig
from backend.db.database import SQLiteStore
from backend.services.cleanup import CleanupManager
from backend.services.disk_monitor import DiskMonitor
from backend.services.indexer import FileIndexer


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = AppConfig.from_env()
    store = SQLiteStore(config.db_path)
    store.initialize()

    indexer = FileIndexer(config=config, store=store)
    cleanup = CleanupManager(config=config, store=store)
    disk_monitor = DiskMonitor(config=config, store=store)

    app.state.config = config
    app.state.store = store
    app.state.indexer = indexer
    app.state.cleanup = cleanup
    app.state.disk_monitor = disk_monitor

    await indexer.start()
    await cleanup.start()
    await disk_monitor.start()

    try:
        yield
    finally:
        await disk_monitor.stop()
        await cleanup.stop()
        await indexer.stop()


def create_app() -> FastAPI:
    config = AppConfig.from_env()
    app = FastAPI(title=config.app_name, version="0.1.0", lifespan=lifespan)

    allowed_origins = config.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")
    return app


app = create_app()
