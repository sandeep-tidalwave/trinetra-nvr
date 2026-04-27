from __future__ import annotations

from datetime import datetime

from backend.models.clip import ClipRecord
from backend.utils.paths import clamp_minute


def build_timeline_ranges(clips: list[ClipRecord], target_date: str) -> list[list[int]]:
    ranges: list[list[int]] = []
    day_start = datetime.strptime(target_date, "%Y-%m-%d").timestamp()
    for clip in clips:
        if clip.clip_date != target_date:
            continue
        start_minute = int((clip.start_ts - day_start) // 60)
        end_minute = int((clip.end_ts - day_start + 59) // 60) if clip.end_ts > clip.start_ts else start_minute + 1
        start_minute, end_minute = clamp_minute(int(start_minute), int(end_minute))
        if end_minute <= start_minute:
            continue
        if ranges and start_minute <= ranges[-1][1]:
            ranges[-1][1] = max(ranges[-1][1], end_minute)
        else:
            ranges.append([start_minute, end_minute])
    return ranges


def expand_ranges_to_minutes(ranges: list[list[int]]) -> list[int]:
    minutes: list[int] = []
    for start_minute, end_minute in ranges:
        minutes.extend(range(start_minute, end_minute))
    return minutes
