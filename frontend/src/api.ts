import type { Bounds, Heatmap, PlanResult, Place, TripRequest } from './types'

async function call<T>(url: string, init?: RequestInit, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { ...init, signal })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.error || `Request failed (${res.status})`)
  return body as T
}

const post = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const searchPlaces = (q: string, signal?: AbortSignal) =>
  call<{ results: Place[] }>(`/api/places?q=${encodeURIComponent(q)}`, undefined, signal).then((r) => r.results)

export const planTrip = (trip: TripRequest, signal?: AbortSignal) =>
  call<PlanResult>('/api/plan', post(trip), signal)

export const fetchHeatmap = (bounds: Bounds, start: string, load_lb: number, signal?: AbortSignal) =>
  call<Heatmap>('/api/heatmap', post({ bounds, start, load_lb }), signal)
