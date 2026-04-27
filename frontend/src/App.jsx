import { useEffect, useMemo, useState } from 'react'

const API_BASE = '/api'

async function fetchJson(path) {
  const response = await fetch(`${API_BASE}${path}`)
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`)
  }
  return response.json()
}

export default function App() {
  const [sites, setSites] = useState([])
  const [selectedSite, setSelectedSite] = useState('')
  const [cameras, setCameras] = useState([])
  const [selectedCamera, setSelectedCamera] = useState('')
  const [dates, setDates] = useState([])
  const [selectedDate, setSelectedDate] = useState('')
  const [timeline, setTimeline] = useState(null)
  const [clips, setClips] = useState([])
  const [selectedClip, setSelectedClip] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    fetchJson('/sites')
      .then((data) => {
        setSites(data)
        if (data.length > 0) setSelectedSite(data[0])
      })
      .catch((err) => setError(err.message))
  }, [])

  useEffect(() => {
    if (!selectedSite) return
    fetchJson(`/cameras?site=${encodeURIComponent(selectedSite)}`)
      .then((data) => {
        setCameras(data)
        setSelectedCamera(data[0] || '')
      })
      .catch((err) => setError(err.message))
  }, [selectedSite])

  useEffect(() => {
    if (!selectedSite || !selectedCamera) return
    fetchJson(`/dates?site=${encodeURIComponent(selectedSite)}&camera=${encodeURIComponent(selectedCamera)}`)
      .then((data) => {
        setDates(data)
        setSelectedDate(data[0] || '')
      })
      .catch((err) => setError(err.message))
  }, [selectedSite, selectedCamera])

  useEffect(() => {
    if (!selectedSite || !selectedCamera || !selectedDate) return
    Promise.all([
      fetchJson(`/timeline?site=${encodeURIComponent(selectedSite)}&camera=${encodeURIComponent(selectedCamera)}&date=${encodeURIComponent(selectedDate)}`),
      fetchJson(`/videos?site=${encodeURIComponent(selectedSite)}&camera=${encodeURIComponent(selectedCamera)}&date=${encodeURIComponent(selectedDate)}`),
    ])
      .then(([timelineData, videoData]) => {
        setTimeline(timelineData)
        setClips(videoData.clips || [])
        setSelectedClip(videoData.clips?.[0] || null)
      })
      .catch((err) => setError(err.message))
  }, [selectedSite, selectedCamera, selectedDate])

  const timelineBlocks = useMemo(() => {
    if (!timeline?.minute_ranges) return []
    return timeline.minute_ranges.map(([start, end]) => ({
      left: `${(start / 1440) * 100}%`,
      width: `${((end - start) / 1440) * 100}%`,
    }))
  }, [timeline])

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">TN</span>
          <div>
            <h1>trinetra-nvr</h1>
            <p>Lightweight local NVR</p>
          </div>
        </div>

        <div className="panel">
          <h2>Site</h2>
          <div className="stack">
            {sites.map((site) => (
              <button key={site} className={site === selectedSite ? 'nav active' : 'nav'} onClick={() => setSelectedSite(site)}>
                {site}
              </button>
            ))}
          </div>
        </div>

        <div className="panel">
          <h2>Camera</h2>
          <div className="stack">
            {cameras.map((camera) => (
              <button key={camera} className={camera === selectedCamera ? 'nav active' : 'nav'} onClick={() => setSelectedCamera(camera)}>
                {camera}
              </button>
            ))}
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <label>
            <span>Date</span>
            <select value={selectedDate} onChange={(event) => setSelectedDate(event.target.value)}>
              {dates.map((date) => (
                <option key={date} value={date}>
                  {date}
                </option>
              ))}
            </select>
          </label>
          <div className="status">{error ? error : `${clips.length} clips indexed`}</div>
        </header>

        <section className="video-stage">
          <div className="player-card">
            {selectedClip ? (
              <video controls autoPlay muted playsInline className="player" src={selectedClip.stream_url} />
            ) : (
              <div className="empty-state">No clip selected</div>
            )}
          </div>
        </section>

        <section className="timeline-card">
          <div className="timeline-track">
            {timelineBlocks.map((block, index) => (
              <button
                key={`${block.left}-${index}`}
                className="timeline-block"
                style={{ left: block.left, width: block.width }}
                onClick={() => setSelectedClip(clips[Math.min(index, clips.length - 1)] || selectedClip)}
                aria-label={`Recording block ${index + 1}`}
              />
            ))}
          </div>

          <div className="clip-list">
            {clips.map((clip) => (
              <button key={clip.id} className={selectedClip?.id === clip.id ? 'clip-item active' : 'clip-item'} onClick={() => setSelectedClip(clip)}>
                <span>{clip.clip_time}</span>
                <span>{Math.round(clip.duration_seconds || 0)}s</span>
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  )
}
