import { useEffect, useRef } from 'react'
import { LAYER_INFO, LEVELS, LEVEL_COLORS, fmtDayTime } from '../risk'
import type { HeatLayerName, Heatmap } from '../types'

interface Props {
  heat: Heatmap | null
  loading: boolean
  error: string
  hour: number
  setHour: (h: number | ((h: number) => number)) => void
  layer: HeatLayerName
  setLayer: (l: HeatLayerName) => void
  show: boolean
  setShow: (v: boolean) => void
  playing: boolean
  setPlaying: (v: boolean) => void
  departure?: string
  onRetry: () => void
}

export default function HeatControls({ heat, loading, error, hour, setHour, layer, setLayer, show, setShow, playing, setPlaying, departure, onRetry }: Props) {
  const timer = useRef<number | null>(null)
  useEffect(() => {
    if (!playing || !heat) return
    timer.current = window.setInterval(() => setHour((h) => (h >= heat.hours ? 0 : h + 1)), 450)
    return () => {
      if (timer.current) window.clearInterval(timer.current)
    }
  }, [playing, heat, setHour])

  const when = heat ? new Date(new Date(heat.start).getTime() + hour * 3600e3) : null
  const sinceDep = when && departure ? Math.round((when.getTime() - new Date(departure).getTime()) / 3600e3) : null

  return (
    <div className="heatbar">
      <div className="heat-top">
        <label className="toggle">
          <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} /> Weather heatmap
        </label>
        <div className="seg small" role="radiogroup" aria-label="Heatmap layer">
          {(Object.keys(LAYER_INFO) as HeatLayerName[]).map((l) => (
            <button key={l} type="button" role="radio" aria-checked={layer === l} className={layer === l ? 'on' : ''} onClick={() => setLayer(l)} disabled={!show}>
              {LAYER_INFO[l].label}
            </button>
          ))}
        </div>
        <div className="legend" aria-label="Risk colours">
          {LEVELS.map((l, i) => (
            <span key={l}>
              <i style={{ background: LEVEL_COLORS[i] }} />
              {l}
            </span>
          ))}
        </div>
      </div>
      {loading && <div className="heat-status">Loading 48-hour corridor forecast…</div>}
      {error && (
        <div className="heat-status warn">
          {error}{' '}
          <button type="button" className="link" onClick={onRetry}>
            Try again
          </button>
        </div>
      )}
      {heat && (
        <div className="slider-row">
          <button type="button" className="play" onClick={() => setPlaying(!playing)} aria-label={playing ? 'Pause' : 'Play forecast'}>
            {playing ? '❚❚' : '▶'}
          </button>
          <input
            type="range"
            min={0}
            max={heat.hours}
            step={1}
            value={hour}
            onChange={(e) => {
              setPlaying(false)
              setHour(Number(e.target.value))
            }}
            aria-label="Forecast hour"
          />
          <div className="when">
            <b>{when && fmtDayTime(when)}</b>
            <small>{sinceDep == null ? '' : sinceDep === 0 ? 'departure' : `departure ${sinceDep > 0 ? '+' : ''}${sinceDep}h`}</small>
          </div>
        </div>
      )}
    </div>
  )
}
