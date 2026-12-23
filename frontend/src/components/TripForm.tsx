import { useState } from 'react'
import type { Place, Trip } from '../lib/api'
import { toLocalInput } from '../lib/format'
import { PlaceInput } from './PlaceInput'

const HOUR = 3_600_000
const EXAMPLE = {
  origin: { label: 'Chicago, Illinois, US', lat: 41.8756, lon: -87.6244 },
  destination: { label: 'Dallas, Texas, US', lat: 32.7763, lon: -96.7969 },
}

interface Props { busy: boolean; onSubmit: (trip: Trip) => void }

export function TripForm({ busy, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(EXAMPLE.origin)
  const [destination, setDestination] = useState<Place | null>(EXAMPLE.destination)
  const [departure, setDeparture] = useState(() => toLocalInput(new Date(Math.ceil(Date.now() / HOUR) * HOUR)))
  const [load, setLoad] = useState('42000')
  const [interval, setInterval] = useState(25)
  const [problem, setProblem] = useState('')

  function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!origin || !destination) {
      setProblem(`Pick ${origin ? 'a destination' : 'an origin'} from the list of suggestions.`)
      return
    }
    setProblem('')
    onSubmit({ origin, destination, departure: new Date(departure).toISOString(), load_lb: Number(load), interval_miles: interval })
  }

  return (
    <form className="trip" onSubmit={submit}>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />
      <div className="pair">
        <div className="field">
          <label htmlFor="departure">Departure (your time)</label>
          <input id="departure" type="datetime-local" required value={departure} onChange={(e) => setDeparture(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="load">Load (lb)</label>
          <input id="load" type="number" required min={0} max={200000} step="any" value={load} onChange={(e) => setLoad(e.target.value)} />
        </div>
      </div>
      <fieldset className="field">
        <legend>Check weather every</legend>
        <div className="choices">
          {[10, 25, 50].map((miles) => (
            <label key={miles}>
              <input type="radio" name="interval" checked={interval === miles} onChange={() => setInterval(miles)} />
              <span>{miles} miles</span>
            </label>
          ))}
        </div>
      </fieldset>
      {problem && <p className="problem" role="alert">{problem}</p>}
      <button className="primary" disabled={busy}>{busy ? 'Checking roads and weather…' : 'Compare routes'}</button>
    </form>
  )
}
