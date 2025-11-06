import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { MapContainer, TileLayer, Marker, Popup, Polyline, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select';
import { AlertCircle, Navigation, Clock, TrendingDown, Award, MapPin } from 'lucide-react';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Fix Leaflet default marker icon
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.7.1/dist/images/marker-shadow.png',
});

const MapUpdater = ({ center, zoom }) => {
  const map = useMap();
  useEffect(() => {
    if (center) {
      map.setView(center, zoom);
    }
  }, [center, zoom, map]);
  return null;
};

const RoutingDashboard = () => {
  const [origin, setOrigin] = useState({ lat: 53.4084, lon: -2.9916 });
  const [destination, setDestination] = useState({ lat: 53.4108, lon: -2.9850 });
  const [vehicleType, setVehicleType] = useState('ambulance');
  const [emergencyStatus, setEmergencyStatus] = useState(true);
  const [loading, setLoading] = useState(false);
  const [routeData, setRouteData] = useState(null);
  const [networkInfo, setNetworkInfo] = useState(null);
  const [mapCenter, setMapCenter] = useState([53.4084, -2.9916]);
  const [mapZoom, setMapZoom] = useState(13);

  useEffect(() => {
    fetchNetworkInfo();
  }, []);

  const fetchNetworkInfo = async () => {
    try {
      const response = await axios.get(`${API}/network/info`);
      setNetworkInfo(response.data);
    } catch (error) {
      console.error('Error fetching network info:', error);
    }
  };

  const handleOptimizeRoute = async () => {
    setLoading(true);
    setRouteData(null);

    try {
      const response = await axios.post(`${API}/route/optimize`, {
        origin: { lat: parseFloat(origin.lat), lon: parseFloat(origin.lon) },
        destination: { lat: parseFloat(destination.lat), lon: parseFloat(destination.lon) },
        vehicle_type: vehicleType,
        emergency_status: emergencyStatus
      });

      setRouteData(response.data);
      toast.success('Route optimized successfully!');

      // Update map center to route bounds
      if (response.data.map_data && response.data.map_data.coordinates.length > 0) {
        const firstCoord = response.data.map_data.coordinates[0];
        setMapCenter([firstCoord.lat, firstCoord.lon]);
      }

    } catch (error) {
      console.error('Route optimization error:', error);
      toast.error(error.response?.data?.detail || 'Failed to optimize route');
    } finally {
      setLoading(false);
    }
  };

  const getRouteCoordinates = () => {
    if (!routeData || !routeData.map_data) return [];
    return routeData.map_data.coordinates.map(coord => [coord.lat, coord.lon]);
  };

  const getVehicleIcon = (type) => {
    const icons = {
      ambulance: '🚑',
      fire_truck: '🚒',
      police: '🚓'
    };
    return icons[type] || '🚗';
  };

  return (
    <div className="min-h-screen p-4 md:p-8" data-testid="routing-dashboard">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header */}
        <div className="glass rounded-2xl p-6 card-animate">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-full bg-red-500 flex items-center justify-center text-3xl emergency-pulse">
              🚨
            </div>
            <div>
              <h1 className="text-4xl font-bold text-white" data-testid="dashboard-title">
                Emergency Vehicle Routing
              </h1>
              <p className="text-white/80 mt-1">AI-Powered Route Optimization for Liverpool</p>
            </div>
          </div>
          {networkInfo && (
            <div className="mt-4 flex gap-4 text-sm text-white/90">
              <span data-testid="network-nodes">Nodes: {networkInfo.num_nodes}</span>
              <span>•</span>
              <span data-testid="network-edges">Edges: {networkInfo.num_edges}</span>
              <span>•</span>
              <span>City: {networkInfo.city}</span>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Input Panel */}
          <div className="lg:col-span-1 space-y-6">
            <Card className="glass border-white/20 card-animate" data-testid="input-card">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <Navigation className="w-5 h-5" />
                  Route Configuration
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Origin */}
                <div className="space-y-2">
                  <Label className="text-white/90">Origin</Label>
                  <div className="grid grid-cols-2 gap-2">
                    <Input
                      data-testid="origin-lat-input"
                      type="number"
                      step="0.0001"
                      placeholder="Latitude"
                      value={origin.lat}
                      onChange={(e) => setOrigin({ ...origin, lat: e.target.value })}
                      className="bg-white/10 border-white/20 text-white placeholder:text-white/50"
                    />
                    <Input
                      data-testid="origin-lon-input"
                      type="number"
                      step="0.0001"
                      placeholder="Longitude"
                      value={origin.lon}
                      onChange={(e) => setOrigin({ ...origin, lon: e.target.value })}
                      className="bg-white/10 border-white/20 text-white placeholder:text-white/50"
                    />
                  </div>
                </div>

                {/* Destination */}
                <div className="space-y-2">
                  <Label className="text-white/90">Destination</Label>
                  <div className="grid grid-cols-2 gap-2">
                    <Input
                      data-testid="destination-lat-input"
                      type="number"
                      step="0.0001"
                      placeholder="Latitude"
                      value={destination.lat}
                      onChange={(e) => setDestination({ ...destination, lat: e.target.value })}
                      className="bg-white/10 border-white/20 text-white placeholder:text-white/50"
                    />
                    <Input
                      data-testid="destination-lon-input"
                      type="number"
                      step="0.0001"
                      placeholder="Longitude"
                      value={destination.lon}
                      onChange={(e) => setDestination({ ...destination, lon: e.target.value })}
                      className="bg-white/10 border-white/20 text-white placeholder:text-white/50"
                    />
                  </div>
                </div>

                {/* Vehicle Type */}
                <div className="space-y-2">
                  <Label className="text-white/90">Vehicle Type</Label>
                  <Select value={vehicleType} onValueChange={setVehicleType}>
                    <SelectTrigger data-testid="vehicle-type-select" className="bg-white/10 border-white/20 text-white">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="ambulance">🚑 Ambulance</SelectItem>
                      <SelectItem value="fire_truck">🚒 Fire Truck</SelectItem>
                      <SelectItem value="police">🚓 Police</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                {/* Emergency Status */}
                <div className="flex items-center gap-2">
                  <input
                    data-testid="emergency-status-checkbox"
                    type="checkbox"
                    checked={emergencyStatus}
                    onChange={(e) => setEmergencyStatus(e.target.checked)}
                    className="w-4 h-4"
                  />
                  <Label className="text-white/90">Emergency Status</Label>
                </div>

                {/* Optimize Button */}
                <Button
                  data-testid="optimize-route-btn"
                  onClick={handleOptimizeRoute}
                  disabled={loading}
                  className="w-full bg-red-500 hover:bg-red-600 text-white font-semibold py-6 text-lg"
                >
                  {loading ? (
                    <span className="flex items-center gap-2">
                      <div className="spinner" />
                      Optimizing...
                    </span>
                  ) : (
                    <span className="flex items-center gap-2">
                      <AlertCircle className="w-5 h-5" />
                      Optimize Route
                    </span>
                  )}
                </Button>
              </CardContent>
            </Card>

            {/* Route Metrics */}
            {routeData && (
              <Card className="glass border-white/20 card-animate" data-testid="metrics-card">
                <CardHeader>
                  <CardTitle className="text-white">Route Metrics</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-white/80 flex items-center gap-2">
                      <Navigation className="w-4 h-4" />
                      Distance
                    </span>
                    <span className="text-white font-semibold" data-testid="route-distance">
                      {(routeData.total_distance / 1000).toFixed(2)} km
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-white/80 flex items-center gap-2">
                      <Clock className="w-4 h-4" />
                      Est. Time
                    </span>
                    <span className="text-white font-semibold" data-testid="route-time">
                      {Math.round(routeData.total_time / 60)} min
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-white/80 flex items-center gap-2">
                      <TrendingDown className="w-4 h-4" />
                      Congestion Avoided
                    </span>
                    <span className="text-white font-semibold" data-testid="congestion-score">
                      {(routeData.congestion_avoided * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-white/80 flex items-center gap-2">
                      <Award className="w-4 h-4" />
                      Priority Score
                    </span>
                    <span className="text-white font-semibold" data-testid="priority-score">
                      {routeData.emergency_priority_score.toFixed(2)}
                    </span>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>

          {/* Map Panel */}
          <div className="lg:col-span-2">
            <Card className="glass border-white/20 card-animate h-[600px]" data-testid="map-card">
              <CardHeader>
                <CardTitle className="text-white flex items-center gap-2">
                  <MapPin className="w-5 h-5" />
                  Route Visualization
                </CardTitle>
              </CardHeader>
              <CardContent className="h-[calc(100%-80px)]">
                <MapContainer
                  center={mapCenter}
                  zoom={mapZoom}
                  className="h-full rounded-lg"
                  data-testid="map-container"
                >
                  <TileLayer
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                  />
                  <MapUpdater center={mapCenter} zoom={mapZoom} />
                  
                  {/* Origin Marker */}
                  <Marker position={[parseFloat(origin.lat), parseFloat(origin.lon)]}>
                    <Popup>
                      <strong>Origin</strong>
                      <br />
                      {origin.lat}, {origin.lon}
                    </Popup>
                  </Marker>

                  {/* Destination Marker */}
                  <Marker position={[parseFloat(destination.lat), parseFloat(destination.lon)]}>
                    <Popup>
                      <strong>Destination</strong>
                      <br />
                      {destination.lat}, {destination.lon}
                    </Popup>
                  </Marker>

                  {/* Route Polyline */}
                  {routeData && getRouteCoordinates().length > 0 && (
                    <Polyline
                      positions={getRouteCoordinates()}
                      color="#ef4444"
                      weight={5}
                      opacity={0.8}
                      dashArray="10, 10"
                    />
                  )}
                </MapContainer>
              </CardContent>
            </Card>
          </div>
        </div>

        {/* AI Modules Info */}
        <Card className="glass border-white/20 card-animate">
          <CardHeader>
            <CardTitle className="text-white">AI Modules Active</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <div className="bg-white/10 rounded-lg p-4">
                <h3 className="text-white font-semibold mb-2">LSTM</h3>
                <p className="text-white/80 text-sm">Time-series traffic prediction</p>
              </div>
              <div className="bg-white/10 rounded-lg p-4">
                <h3 className="text-white font-semibold mb-2">GAT</h3>
                <p className="text-white/80 text-sm">Spatial congestion modeling</p>
              </div>
              <div className="bg-white/10 rounded-lg p-4">
                <h3 className="text-white font-semibold mb-2">GraphSAGE</h3>
                <p className="text-white/80 text-sm">Infrastructure importance</p>
              </div>
              <div className="bg-white/10 rounded-lg p-4">
                <h3 className="text-white font-semibold mb-2">ACO-Q</h3>
                <p className="text-white/80 text-sm">Hybrid optimization</p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default RoutingDashboard;
