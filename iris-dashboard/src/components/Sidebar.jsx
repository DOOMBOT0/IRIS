import { useState } from 'react';

const getColor = (density) => {
  if (density < 30) return '#22c55e';
  if (density < 70) return '#f59e0b';
  return '#ef4444';
};

const getStatusLabel = (density) => {
  if (density < 30) return 'Clear';
  if (density < 70) return 'Moderate';
  return 'Congested';
};

export default function Sidebar({ 
  intersections, 
  route, 
  startPoint, 
  endPoint, 
  onCalculateRoute, 
  onResetTraffic,
  onClearPoints,
  loading 
}) {
  const [manualStart, setManualStart] = useState('');
  const [manualEnd, setManualEnd] = useState('');

  const handleManualCalculate = () => {
    // Parse "lat,lon" format
    const parseCoords = (str) => {
      const parts = str.split(',').map(s => parseFloat(s.trim()));
      if (parts.length === 2 && !isNaN(parts[0]) && !isNaN(parts[1])) {
        return { lat: parts[0], lng: parts[1] };
      }
      return null;
    };

    const start = parseCoords(manualStart);
    const end = parseCoords(manualEnd);

    if (start && end) {
      onCalculateRoute(start, end);
    } else {
      alert('Please enter coordinates in format: lat,lon (e.g., 27.7172, 85.3240)');
    }
  };

  return (
    <div className="sidebar">
      <div className="sidebar-section">
        <h2>🚦 Live Intersections</h2>
        {loading ? (
          <p className="loading-text">Loading data...</p>
        ) : intersections.length === 0 ? (
          <p className="empty-text">No intersections reporting yet</p>
        ) : (
          <div className="intersection-list">
            {intersections.map((data) => (
              <div key={data.intersection_id} className="intersection-card">
                <div className="intersection-header">
                  <strong>{data.intersection_id}</strong>
                  <span 
                    className="status-badge" 
                    style={{ backgroundColor: getColor(data.density_score) }}
                  >
                    {getStatusLabel(data.density_score)}
                  </span>
                </div>
                <div className="intersection-stats">
                  <div className="stat">
                    <span className="stat-label">Density</span>
                    <span className="stat-value" style={{ color: getColor(data.density_score) }}>
                      {data.density_score.toFixed(1)}%
                    </span>
                  </div>
                  <div className="stat">
                    <span className="stat-label">Vehicles</span>
                    <span className="stat-value">{data.vehicle_count}</span>
                  </div>
                </div>
                <div className="intersection-time">
                  {new Date(data.timestamp).toLocaleTimeString()}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="sidebar-section">
        <h2>🧭 Route Planner</h2>
        <p className="hint-text">
          💡 Click on the map to set start (1st click) and end (2nd click) points, 
          or enter coordinates manually below.
        </p>

        {startPoint && endPoint && (
          <div className="points-display">
            <div className="point-item">
              <span className="point-dot start"></span>
              Start: {startPoint.lat.toFixed(4)}, {startPoint.lng.toFixed(4)}
            </div>
            <div className="point-item">
              <span className="point-dot end"></span>
              End: {endPoint.lat.toFixed(4)}, {endPoint.lng.toFixed(4)}
            </div>
          </div>
        )}

        <div className="manual-input">
          <input
            type="text"
            placeholder="Start: lat,lon (e.g., 27.7172, 85.3240)"
            value={manualStart}
            onChange={(e) => setManualStart(e.target.value)}
          />
          <input
            type="text"
            placeholder="End: lat,lon (e.g., 27.6989, 85.3447)"
            value={manualEnd}
            onChange={(e) => setManualEnd(e.target.value)}
          />
          <button className="btn btn-primary" onClick={handleManualCalculate}>
            Calculate Route (Manual)
          </button>
        </div>

        {startPoint && endPoint && (
          <button className="btn btn-primary btn-full" onClick={() => onCalculateRoute(startPoint, endPoint)}>
            🚀 Calculate Route (From Map)
          </button>
        )}

        {route && (
          <div className="route-info">
            <h3>✅ Route Found</h3>
            <div className="route-stat">
              <span>📏 Distance:</span>
              <strong>{(route.total_distance_meters / 1000).toFixed(2)} km</strong>
            </div>
            <div className="route-stat">
              <span>⏱️ Est. Time:</span>
              <strong>{route.estimated_time_minutes.toFixed(1)} min</strong>
            </div>
            <div className="route-stat">
              <span>🚦 Intersections:</span>
              <strong>{route.route_coordinates.length}</strong>
            </div>
          </div>
        )}

        <div className="button-group">
          <button className="btn btn-secondary" onClick={onClearPoints}>
            🗑️ Clear Points
          </button>
          <button className="btn btn-danger" onClick={onResetTraffic}>
            🔄 Reset Traffic
          </button>
        </div>
      </div>

      <div className="sidebar-section legend">
        <h2>📊 Legend</h2>
        <div className="legend-item">
          <span className="legend-color" style={{ backgroundColor: '#22c55e' }}></span>
          <span>Clear (&lt; 30%)</span>
        </div>
        <div className="legend-item">
          <span className="legend-color" style={{ backgroundColor: '#f59e0b' }}></span>
          <span>Moderate (30-70%)</span>
        </div>
        <div className="legend-item">
          <span className="legend-color" style={{ backgroundColor: '#ef4444' }}></span>
          <span>Congested (&gt; 70%)</span>
        </div>
        <div className="legend-item">
          <span className="legend-color" style={{ backgroundColor: '#3b82f6' }}></span>
          <span>Calculated Route</span>
        </div>
      </div>
    </div>
  );
}
