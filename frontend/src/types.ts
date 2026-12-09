export type LatLon = [number, number]

export interface Place {
  label: string
  lat: number
  lon: number
}

export type LevelName = 'Low' | 'Moderate' | 'High' | 'Severe' | 'No Travel'

export interface Checkpoint {
  mile: number
  lat: number
  lon: number
  eta: string
  miles_covered: number
  level: number | null
  label: string
  causes?: string[]
  wind_mph?: number
  gust_mph?: number
  rain_in?: number
  snow_in?: number
}

export interface RouteResult {
  id: string
  rank: number
  recommended: boolean
  summary: string
  distance_mi: number
  duration_h: number
  departure: string
  arrival: string
  geometry: LatLon[]
  geometry_t: number[]
  checkpoints: Checkpoint[]
  miles_by_level: Record<LevelName, number>
  avg_risk: number | null
  max_level: number | null
  worst_checkpoint: Checkpoint | null
  forecast_gaps: number
}

export interface Bounds {
  south: number
  west: number
  north: number
  east: number
}

export interface PlanResult {
  routes: RouteResult[]
  recommendation: { route: string; reason: string }
  bounds: Bounds
  inputs: { departure: string; load_lb: number; interval_mi: number }
}

export type HeatLayerName = 'risk' | 'wind' | 'rain' | 'snow'

export interface Heatmap {
  bounds: Bounds
  rows: number
  cols: number
  start: string
  hours: number
  layers: Record<HeatLayerName, (number | null)[][]>
}

export interface TripRequest {
  origin: Place
  destination: Place
  departure: string
  load_lb: number
  interval_mi: number
}
