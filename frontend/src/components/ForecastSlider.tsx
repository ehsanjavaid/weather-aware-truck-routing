import { useEffect, useRef, useState } from 'react'
import { formatTime } from '../lib/format'
import { RISKS } from '../lib/risk'

const HOURS = 48
const HOURS_PER_SECOND = 4

interface Props { departure: string; hour: number; onChange: (hour: number) => void }

export function ForecastSlider({ departure, hour, onChange }: Props) {
  const [playing, setPlaying] = useState(false)
  const current = useRef(hour)
  current.current = hour

  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    let frame = requestAnimationFrame(function step(now) {
      const next = Math.min(HOURS, current.current + ((now - last) / 1000) * HOURS_PER_SECOND)
      last = now
      onChange(next)
      if (next < HOURS) frame = requestAnimationFrame(step)
      else setPlaying(false)
    })
    return () => cancelAnimationFrame(frame)
  }, [playing, onChange])

  function toggle() {
    if (!playing && hour >= HOURS) onChange(0)
    setPlaying(!playing)
  }

  const time = formatTime(Date.parse(departure) + hour * 3_600_000)
  return (
    <div className="forecast">
      <button className="play" onClick={toggle} aria-label={playing ? 'Pause forecast' : 'Play forecast'}>
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d={playing ? 'M4 3h3v10H4zM9 3h3v10H9z' : 'M4 2.5v11l9-5.5z'} /></svg>
      </button>
      <div className="track">
        <div className="now"><strong>{time}</strong><span>{Math.round(hour)} h after departure</span></div>
        <input
          type="range" min={0} max={HOURS} step={0.25} value={hour} aria-label="Hours after departure"
          aria-valuetext={`${Math.round(hour)} hours after departure, ${time}`}
          onChange={(event) => { setPlaying(false); onChange(Number(event.target.value)) }}
        />
        <div className="ticks" aria-hidden="true">{[0, 12, 24, 36, 48].map((h) => <span key={h}>{h} h</span>)}</div>
      </div>
      <ul className="legend" aria-label="Risk colours">
        {RISKS.map((risk) => <li key={risk.name}><i style={{ background: risk.color }} />{risk.name}</li>)}
      </ul>
    </div>
  )
}
