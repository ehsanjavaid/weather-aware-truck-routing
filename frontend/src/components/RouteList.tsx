import type { Plan, Route } from '../lib/api'
import { formatDuration, formatTime } from '../lib/format'
import { RISKS } from '../lib/risk'

function RiskMiles({ route }: { route: Route }) {
  const present = RISKS.map((risk, i) => ({ ...risk, miles: route.miles_by_risk[i] })).filter((risk) => risk.miles > 0)
  return (
    <>
      <div className="risk-bar" aria-hidden="true">
        {present.map((risk) => <i key={risk.name} style={{ flexGrow: risk.miles, background: risk.color }} />)}
      </div>
      <ul className="risk-miles">
        {present.map((risk) => (
          <li key={risk.name}><i style={{ background: risk.color }} />{risk.name} {Math.round(risk.miles)} mi</li>
        ))}
      </ul>
    </>
  )
}

interface Props { plan: Plan; selected: number; onSelect: (index: number) => void }

export function RouteList({ plan, selected, onSelect }: Props) {
  return (
    <section aria-label="Routes">
      {!plan.can_travel && (
        <p className="problem" role="alert">
          Every route has No Travel conditions at this departure. Leave at another time or carry a lighter load.
        </p>
      )}
      {plan.missing_routes > 0 && <p className="hint">Only {plan.routes.length} clearly different routes exist for this trip.</p>}
      <ol className="routes">
        {plan.routes.map((route, i) => (
          <li key={i}>
            <button className="route" aria-pressed={i === selected} onClick={() => onSelect(i)}>
              {i === 0 && <span className="best">{plan.can_travel ? 'Recommended' : 'Least risk'}</span>}
              <strong>{route.name}</strong>
              <span className="facts">
                <b>{formatDuration(route.duration_seconds)}</b> {Math.round(route.miles).toLocaleString()} mi, arrives {formatTime(route.arrival)}
              </span>
              <RiskMiles route={route} />
              <span className="average">Average risk {route.average_risk.toFixed(2)} of 4</span>
              {i === 0 && <span className="reason">{plan.reason}</span>}
            </button>
          </li>
        ))}
      </ol>
      <p className="hint">Times are driving only, at up to 65 mph. Rest stops and traffic are not included.</p>
    </section>
  )
}
