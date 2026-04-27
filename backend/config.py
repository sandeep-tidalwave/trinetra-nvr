from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import os


def _get_env(name: str, default: str) -> str:
    value = os.getenv(name)
    return default if value is None or value.strip() == "" else value.strip()


def _get_int(name: str, default: int) -> int:
    try:
        return int(_get_env(name, str(default)))
    except ValueError:
        return default


def _get_float(name: str, default: float) -> float:
    try:
        return float(_get_env(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class AppConfig:
    app_name: str
    video_root: Path
    db_path: Path
    camera_labels_path: Path
    retention_days: int
    index_scan_interval_seconds: int
    cleanup_interval_seconds: int
    disk_monitor_interval_seconds: int
    disk_low_watermark_percent: float
    cors_origins: list[str]
    timezone: str

    @classmethod
    def from_env(cls) -> "AppConfig":
        cors_raw = _get_env("TRINETRA_CORS_ORIGINS", "*")
        cors_origins = [value.strip() for value in cors_raw.split(",") if value.strip()]
        return cls(
            app_name=_get_env("TRINETRA_APP_NAME", "trinetra-nvr"),
            video_root=Path(_get_env("TRINETRA_VIDEO_ROOT", "/mount/ext_hdd/Videos/feed")),
            db_path=Path(_get_env("TRINETRA_DB_PATH", "./data/trinetra_nvr.sqlite3")),
            camera_labels_path=Path(_get_env("TRINETRA_CAMERA_LABELS", "./config/cameras.json")),
            retention_days=_get_int("TRINETRA_RETENTION_DAYS", 15),
            index_scan_interval_seconds=_get_int("TRINETRA_INDEX_SCAN_INTERVAL_SECONDS", 60),
            cleanup_interval_seconds=_get_int("TRINETRA_CLEANUP_INTERVAL_SECONDS", 900),
            disk_monitor_interval_seconds=_get_int("TRINETRA_DISK_MONITOR_INTERVAL_SECONDS", 300),
            disk_low_watermark_percent=_get_float("TRINETRA_DISK_LOW_WATERMARK_PERCENT", 10.0),
            cors_origins=cors_origins,
            timezone=_get_env("TRINETRA_TIMEZONE", "local"),
        )

    def camera_labels(self) -> dict[str, dict[str, str]]:
        if not self.camera_labels_path.exists():
            return {}
        try:
            with self.camera_labels_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return {}
        if isinstance(data, dict):
            return {str(site): {str(camera): str(label) for camera, label in cameras.items()} for site, cameras in data.items() if isinstance(cameras, dict)}
        return {}

    def discovered_sites(self) -> list[str]:
        if not self.video_root.exists():
            return []
        return sorted([entry.name for entry in self.video_root.iterdir() if entry.is_dir()])

    def discovered_cameras(self, site: str) -> list[str]:
        site_dir = self.video_root / site
        if not site_dir.exists():
            return []
        return sorted([entry.name for entry in site_dir.iterdir() if entry.is_dir()])
