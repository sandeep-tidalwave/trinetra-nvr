from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class ClipRecord:
    id: int
    site: str
    camera: str
    clip_date: str
    clip_time: str
    filepath: str
    start_ts: int
    end_ts: int
    file_size: int
    duration_seconds: float

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["stream_url"] = f"/api/stream/{self.id}"
        return payload


@dataclass(frozen=True)
class ClipSummary:
    site: str
    camera: str
    clip_date: str
    clip_time: str
    filepath: str
    start_ts: int
    end_ts: int
    file_size: int
    duration_seconds: float
    id: int | None = None


@dataclass(frozen=True)
class TimelineResponse:
    site: str
    camera: str
    clip_date: str
    minute_ranges: list[list[int]]
    clips: list[dict]
