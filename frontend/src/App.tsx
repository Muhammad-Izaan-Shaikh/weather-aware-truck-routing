import { useCallback, useRef, useState } from 'react'
import { fetchHeatmap, planTrip } from './api'
import HeatControls from './components/HeatControls'
import MapView from './components/MapView'
import RouteCards from './components/RouteCards'
import TripForm from './components/TripForm'
import type { HeatLayerName, Heatmap, PlanResult, TripRequest } from './types'

export default function App() {
  const [plan, setPlan] = useState<PlanResult | null>(null)
  const [selected, setSelected] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [heat, setHeat] = useState<Heatmap | null>(null)
  const [heatLoading, setHeatLoading] = useState(false)
  const [heatError, setHeatError] = useState('')
  const [hour, setHour] = useState(0)
  const [layer, setLayer] = useState<HeatLayerName>('risk')
  const [showHeat, setShowHeat] = useState(true)
  const [playing, setPlaying] = useState(false)
  const ctl = useRef<AbortController | null>(null)

  const loadHeat = useCallback(async (p: PlanResult, signal: AbortSignal) => {
    setHeatLoading(true)
    setHeatError('')
    try {
      setHeat(await fetchHeatmap(p.bounds, p.inputs.departure, p.inputs.load_lb, signal))
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setHeatError(`Heatmap unavailable: ${(e as Error).message}`)
    } finally {
      setHeatLoading(false)
    }
  }, [])

  const run = useCallback(async (trip: TripRequest) => {
    ctl.current?.abort()
    const c = new AbortController()
    ctl.current = c
    setBusy(true)
    setError('')
    setHeat(null)
    setHeatError('')
    setPlaying(false)
    setHour(0)
    try {
      const p = await planTrip(trip, c.signal)
      setPlan(p)
      setSelected(p.recommendation.route)
      setBusy(false)
      await loadHeat(p, c.signal)
    } catch (e) {
      if ((e as Error).name !== 'AbortError') {
        setError((e as Error).message)
        setBusy(false)
      }
    }
  }, [loadHeat])

  return (
    <div className="app">
      <aside className="side">
        <header>
          <h1>Weather-aware truck routing</h1>
          <p>Compare three routes by forecast weather at the truck's arrival time at each checkpoint.</p>
        </header>
        <TripForm busy={busy} onSubmit={run} />
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        {plan && !busy && <RouteCards plan={plan} selected={selected} onSelect={setSelected} />}
        <footer>
          Risk rules: wind, rain and snow bands from the brief, with load limits for high wind. Times shown in your local time zone.
        </footer>
      </aside>
      <main className="mapwrap">
        <MapView plan={plan} selected={selected} onSelect={setSelected} heat={heat} hour={hour} layer={layer} showHeat={showHeat} />
        {busy && <div className="mapmsg">Finding routes and forecasts…</div>}
        {!plan && !busy && <div className="mapmsg idle">Enter a trip to compare routes.</div>}
        {plan && (
          <HeatControls
            heat={heat}
            loading={heatLoading}
            error={heatError}
            hour={hour}
            setHour={setHour}
            layer={layer}
            setLayer={setLayer}
            show={showHeat}
            setShow={setShowHeat}
            playing={playing}
            setPlaying={setPlaying}
            departure={plan.inputs.departure}
            onRetry={() => ctl.current && loadHeat(plan, ctl.current.signal)}
          />
        )}
      </main>
    </div>
  )
}
