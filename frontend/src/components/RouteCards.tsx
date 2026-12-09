import { LEVELS, LEVEL_COLORS, fmtDayTime, fmtDuration, fmtMiles } from '../risk'
import type { PlanResult, RouteResult } from '../types'

function LevelBar({ r }: { r: RouteResult }) {
  const total = LEVELS.reduce((s, l) => s + r.miles_by_level[l], 0) || 1
  return (
    <div className="levelbar" aria-label="Miles by risk level">
      {LEVELS.map((l, i) =>
        r.miles_by_level[l] > 0 ? (
          <span key={l} style={{ width: `${(100 * r.miles_by_level[l]) / total}%`, background: LEVEL_COLORS[i] }} title={`${l}: ${fmtMiles(r.miles_by_level[l])}`} />
        ) : null,
      )}
    </div>
  )
}

function Card({ r, selected, onSelect }: { r: RouteResult; selected: boolean; onSelect: () => void }) {
  const m = r.miles_by_level
  const flagged = (['No Travel', 'Severe', 'High', 'Moderate'] as const).filter((l) => m[l] >= 0.5)
  return (
    <button type="button" className={`card${selected ? ' sel' : ''}${r.recommended ? ' rec' : ''}`} onClick={onSelect} aria-pressed={selected}>
      <div className="card-head">
        <span className="rid">Route {r.id}</span>
        {r.recommended ? <span className="badge">Recommended</span> : <span className="rank">#{r.rank}</span>}
        <span className="via">{r.summary ? `via ${r.summary}` : ''}</span>
      </div>
      <div className="card-stats">
        <div>
          <b>{fmtDuration(r.duration_h)}</b>
          <small>{fmtMiles(r.distance_mi)}</small>
        </div>
        <div>
          <b>{fmtDayTime(r.arrival)}</b>
          <small>arrival</small>
        </div>
        <div>
          <b>{r.avg_risk == null ? '–' : r.avg_risk.toFixed(2)}</b>
          <small>avg risk (0–4)</small>
        </div>
      </div>
      <LevelBar r={r} />
      <div className="flags">
        {flagged.length === 0 ? (
          <span className="ok">Low risk the whole way</span>
        ) : (
          flagged.map((l) => (
            <span key={l} className="flag" style={{ borderColor: LEVEL_COLORS[LEVELS.indexOf(l)] }}>
              {fmtMiles(m[l])} {l}
            </span>
          ))
        )}
        {r.forecast_gaps > 0 && <span className="flag gap">{r.forecast_gaps} checkpoints without forecast</span>}
      </div>
    </button>
  )
}

export default function RouteCards({ plan, selected, onSelect }: { plan: PlanResult; selected: string; onSelect: (id: string) => void }) {
  const rec = plan.routes.find((r) => r.recommended)!
  return (
    <section className="results" aria-live="polite">
      <div className="verdict">
        <div className="verdict-title">
          Take <b>Route {rec.id}</b>
        </div>
        <p>{plan.recommendation.reason}</p>
        <small>Ranked by No Travel miles, then Severe miles, High miles, average risk, and travel time.</small>
      </div>
      {plan.routes.length < 3 && <p className="hint">Only {plan.routes.length} distinct route{plan.routes.length > 1 ? 's' : ''} exist between these places.</p>}
      {[...plan.routes]
        .sort((a, b) => a.rank - b.rank)
        .map((r) => (
          <Card key={r.id} r={r} selected={r.id === selected} onSelect={() => onSelect(r.id)} />
        ))}
    </section>
  )
}
