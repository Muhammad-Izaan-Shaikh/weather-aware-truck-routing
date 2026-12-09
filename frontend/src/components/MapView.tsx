import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useMemo, useRef } from 'react'
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { fmtDayTime, fmtDuration, fmtMiles, heatRGBA, heatValue, levelColor } from '../risk'
import type { Checkpoint, HeatLayerName, Heatmap, LatLon, PlanResult, RouteResult } from '../types'

const renderer = L.canvas({ padding: 0.5 })

function FitTo({ plan }: { plan: PlanResult | null }) {
  const map = useMap()
  useEffect(() => {
    if (!plan) return
    const b = plan.bounds
    map.fitBounds([[b.south, b.west], [b.north, b.east]], { paddingTopLeft: [20, 20], paddingBottomRight: [20, 130] })
  }, [plan, map])
  return null
}

/** The forecast grid painted into a tiny canvas and stretched over the corridor; the browser's
 *  image smoothing turns the grid into a continuous heatmap. Moving the slider only repaints
 *  16x16 pixels, so it stays smooth. */
function HeatOverlay({ heat, hour, layer }: { heat: Heatmap; hour: number; layer: HeatLayerName }) {
  const map = useMap()
  const canvas = useMemo(() => document.createElement('canvas'), [])
  const overlay = useRef<L.ImageOverlay | null>(null)

  useEffect(() => {
    // One transparent cell of margin on every side so smoothing fades the edges out.
    canvas.width = heat.cols + 2
    canvas.height = heat.rows + 2
    const b = heat.bounds
    const dLon = (b.east - b.west) / heat.cols
    const y = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
    const lat = (v: number) => (360 / Math.PI) * Math.atan(Math.exp(v)) - 90
    const dY = (y(b.north) - y(b.south)) / heat.rows
    const outer: L.LatLngBoundsExpression = [
      [lat(y(b.south) - dY), b.west - dLon],
      [lat(y(b.north) + dY), b.east + dLon],
    ]
    const o = L.imageOverlay('', outer, { opacity: 1, className: 'heat', interactive: false })
    o.addTo(map)
    overlay.current = o
    return () => {
      o.remove()
      overlay.current = null
    }
  }, [heat, map, canvas])

  useEffect(() => {
    const ctx = canvas.getContext('2d')!
    const W = heat.cols + 2
    const img = ctx.createImageData(W, heat.rows + 2)
    const vals = heat.layers[layer][hour] ?? []
    vals.forEach((v, i) => {
      const [r, g, b, a] = v == null ? [0, 0, 0, 0] : heatRGBA(heatValue(layer, v))
      const px = (Math.floor(i / heat.cols) + 1) * W + (i % heat.cols) + 1
      img.data.set([r, g, b, a], px * 4)
    })
    ctx.putImageData(img, 0, 0)
    overlay.current?.setUrl(canvas.toDataURL())
  }, [heat, hour, layer, canvas])

  return null
}

function segmentsByLevel(r: RouteResult) {
  const dep = new Date(r.departure).getTime()
  const cps = r.checkpoints.map((c) => ({ t: (new Date(c.eta).getTime() - dep) / 1000, level: c.level }))
  const out: { level: number | null; pts: LatLon[] }[] = []
  let k = 0
  r.geometry.forEach((p, i) => {
    const t = r.geometry_t[i]
    while (k < cps.length - 1 && Math.abs(cps[k + 1].t - t) <= Math.abs(cps[k].t - t)) k++
    const level = cps[k]?.level ?? null
    const last = out[out.length - 1]
    if (last && last.level === level) last.pts.push(p)
    else out.push({ level, pts: last ? [last.pts[last.pts.length - 1], p] : [p] })
  })
  return out
}

/** Where the truck is `secs` after departure, interpolated along the route. */
export function positionAt(r: RouteResult, secs: number): LatLon | null {
  const t = r.geometry_t
  if (secs < 0 || secs > t[t.length - 1]) return null
  let lo = 0
  let hi = t.length - 1
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1
    if (t[mid] <= secs) lo = mid
    else hi = mid
  }
  const f = t[hi] === t[lo] ? 0 : (secs - t[lo]) / (t[hi] - t[lo])
  const [a, b] = [r.geometry[lo], r.geometry[hi]]
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]
}

