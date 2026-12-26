import { MapContainer, TileLayer, Marker, Popup, Circle, Polyline, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix default Leaflet marker icons (common React issue)
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

// Custom icons for start/end points
const startIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-green.png',
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
});

const endIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-red.png',
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
});

// Helper to get color based on density
const getColor = (density) => {
  if (density < 30) return '#22c55e'; // green
  if (density < 70) return '#f59e0b'; // orange
  return '#ef4444'; // red
};

// Component to handle map clicks
function MapClickHandler({ onMapClick }) {
  useMapEvents({
    click: (e) => {
      onMapClick(e.latlng);
    },
  });
  return null;
}

export default function MapView({ intersections, route, startPoint, endPoint, onMapClick }) {
  const KATHMANDU_CENTER = [27.7172, 85.3240];

  return (
    <MapContainer 
      center={KATHMANDU_CENTER} 
      zoom={13} 
      style={{ height: '100%', width: '100%' }}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      {/* Handle clicks to set start/end points */}
      <MapClickHandler onMapClick={onMapClick} />

      {/* Render intersection markers and congestion circles */}
      {intersections.map((data) => {
        const color = getColor(data.density_score);
        return (
          <div key={data.intersection_id}>
            <Marker position={[data.latitude, data.longitude]}>
              <Popup>
                <div style={{ minWidth: '180px' }}>
                  <strong style={{ fontSize: '14px' }}>{data.intersection_id}</strong>
                  <hr style={{ margin: '6px 0' }} />
                  <div>Density: <span style={{ color, fontWeight: 'bold' }}>
                    {data.density_score.toFixed(1)}%
                  </span></div>
                  <div>Vehicles: <strong>{data.vehicle_count}</strong></div>
                  <div style={{ fontSize: '11px', color: '#666', marginTop: '4px' }}>
                    Updated: {new Date(data.timestamp).toLocaleTimeString()}
                  </div>
                </div>
              </Popup>
            </Marker>
            <Circle
              center={[data.latitude, data.longitude]}
              radius={200}
              pathOptions={{
                color: color,
                fillColor: color,
                fillOpacity: 0.3,
                weight: 2,
              }}
            />
          </div>
        );
      })}

      {/* Start point marker */}
      {startPoint && (
        <Marker position={[startPoint.lat, startPoint.lng]} icon={startIcon}>
          <Popup><strong>Start Point</strong></Popup>
        </Marker>
      )}

      {/* End point marker */}
      {endPoint && (
        <Marker position={[endPoint.lat, endPoint.lng]} icon={endIcon}>
          <Popup><strong>End Point</strong></Popup>
        </Marker>
      )}

      {/* Route polyline */}
      {route && route.route_coordinates && (
        <Polyline
          positions={route.route_coordinates}
          pathOptions={{ color: '#3b82f6', weight: 5, opacity: 0.8 }}
        />
      )}
    </MapContainer>
  );
}
