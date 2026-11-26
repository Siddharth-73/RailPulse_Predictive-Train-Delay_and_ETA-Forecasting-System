import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

function popupContent(title, details = []) {
  const root = document.createElement('div')
  const heading = document.createElement('strong')
  heading.textContent = title || ''
  root.append(heading)
  for (const detail of details) {
    root.append(document.createElement('br'), document.createTextNode(detail || ''))
  }
  return root
}

export default function RouteMap({ stations, currentLocation }) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)

  const coordStations = (stations || []).filter(
    (s) => s.latitude != null && s.longitude != null,
  )
  const hasTrainCoord =
    currentLocation?.latitude != null && currentLocation?.longitude != null

  useEffect(() => {
    if (!containerRef.current) return undefined
    if (coordStations.length === 0 && !hasTrainCoord) return undefined

    if (mapRef.current) {
      mapRef.current.remove()
      mapRef.current = null
    }

    const points = coordStations.map((s) => [s.latitude, s.longitude])
    if (hasTrainCoord) {
      points.push([currentLocation.latitude, currentLocation.longitude])
    }

    const map = L.map(containerRef.current, {
      scrollWheelZoom: false,
    })
    mapRef.current = map

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map)

    if (coordStations.length >= 2) {
      L.polyline(
        coordStations.map((s) => [s.latitude, s.longitude]),
        { color: '#64748b', weight: 2, dashArray: '6 6', opacity: 0.7 },
      ).addTo(map)
    }

    coordStations.forEach((s) => {
      const color =
        s.status === 'CURRENT'
          ? '#ea580c'
          : s.status === 'PASSED'
            ? '#059669'
            : '#475569'
      const delayText =
        s.actual_delay_min != null
          ? `Observed: ${s.actual_delay_min}m`
          : s.predicted_delay_min != null
            ? `Predicted: ${s.predicted_delay_min}m`
            : 'Scheduled'
      L.circleMarker([s.latitude, s.longitude], {
        radius: s.status === 'CURRENT' ? 8 : 6,
        color,
        fillColor: color,
        fillOpacity: 0.85,
        weight: 2,
      })
        .bindPopup(popupContent(s.station_name || s.station_code, [`(${s.station_code || ''})`, delayText]))
        .addTo(map)
    })

    if (hasTrainCoord) {
      L.circleMarker([currentLocation.latitude, currentLocation.longitude], {
        radius: 9,
        color: '#071c49',
        fillColor: '#f97316',
        fillOpacity: 1,
        weight: 3,
      })
        .bindPopup(popupContent('Current train position', [currentLocation.station_name || 'In transit']))
        .addTo(map)
    }

    if (points.length === 1) {
      map.setView(points[0], 10)
    } else {
      map.fitBounds(points, { padding: [28, 28] })
    }

    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [JSON.stringify(coordStations), currentLocation?.latitude, currentLocation?.longitude])

  if (coordStations.length === 0 && !hasTrainCoord) {
    return (
      <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
        Geographical map will appear once station coordinates or live GPS coordinates are available for this route.
      </div>
    )
  }

  return (
    <section className="mt-4 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-bold text-[#071c49]">Route & station map</h3>
        <span className="text-[11px] text-slate-500">
          Dashed connectors link station coordinates and are not exact railway track geometry.
        </span>
      </div>
      <div ref={containerRef} className="h-56 w-full overflow-hidden rounded-xl border border-slate-200 sm:h-72" />
    </section>
  )
}
