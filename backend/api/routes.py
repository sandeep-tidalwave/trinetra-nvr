from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from backend.models.clip import ClipRecord
from backend.utils.timeline import build_timeline_ranges


router = APIRouter()


def _store(request: Request):
    return request.app.state.store


def _config(request: Request):
    return request.app.state.config


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/sites")
async def sites(request: Request) -> list[str]:
    config = _config(request)
    discovered = await asyncio.to_thread(config.discovered_sites)
    indexed = await asyncio.to_thread(_store(request).list_sites)
    return sorted({*discovered, *indexed})


@router.get("/cameras")
async def cameras(request: Request, site: str = Query(..., min_length=1)) -> list[str]:
    config = _config(request)
    discovered = await asyncio.to_thread(config.discovered_cameras, site)
    indexed = await asyncio.to_thread(_store(request).list_cameras, site)
    return sorted({*discovered, *indexed})


@router.get("/dates")
async def dates(request: Request, site: str = Query(..., min_length=1), camera: str = Query(..., min_length=1)) -> list[str]:
    return await asyncio.to_thread(_store(request).list_dates, site, camera)


@router.get("/timeline")
async def timeline(
    request: Request,
    site: str = Query(..., min_length=1),
    camera: str = Query(..., min_length=1),
    date: str = Query(..., min_length=10, max_length=10),
) -> dict:
    clips = await asyncio.to_thread(_store(request).get_clips_for_day, site, camera, date)
    minute_ranges = build_timeline_ranges(clips, date)
    return {
        "site": site,
        "camera": camera,
        "date": date,
        "minute_ranges": minute_ranges,
        "clips": [clip.to_dict() for clip in clips],
    }


@router.get("/videos")
async def videos(
    request: Request,
    site: str = Query(..., min_length=1),
    camera: str = Query(..., min_length=1),
    date: str = Query(..., min_length=10, max_length=10),
    start: int | None = Query(default=None, ge=0, le=1439),
    end: int | None = Query(default=None, ge=1, le=1440),
) -> dict:
    start_ts: int | None = None
    end_ts: int | None = None
    if start is not None or end is not None:
        day = datetime.strptime(date, "%Y-%m-%d")
        if start is not None:
            start_ts = int((day + timedelta(minutes=start)).timestamp())
        if end is not None:
            end_ts = int((day + timedelta(minutes=end)).timestamp())
    clips = await asyncio.to_thread(_store(request).list_clips, site=site, camera=camera, clip_date=date, start_ts=start_ts, end_ts=end_ts)
    return {
        "site": site,
        "camera": camera,
        "date": date,
        "clips": [clip.to_dict() for clip in clips],
    }


@router.get("/stream/{clip_id}")
async def stream_clip(request: Request, clip_id: int) -> StreamingResponse:
    clip = await asyncio.to_thread(_store(request).get_clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found")

    file_path = Path(clip.filepath)
    if not file_path.exists():
        await asyncio.to_thread(_store(request).delete_by_filepath, clip.filepath)
        raise HTTPException(status_code=404, detail="File no longer exists")

    file_size = file_path.stat().st_size
    range_header = request.headers.get("range")
    start_byte = 0
    end_byte = file_size - 1
    status_code = 200

    if range_header:
        try:
            units, range_value = range_header.split("=")
            if units.strip().lower() == "bytes":
                start_text, end_text = range_value.split("-")
                if start_text:
                    start_byte = int(start_text)
                if end_text:
                    end_byte = int(end_text)
                else:
                    end_byte = file_size - 1
                status_code = 206
        except ValueError:
            pass

    if start_byte < 0 or end_byte < start_byte:
        raise HTTPException(status_code=416, detail="Invalid range")

    chunk_size = 1024 * 1024

    def file_iterator():
        with file_path.open("rb") as handle:
            handle.seek(start_byte)
            remaining = end_byte - start_byte + 1
            while remaining > 0:
                chunk = handle.read(min(chunk_size, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Type": "video/mp4",
        "Content-Length": str(end_byte - start_byte + 1),
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start_byte}-{end_byte}/{file_size}"
    return StreamingResponse(file_iterator(), status_code=status_code, headers=headers, media_type="video/mp4")


@router.get("/labels")
async def labels(request: Request) -> dict:
    config = _config(request)
    return config.camera_labels()