function CheckpointTip({ c }: { c: Checkpoint }) {
  return (
    <div className="tip">
      <b style={{ color: levelColor(c.level) }}>{c.label}</b>
      {c.causes && c.causes.length > 0 && <span> ({c.causes.join(', ')})</span>}
      <div>
        Mile {Math.round(c.mile)} · ETA {fmtDayTime(c.eta)}
      </div>
      {c.level != null && (
        <div>
          Wind {Math.round(c.wind_mph!)} mph (gusts {Math.round(c.gust_mph!)}) · Rain {c.rain_in!.toFixed(2)} in/hr · Snow {c.snow_in!.toFixed(1)} in/hr
        </div>
      )}
    </div>
  )
}

interface Props {
  plan: PlanResult | null
  selected: string
  onSelect: (id: string) => void
  heat: Heatmap | null
  hour: number
  layer: HeatLayerName
  showHeat: boolean
}

export default function MapView({ plan, selected, onSelect, heat, hour, layer, showHeat }: Props) {
  const sel = plan?.routes.find((r) => r.id === selected)
  const segs = useMemo(() => (sel ? segmentsByLevel(sel) : []), [sel])
  const truck = useMemo(() => {
    if (!sel || !heat) return null
    const secs = (new Date(heat.start).getTime() + hour * 3600e3 - new Date(sel.departure).getTime()) / 1000
    return positionAt(sel, secs)
  }, [sel, heat, hour])
  const others = plan?.routes.filter((r) => r.id !== selected) ?? []
  const first = plan?.routes[0]

  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} className="map" preferCanvas renderer={renderer} zoomControl>
      <TileLayer
        url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
        attribution='Basemap &copy; Esri · Weather: <a href="https://open-meteo.com/">Open-Meteo</a> · Routing: <a href="https://project-osrm.org/">OSRM</a> on <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        maxZoom={16}
      />
      <TileLayer url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}" maxZoom={16} pane="overlayPane" opacity={0.9} />
      <FitTo plan={plan} />
      {heat && showHeat && <HeatOverlay heat={heat} hour={hour} layer={layer} />}

      {others.map((r) => (
        <Polyline key={r.id} positions={r.geometry} pathOptions={{ color: '#5b6472', weight: 5, opacity: 0.55, dashArray: '8 7' }} eventHandlers={{ click: () => onSelect(r.id) }}>
          <Tooltip sticky>
            Route {r.id} · {fmtDuration(r.duration_h)} · {fmtMiles(r.distance_mi)} · click to select
          </Tooltip>
        </Polyline>
      ))}

      {sel && (
        <>
          <Polyline positions={sel.geometry} pathOptions={{ color: '#ffffff', weight: 10, opacity: 0.9 }} interactive={false} />
          {segs.map((s, i) => (
            <Polyline key={i} positions={s.pts} pathOptions={{ color: levelColor(s.level), weight: 6, opacity: 1 }}>
              <Tooltip sticky>
                Route {sel.id}{sel.recommended ? ' (recommended)' : ''} · {fmtDuration(sel.duration_h)} · {fmtMiles(sel.distance_mi)} · arrives {fmtDayTime(sel.arrival)}
              </Tooltip>
            </Polyline>
          ))}
          {sel.checkpoints.map((c) => (
            <CircleMarker key={c.mile} center={[c.lat, c.lon]} radius={5} pathOptions={{ color: '#fff', weight: 1.5, fillColor: levelColor(c.level), fillOpacity: 1 }}>
              <Tooltip>
                <CheckpointTip c={c} />
              </Tooltip>
            </CircleMarker>
          ))}
        </>
      )}

      {first && (
        <>
          <CircleMarker center={first.geometry[0]} radius={8} pathOptions={{ color: '#fff', weight: 2, fillColor: '#1f2937', fillOpacity: 1 }}>
            <Tooltip>Origin</Tooltip>
          </CircleMarker>
          <CircleMarker center={first.geometry[first.geometry.length - 1]} radius={8} pathOptions={{ color: '#1f2937', weight: 3, fillColor: '#fff', fillOpacity: 1 }}>
            <Tooltip>Destination</Tooltip>
          </CircleMarker>
        </>
      )}

      {truck && sel && (
        <CircleMarker center={truck} radius={9} pathOptions={{ color: '#fff', weight: 3, fillColor: '#2563eb', fillOpacity: 1 }}>
          <Tooltip permanent direction="top" offset={[0, -10]} className="truck-tip">
            Truck on Route {sel.id}
          </Tooltip>
        </CircleMarker>
      )}
    </MapContainer>
  )
}
