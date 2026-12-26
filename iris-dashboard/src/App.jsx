import { useState, useEffect } from 'react';
import axios from 'axios';
import MapView from './components/MapView';
import Sidebar from './components/Sidebar';
import './App.css';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

function App() {
  const [intersections, setIntersections] = useState([]);
  const [route, setRoute] = useState(null);
  const [startPoint, setStartPoint] = useState(null);
  const [endPoint, setEndPoint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [clickCount, setClickCount] = useState(0);
  
  // Fetch intersection data every 3 seconds
  useEffect(() => {
    const fetchData = async () => {
      try {
        const response = await axios.get(`${API_BASE}/intersections`);
        setIntersections(response.data);
        setLoading(false);
      } catch (error) {
        console.error('Error fetching intersections:', error);
        setLoading(false);
      }
    };
    
    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);
  
  // Handle map clicks to set start/end points
  const handleMapClick = (latlng) => {
    if (clickCount === 0) {
      setStartPoint(latlng);
      setEndPoint(null);
      setRoute(null);
      setClickCount(1);
    } else {
      setEndPoint(latlng);
      setClickCount(0);
    }
  };
  
  // Calculate route via API
  const handleCalculateRoute = async (start, end) => {
    setCalculating(true);
    try {
      const response = await axios.post(`${API_BASE}/route`, {
        start_lat: start.lat,
        start_lon: start.lng,
        end_lat: end.lat,
        end_lon: end.lng,
      });
      setRoute(response.data);
    } catch (error) {
      console.error('Error calculating route:', error);
      alert('Failed to calculate route. Make sure the backend is running.');
    } finally {
      setCalculating(false);
    }
  };
  
  // Reset traffic weights
  const handleResetTraffic = async () => {
    try {
      await axios.post(`${API_BASE}/traffic/reset`);
      setRoute(null);
      alert('Traffic weights reset successfully');
    } catch (error) {
      console.error('Error resetting traffic:', error);
      alert('Failed to reset traffic weights');
    }
  };
  
  // Clear start/end points
  const handleClearPoints = () => {
    setStartPoint(null);
    setEndPoint(null);
    setRoute(null);
    setClickCount(0);
  };
  
  return (
    <div className="app-container">
    <header className="app-header">
    <div className="header-content">
    <h1>🚦 IRIS</h1>
    <p>Intelligent Real-time Infrastructure for Smart Traffic Management</p>
    </div>
    <div className="header-status">
    <span className="status-indicator"></span>
    <span>Live • Kathmandu</span>
    </div>
    </header>
    
    <div className="main-content">
    <Sidebar
    intersections={intersections}
    route={route}
    startPoint={startPoint}
    endPoint={endPoint}
    onCalculateRoute={handleCalculateRoute}
    onResetTraffic={handleResetTraffic}
    onClearPoints={handleClearPoints}
    loading={loading}
    />
    <div className="map-container">
    {calculating && (
      <div className="calculating-overlay">
      <div className="spinner"></div>
      <p>Calculating optimal route...</p>
      </div>
    )}
    <MapView
    intersections={intersections}
    route={route}
    startPoint={startPoint}
    endPoint={endPoint}
    onMapClick={handleMapClick}
    />
    </div>
    </div>
    </div>
  );
}

export default App;
