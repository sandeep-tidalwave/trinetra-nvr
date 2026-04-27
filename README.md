# trinetra-nvr

Lightweight local NVR for high-volume CCTV storage on disk. The backend indexes only video metadata in SQLite and serves video files with HTTP range streaming so clips are never loaded into memory.

## Architecture

- Backend: FastAPI + SQLite + watchdog-based filesystem indexing
- Storage: local disk only, organized by site and camera
- Frontend: React + Vite + HTML5 video playback
- Retention: rolling 15-day cleanup, with missing-file reconciliation

## Folder Layout

The recorder is expected to write files like this:

`/mount/ext_hdd/Videos/feed/{site}/{camera}/{date}/{time}.mp4`

Example:

`/mount/ext_hdd/Videos/feed/wada/cam_wb/2026-04-22/12-05.mp4`

The current site and camera tree on disk is:

- `nashik/cam_in`
- `nashik/cam_out`
- `shirsad/cam_in_cross`
- `shirsad/cam_in_front`
- `shirsad/cam_out`
- `wada/cam_non_wb`
- `wada/cam_wb`

## Backend Data Model

SQLite stores only clip metadata:

- site
- camera
- clip_date
- clip_time
- filepath
- start_ts
- end_ts
- file_size
- duration_seconds

The index is keyed by filepath so the same file is never inserted twice.

## API Surface

Base path: `/api`

- `GET /health`
- `GET /sites`
- `GET /cameras?site=`
- `GET /dates?site=&camera=`
- `GET /timeline?site=&camera=&date=`
- `GET /videos?site=&camera=&date=&start=&end=`
- `GET /stream/{clip_id}`

## Setup

1. Create a Python virtual environment.
2. Install backend dependencies:

```bash
pip install -r requirements.txt
```

3. Make sure `ffprobe` and `ffmpeg` are available on the host for best metadata accuracy and optional HLS tooling.
4. Review `.env` and update paths if needed.
5. Start the backend:

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

6. Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

## Storage Behavior

- The indexer watches the feed tree and periodically rescans recent dates.
- Cleanup deletes files and database rows older than the retention window.
- If a file disappears while the system is running, the stream endpoint returns `404` and the stale record is pruned.

## Future Extensions

- Motion metadata alongside clip records
- Vehicle entry and exit events
- Multi-camera synchronized playback
- Snapshot export