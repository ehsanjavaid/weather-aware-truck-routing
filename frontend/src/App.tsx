import { useCallback, useState } from 'react'
import { CheckpointTable } from './components/CheckpointTable'
import { ForecastSlider } from './components/ForecastSlider'
import { RouteList } from './components/RouteList'
import { TripForm } from './components/TripForm'
import { TripMap } from './components/TripMap'
import { planTrip, type Plan, type Trip } from './lib/api'

export function App() {
  const [plan, setPlan] = useState<Plan | null>(null)
  const [selected, setSelected] = useState(0)
  const [hour, setHour] = useState(0)
  const [picked, setPicked] = useState<{ index: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(trip: Trip) {
    setBusy(true)
    setError('')
    try {
      const next = await planTrip(trip)
      setPicked(null)
      setSelected(0)
      setHour(0)
      setPlan(next)
    } catch (problem) {
      setError((problem as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const pick = useCallback((index: number) => setPicked({ index }), [])

  return (
    <main>
      <div className="panel">
        <header>
          <h1>Truck weather routes</h1>
          <p>Compare three routes by weather, load and driving time.</p>
        </header>
        <TripForm busy={busy} onSubmit={submit} />
        {error && <p className="problem" role="alert">{error}</p>}
        {plan && (
          <div className={busy ? 'results stale' : 'results'}>
            <RouteList plan={plan} selected={selected} onSelect={setSelected} />
            <CheckpointTable route={plan.routes[selected]} onPick={pick} />
          </div>
        )}
      </div>
      <div className="stage">
        <TripMap plan={plan} selected={selected} hour={hour} picked={picked} onSelect={setSelected} />
        {plan && <ForecastSlider departure={plan.departure} hour={hour} onChange={setHour} />}
      </div>
    </main>
  )
}
