import type { HeatLayerName, LevelName } from './types'

export const LEVELS: LevelName[] = ['Low', 'Moderate', 'High', 'Severe', 'No Travel']
export const LEVEL_COLORS = ['#2e9d5b', '#e3b505', '#f07c1f', '#d7263d', '#6b1d8f']
export const GAP_COLOR = '#8a8f98'

export const levelColor = (level: number | null) => (level == null ? GAP_COLOR : LEVEL_COLORS[level])

// Lower edges of Moderate, High, Severe, No Travel (same table as the backend).
const BOUNDS: Record<Exclude<HeatLayerName, 'risk'>, number[]> = {
  wind: [25, 35, 45, 55],
  rain: [0.1, 0.25, 0.5, 1.0],
  snow: [0.5, 1.0, 2.0, 3.0],
}

/** 0..4 position of a raw value within its risk bands. */
export function heatValue(layer: HeatLayerName, v: number): number {
  if (layer === 'risk') return v
  const edges = [0, ...BOUNDS[layer]]
  for (let i = 0; i < 4; i++) {
    if (v < edges[i + 1]) return i + (v - edges[i]) / (edges[i + 1] - edges[i])
  }
  return 4
}

const RGB = LEVEL_COLORS.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)))

/** Colour for a continuous 0..4 value; calm areas stay nearly transparent so the map shows through. */
export function heatRGBA(x: number): [number, number, number, number] {
  const c = Math.max(0, Math.min(4, x))
  const i = Math.min(3, Math.floor(c))
  const t = c - i
  const [a, b] = [RGB[i], RGB[i + 1]]
  const alpha = c < 0.35 ? 0 : Math.min(200, 60 + c * 45)
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, alpha]
}

export const LAYER_INFO: Record<HeatLayerName, { label: string; unit: string; digits: number }> = {
  risk: { label: 'Overall risk', unit: '', digits: 1 },
  wind: { label: 'Wind', unit: 'mph', digits: 0 },
  rain: { label: 'Rain', unit: 'in/hr', digits: 2 },
  snow: { label: 'Snow', unit: 'in/hr', digits: 1 },
}

const timeFmt = new Intl.DateTimeFormat(undefined, { weekday: 'short', hour: 'numeric', minute: '2-digit' })
const dayFmt = new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export const fmtTime = (iso: string) => timeFmt.format(new Date(iso))
export const fmtDayTime = (iso: string | Date) => dayFmt.format(typeof iso === 'string' ? new Date(iso) : iso)

export function fmtDuration(hours: number) {
  const h = Math.floor(hours)
  const m = Math.round((hours - h) * 60)
  return m === 60 ? `${h + 1}h 0m` : `${h}h ${m}m`
}

export const fmtMiles = (mi: number) => `${Math.round(mi).toLocaleString()} mi`
