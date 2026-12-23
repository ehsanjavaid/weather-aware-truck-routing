import { memo } from 'react'
import type { Route } from '../lib/api'
import { formatTime } from '../lib/format'
import { RISKS } from '../lib/risk'

interface Props { route: Route; onPick: (index: number) => void }

export const CheckpointTable = memo(function CheckpointTable({ route, onPick }: Props) {
  return (
    <section aria-label="Checkpoints">
      <h2>Checkpoints on {route.name}</h2>
      <table>
        <thead><tr><th>Mile</th><th>Arrive</th><th>Risk</th><th>Wind</th><th>Rain</th><th>Snow</th></tr></thead>
        <tbody>
          {route.checkpoints.map((checkpoint, i) => (
            <tr key={i} onClick={() => onPick(i)}>
              <td><button onClick={(event) => { event.stopPropagation(); onPick(i) }} aria-label={`Show mile ${Math.round(checkpoint.mile)} on the map`}>{Math.round(checkpoint.mile)}</button></td>
              <td>{formatTime(checkpoint.eta)}</td>
              <td><i style={{ background: RISKS[checkpoint.risk].color }} />{RISKS[checkpoint.risk].name}</td>
              <td>{Math.round(checkpoint.wind_mph)}</td>
              <td>{checkpoint.rain_in_hr.toFixed(2)}</td>
              <td>{checkpoint.snow_in_hr.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="hint">Wind in mph, rain and snow in inches an hour, forecast for the time the truck arrives.</p>
    </section>
  )
})
