export interface Place { label: string; lat: number; lon: number }

export interface Checkpoint {
  mile: number; lat: number; lon: number; eta: string; risk: number
  wind_mph: number; rain_in_hr: number; snow_in_hr: number
}

export interface Route {
  name: string; miles: number; duration_seconds: number; arrival: string
  miles_by_risk: number[]; average_risk: number; worst_risk: number
  checkpoints: Checkpoint[]
  stretches: { risk: number; line: [number, number][] }[]
}

export interface Heatmap {
  rows: number; cols: number
  bounds: { north: number; south: number; east: number; west: number }
  cells: [number, number][]
  severity: number[][] // one row per cell, one value per hour after departure
}

export interface Plan {
  departure: string; load_lb: number; interval_miles: number
  routes: Route[] // best first
  can_travel: boolean; reason: string; missing_routes: number
  heatmap: Heatmap
}

export interface Trip {
  origin: Place; destination: Place
  departure: string; load_lb: number; interval_miles: number
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch (error) {
    if (init?.signal?.aborted) throw error
    throw new Error('Cannot reach the server. Check your connection and try again.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) throw new Error(body?.message ?? 'Something went wrong on the server. Try again.')
  return body
}

export const searchPlaces = (query: string, signal: AbortSignal) =>
  request<Place[]>(`/api/places?q=${encodeURIComponent(query)}`, { signal })

export const planTrip = (trip: Trip) =>
  request<Plan>('/api/plan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(trip) })
