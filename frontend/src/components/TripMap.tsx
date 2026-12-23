import type { FeatureCollection } from 'geojson'
import { LngLatBounds, Map, Marker, NavigationControl, Popup, setWorkerUrl, type CanvasSource, type ExpressionSpecification, type GeoJSONSource } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import type { Checkpoint, Plan } from '../lib/api'
import { formatTime } from '../lib/format'
import { HeatPainter } from '../lib/heat'
import { RISKS } from '../lib/risk'
import { truckPosition } from '../lib/truck'

setWorkerUrl(workerUrl) // MapLibre 6 loads its worker from a separate file

const STYLE = 'https://tiles.openfreemap.org/styles/positron'
const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }
const RISK_COLOR = ['match', ['get', 'risk'], ...RISKS.flatMap((risk, i) => [i, risk.color]), '#888'] as unknown as ExpressionSpecification

/** One value for the chosen route, another for the rest. */
const byChoice = (selected: number, chosen: number, other: number): ExpressionSpecification =>
  ['case', ['==', ['get', 'route'], selected], chosen, other]

function stretchFeatures(plan: Plan): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: plan.routes.flatMap((route, r) => route.stretches.map((stretch) => ({
      type: 'Feature' as const, properties: { route: r, risk: stretch.risk }, geometry: { type: 'LineString' as const, coordinates: stretch.line },
    }))),
  }
}

function checkpointFeatures(plan: Plan): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: plan.routes.flatMap((route, r) => route.checkpoints.map((c, i) => ({
      type: 'Feature' as const, properties: { route: r, index: i, risk: c.risk }, geometry: { type: 'Point' as const, coordinates: [c.lon, c.lat] },
    }))),
  }
}

function popupContent(checkpoint: Checkpoint) {
  const box = document.createElement('div')
  const line = (tag: string, text: string) => box.appendChild(document.createElement(tag)).append(text)
  line('strong', `${RISKS[checkpoint.risk].name} risk at mile ${Math.round(checkpoint.mile)}`)
  line('p', `Truck arrives ${formatTime(checkpoint.eta)}`)
  line('p', `Wind ${Math.round(checkpoint.wind_mph)} mph, rain ${checkpoint.rain_in_hr.toFixed(2)} in/hr, snow ${checkpoint.snow_in_hr.toFixed(1)} in/hr`)
  return box
}

interface Props {
  plan: Plan | null; selected: number; hour: number
  picked: { index: number } | null // a checkpoint chosen in the table
  onSelect: (index: number) => void
}

