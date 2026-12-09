import { useState } from 'react'
import type { Place, TripRequest } from '../types'
import PlaceInput from './PlaceInput'

function defaultDeparture() {
  const d = new Date(Date.now() + 60 * 60 * 1000)
  d.setMinutes(0, 0, 0)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`
}

interface Props {
  busy: boolean
  onSubmit: (t: TripRequest) => void
}

export default function TripForm({ busy, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null)
  const [destination, setDestination] = useState<Place | null>(null)
  const [departure, setDeparture] = useState(defaultDeparture)
  const [load, setLoad] = useState('38000')
  const [spacing, setSpacing] = useState(25)
  const [tried, setTried] = useState(false)

  const loadNum = Number(load)
  const problems = [
    !origin && 'Pick an origin from the suggestions.',
    !destination && 'Pick a destination from the suggestions.',
    !departure && 'Set a departure time.',
    !(loadNum > 0 && loadNum <= 120000) && 'Load must be 1–120,000 lb.',
  ].filter(Boolean) as string[]

  return (
    <form
      className="trip"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setTried(true)
        if (problems.length || !origin || !destination) return
        onSubmit({
          origin,
          destination,
          departure: new Date(departure).toISOString(),
          load_lb: loadNum,
          interval_mi: spacing,
        })
      }}
    >
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} placeholder="e.g. Chicago, IL" />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} placeholder="e.g. Denver, CO" />
      <div className="row2">
        <div className="field">
          <label htmlFor="dep">Departure</label>
          <input id="dep" type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="load">Load (lb)</label>
          <input id="load" type="number" inputMode="numeric" min={1} max={120000} step={1} value={load} onChange={(e) => setLoad(e.target.value)} />
        </div>
      </div>
      <div className="field">
        <span className="label">Weather checkpoint every</span>
        <div className="seg" role="radiogroup" aria-label="Checkpoint spacing">
          {[10, 25, 50].map((m) => (
            <button key={m} type="button" role="radio" aria-checked={spacing === m} className={spacing === m ? "on" : ""} onClick={() => setSpacing(m)}>
              {m} mi
            </button>
          ))}
        </div>
      </div>
      {tried && problems.length > 0 && <p className="hint warn">{problems[0]}</p>}
      <button className="primary" type="submit" disabled={busy}>
        {busy ? 'Planning…' : 'Plan routes'}
      </button>
    </form>
  )
}
