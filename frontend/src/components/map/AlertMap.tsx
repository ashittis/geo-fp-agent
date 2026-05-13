import { MapContainer, TileLayer, CircleMarker, Polyline, Popup } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

interface Coord {
  lat: number
  lon: number
  city: string
  country: string
  label: string
}

interface Props {
  customer: Coord | null
  watchlist: Coord | null
}

export function AlertMap({ customer, watchlist }: Props) {
  if (!customer || !watchlist || customer.lat == null || watchlist.lat == null) {
    return (
      <div className="h-[260px] bg-surface rounded-card border border-border flex items-center justify-center text-secondary text-sm">
        <div className="text-center">
          <div className="text-3xl mb-2">🗺</div>
          <div>Location data unavailable</div>
        </div>
      </div>
    )
  }

  const center: [number, number] = [
    (customer.lat + watchlist.lat) / 2,
    (customer.lon + watchlist.lon) / 2,
  ]

  const positions: [number, number][] = [
    [customer.lat, customer.lon],
    [watchlist.lat, watchlist.lon],
  ]

  return (
    <div className="h-[260px] rounded-card border border-border overflow-hidden">
      <MapContainer
        center={center}
        zoom={3}
        style={{ height: '100%', width: '100%' }}
        scrollWheelZoom={false}
        zoomControl={true}
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; OpenStreetMap contributors'
        />

        {/* Connecting line */}
        <Polyline
          positions={positions}
          pathOptions={{ color: '#0066CC', weight: 1.5, dashArray: '6 4', opacity: 0.7 }}
        />

        {/* Customer pin (blue) */}
        <CircleMarker
          center={[customer.lat, customer.lon]}
          radius={8}
          pathOptions={{ color: '#0066CC', fillColor: '#0066CC', fillOpacity: 0.9, weight: 2 }}
        >
          <Popup>
            <strong>Customer</strong><br />
            {customer.city}, {customer.country}<br />
            <span style={{ fontFamily: 'monospace', fontSize: 11 }}>
              {customer.lat.toFixed(4)}°N, {customer.lon.toFixed(4)}°E
            </span>
          </Popup>
        </CircleMarker>

        {/* Watchlist pin (red) */}
        <CircleMarker
          center={[watchlist.lat, watchlist.lon]}
          radius={8}
          pathOptions={{ color: '#FF3B30', fillColor: '#FF3B30', fillOpacity: 0.9, weight: 2 }}
        >
          <Popup>
            <strong>Watchlist</strong><br />
            {watchlist.city}, {watchlist.country}<br />
            <span style={{ fontFamily: 'monospace', fontSize: 11 }}>
              {watchlist.lat.toFixed(4)}°N, {watchlist.lon.toFixed(4)}°E
            </span>
          </Popup>
        </CircleMarker>
      </MapContainer>
    </div>
  )
}