export function TripMap({ plan, selected, hour, picked, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<Map | null>(null)
  const popup = useRef<Popup | null>(null)
  const truck = useRef<Marker | null>(null)
  const painter = useRef<HeatPainter | null>(null)
  const latest = useRef({ plan, onSelect })
  latest.current = { plan, onSelect }
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let m: Map
    try {
      m = new Map({ container: container.current!, style: STYLE, center: [-96, 38.5], zoom: 3.6, attributionControl: { compact: true } })
    } catch {
      setFailed(true) // the browser has no WebGL
      return
    }
    map.current = m
    m.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    popup.current = new Popup({ offset: 10, maxWidth: '260px', closeOnClick: false }) // the click handler below closes it
    const icon = document.createElement('div')
    icon.className = 'truck'
    icon.setAttribute('aria-label', 'Truck position')
    icon.innerHTML = '<svg viewBox="0 0 24 24"><path d="M2 6h12v10H2zM15 9h4l3 4v3h-7z"/><circle cx="7" cy="17.5" r="2.2"/><circle cx="17.5" cy="17.5" r="2.2"/></svg>'
    truck.current = new Marker({ element: icon })

    m.on('load', () => {
      const firstLabel = m.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
      m.addSource('routes', { type: 'geojson', data: EMPTY })
      m.addSource('checkpoints', { type: 'geojson', data: EMPTY })
      const round = { 'line-cap': 'round', 'line-join': 'round' } as const
      m.addLayer({ id: 'route-casing', type: 'line', source: 'routes', layout: round, paint: { 'line-color': '#17212b' } }, firstLabel)
      m.addLayer({ id: 'route-line', type: 'line', source: 'routes', layout: round, paint: { 'line-color': RISK_COLOR } }, firstLabel)
      m.addLayer({ id: 'checkpoint', type: 'circle', source: 'checkpoints', paint: { 'circle-color': '#fff', 'circle-stroke-color': RISK_COLOR } })

      m.on('click', (event) => {
        const { plan, onSelect } = latest.current
        const near = 6
        const [hit] = m.queryRenderedFeatures(
          [[event.point.x - near, event.point.y - near], [event.point.x + near, event.point.y + near]], { layers: ['checkpoint', 'route-line'] })
        popup.current!.remove()
        if (!hit || !plan) return
        const { route, index } = hit.properties
        onSelect(route)
        if (index !== undefined) {
          const checkpoint = plan.routes[route].checkpoints[index]
          popup.current!.setLngLat([checkpoint.lon, checkpoint.lat]).setDOMContent(popupContent(checkpoint)).addTo(m)
        }
      })
      for (const layer of ['checkpoint', 'route-line']) {
        m.on('mouseenter', layer, () => { m.getCanvas().style.cursor = 'pointer' })
        m.on('mouseleave', layer, () => { m.getCanvas().style.cursor = '' })
      }
      setReady(true)
    })
    return () => { m.remove(); map.current = null; setReady(false) }
  }, [])

  // A new plan: replace the routes, checkpoints and heatmap image, then fit the trip.
  useEffect(() => {
    const m = map.current
    if (!ready || !m || !plan) return
    popup.current!.remove()
    m.getSource<GeoJSONSource>('routes')!.setData(stretchFeatures(plan))
    m.getSource<GeoJSONSource>('checkpoints')!.setData(checkpointFeatures(plan))

    painter.current = new HeatPainter(plan.heatmap)
    painter.current.paint(0)
    if (m.getLayer('heat')) m.removeLayer('heat')
    if (m.getSource('heat')) m.removeSource('heat')
    const { north, south, east, west } = plan.heatmap.bounds
    m.addSource('heat', {
      type: 'canvas', canvas: painter.current.canvas, animate: false,
      coordinates: [[west, north], [east, north], [east, south], [west, south]],
    })
    m.addLayer({ id: 'heat', type: 'raster', source: 'heat', paint: { 'raster-fade-duration': 0 } }, 'route-casing')

    const bounds = new LngLatBounds()
    plan.routes.forEach((route) => route.checkpoints.forEach((c) => bounds.extend([c.lon, c.lat])))
    m.fitBounds(bounds, { padding: { top: 50, left: 50, right: 60, bottom: 180 }, duration: 800 })
  }, [ready, plan])

  // The chosen route is wider and drawn on top of the others.
  useEffect(() => {
    const m = map.current
    if (!ready || !m || !plan) return
    m.setLayoutProperty('route-casing', 'line-sort-key', byChoice(selected, 1, 0))
    m.setLayoutProperty('route-line', 'line-sort-key', byChoice(selected, 1, 0))
    m.setPaintProperty('route-casing', 'line-width', byChoice(selected, 8, 4.5))
    m.setPaintProperty('route-casing', 'line-opacity', byChoice(selected, 1, 0.45))
    m.setPaintProperty('route-line', 'line-width', byChoice(selected, 5, 2.5))
    m.setLayoutProperty('checkpoint', 'circle-sort-key', byChoice(selected, 1, 0))
    m.setPaintProperty('checkpoint', 'circle-radius', byChoice(selected, 4.5, 2.5))
    m.setPaintProperty('checkpoint', 'circle-stroke-width', byChoice(selected, 2.5, 1.5))
  }, [ready, plan, selected])

  // The slider: repaint the heatmap and move the truck. Nothing is downloaded.
  useEffect(() => {
    const m = map.current
    if (!ready || !m || !plan || !painter.current) return
    painter.current.paint(hour)
    const source = m.getSource<CanvasSource>('heat')
    source?.play()
    m.once('render', () => source?.pause()) // copy the canvas once instead of on every frame
    m.triggerRepaint()
    truck.current!.setLngLat(truckPosition(plan.routes[selected], plan.departure, hour)).addTo(m)
  }, [ready, plan, selected, hour])

  useEffect(() => {
    const m = map.current
    const checkpoint = picked && plan?.routes[selected].checkpoints[picked.index]
    if (!ready || !m || !checkpoint) return
    m.easeTo({ center: [checkpoint.lon, checkpoint.lat], zoom: Math.max(m.getZoom(), 7) })
    popup.current!.setLngLat([checkpoint.lon, checkpoint.lat]).setDOMContent(popupContent(checkpoint)).addTo(m)
  }, [picked]) // eslint-disable-line react-hooks/exhaustive-deps -- only a new pick may move the map

  return (
    <>
      <div ref={container} className="map" />
      {failed && <p className="map-message">This browser cannot draw the map. Turn on hardware acceleration (WebGL) and reload.</p>}
    </>
  )
}
