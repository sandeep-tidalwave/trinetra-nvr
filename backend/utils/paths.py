from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class ClipPathParts:
    site: str
    camera: str
    clip_date: str
    clip_time: str


def parse_clip_path(file_path: Path, video_root: Path) -> ClipPathParts | None:
    try:
        relative_parts = file_path.relative_to(video_root).parts
    except ValueError:
        return None

    if len(relative_parts) < 4:
        return None

    site, camera, clip_date, filename = relative_parts[:4]
    if not filename.lower().endswith(".mp4"):
        return None

    clip_time = filename[:-4]
    return ClipPathParts(site=site, camera=camera, clip_date=clip_date, clip_time=clip_time)


def parse_clip_timestamp(clip_date: str, clip_time: str) -> datetime | None:
    normalized = clip_time.replace(".", "-").replace(":", "-")
    formats = ["%Y-%m-%d %H-%M", "%Y-%m-%d %H-%M-%S", "%Y-%m-%d %H-%M-%S-%f"]
    for fmt in formats:
        try:
            return datetime.strptime(f"{clip_date} {normalized}", fmt)
        except ValueError:
            continue
    return None


def clamp_minute(start_minute: int, end_minute: int) -> tuple[int, int]:
    return max(0, start_minute), min(1440, end_minute)
