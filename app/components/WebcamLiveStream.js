"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { collection, onSnapshot } from "firebase/firestore";
import { db } from "../../services/firebase";
import { 
  Camera, 
  Video, 
  VideoOff, 
  RefreshCw,
  X,
  Car,
  MapPin,
  Cpu,
  Activity,
  Maximize2,
  Minimize2,
  CheckCircle,
  Play,
  Pause,
  Eye,
  Wifi,
  WifiOff,
  Settings,
  Zap,
  AlertTriangle
} from "lucide-react";

// ==================== CONFIGURATION ====================

// Webcam Server URL (webcam_server.py runs on port 8001)
const WEBCAM_SERVER_URL = process.env.NEXT_PUBLIC_WEBCAM_SERVER || "http://localhost:8001";

// ==================== LIVE STREAM COMPONENT ====================

function LiveStream({ 
  parkingId, 
  mode = "parking", 
  serverUrl = WEBCAM_SERVER_URL,
  onStatusUpdate = () => {},
  showOverlay = true 
}) {
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [stats, setStats] = useState({
    vehicleCount: 0,
    occupied: 0,
    available: 0,
    totalSlots: 0,
    plates: []
  });
  const imgRef = useRef(null);
  const wsRef = useRef(null);
  const retryCount = useRef(0);

  // Build stream URL based on mode
  const streamUrl = mode === "parking" 
    ? `${serverUrl}/stream/${parkingId}`
    : `${serverUrl}/traffic-stream/${parkingId}`;

  // Connect to WebSocket for real-time stats
  useEffect(() => {
    const connectWS = () => {
      try {
        const wsUrl = serverUrl.replace('http', 'ws') + '/ws/webcam-dashboard';
        console.log(`🔌 Connecting to WebSocket: ${wsUrl}`);
        
        const ws = new WebSocket(wsUrl);
        
        ws.onopen = () => {
          console.log('✅ WebSocket connected');
          setConnected(true);
          retryCount.current = 0;
        };
        
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            // Filter updates for this camera
            if (data.camera_id === `${mode}_${parkingId}` || data.target_id === parkingId) {
              const liveVehicleCount =
                data.counted_vehicles
                ?? data.countedVehicles
                ?? data.counted
                ?? data.vehicle_count
                ?? data.vehicleCount
                ?? data.detected
                ?? 0;

              setStats({
                vehicleCount: liveVehicleCount,
                occupied: data.occupied || 0,
                available: data.available || 0,
                totalSlots: data.total_slots || 0,
                occupancyRate: data.occupancy_rate || 0,
                plates: data.recent_plates || [],
                anprActive: data.anpr_active || false,
                vehicleCounts: data.vehicle_counts || {}
              });
              onStatusUpdate(data);
            }
          } catch (e) {
            console.error('WS parse error:', e);
          }
        };
        
        ws.onclose = () => {
          console.log('🔌 WebSocket disconnected');
          setConnected(false);
          // Reconnect with backoff
          if (retryCount.current < 10) {
            retryCount.current++;
            setTimeout(connectWS, Math.min(3000 * retryCount.current, 30000));
          }
        };
        
        ws.onerror = () => {
          console.log('⚠️ WebSocket error');
        };
        
        wsRef.current = ws;
      } catch (e) {
        console.error('WS connection failed:', e);
      }
    };
    
    connectWS();
    
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [parkingId, mode, serverUrl, onStatusUpdate]);

  // Handle image load/error
  const handleImageLoad = () => {
    setLoading(false);
    setError(null);
  };

  const handleImageError = () => {
    setLoading(false);
    setError('Stream unavailable');
  };

  return (
    <div className="relative w-full h-full bg-gray-900 rounded-lg overflow-hidden">
      {/* MJPEG Stream */}
      <img
        ref={imgRef}
        src={streamUrl}
        alt={`${mode} camera stream`}
        className={`w-full h-full object-cover transition-opacity duration-300 ${loading ? 'opacity-0' : 'opacity-100'}`}
        onLoad={handleImageLoad}
        onError={handleImageError}
      />
      
      {/* Loading State */}
      {loading && !error && (
        <div className="absolute inset-0 flex items-center justify-center bg-gray-900">
          <div className="text-center">
            <RefreshCw className="w-10 h-10 text-blue-500 animate-spin mx-auto mb-3" />
            <p className="text-gray-400">Connecting to camera...</p>
          </div>
        </div>
      )}
      
      {/* Error State */}
      {error && (
        <div className="absolute inset-0 flex items-center justify-center bg-gray-900">
          <div className="text-center">
            <VideoOff className="w-12 h-12 text-gray-600 mx-auto mb-3" />
            <p className="text-gray-400 mb-2">Camera not connected</p>
            <p className="text-gray-500 text-sm">Start the webcam server and connect a camera</p>
            <a 
              href={`${serverUrl}/webcam`} 
              target="_blank" 
              rel="noopener noreferrer"
              className="mt-4 inline-block px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
            >
              Open Webcam Control Panel
            </a>
          </div>
        </div>
      )}
      
      {/* Overlay Stats */}
      {showOverlay && !error && (
        <>
          {/* Top Bar - Status Badges */}
          <div className="absolute top-2 left-2 right-2 flex justify-between items-start z-10">
            <div className="flex items-center gap-2">
              {/* Live Badge */}
              <div className="bg-red-600 px-2 py-1 rounded-md flex items-center gap-1 animate-pulse">
                <div className="w-2 h-2 bg-white rounded-full" />
                <span className="text-xs text-white font-bold">LIVE</span>
              </div>
              
              {/* AI Badge */}
              <div className={`${stats.anprActive ? 'bg-purple-600' : 'bg-gray-600'} px-2 py-1 rounded-md flex items-center gap-1`}>
                <Cpu className={`w-3 h-3 text-white ${stats.anprActive ? 'animate-pulse' : ''}`} />
                <span className="text-xs text-white">
                  {stats.anprActive ? 'ANPR Active' : 'AI Detection'}
                </span>
              </div>
            </div>
            
            {/* Connection Status */}
            <div className={`${connected ? 'bg-green-600' : 'bg-orange-500'} px-2 py-1 rounded-md flex items-center gap-1`}>
              {connected ? <Wifi className="w-3 h-3 text-white" /> : <WifiOff className="w-3 h-3 text-white" />}
              <span className="text-xs text-white">{connected ? 'Connected' : 'Reconnecting...'}</span>
            </div>
          </div>
          
          {/* Bottom Stats Bar */}
          <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/90 to-transparent p-3 z-10">
            <div className="flex justify-between items-center">
              {/* Parking/Traffic Stats */}
              <div className="flex items-center gap-4 text-white">
                <div className="flex items-center gap-1">
                  <Car className="w-4 h-4 text-blue-400" />
                  <span className="text-lg font-bold">{stats.vehicleCount}</span>
                  <span className="text-xs text-gray-300">vehicles</span>
                </div>
                
                {mode === "parking" && (
                  <>
                    <div className="w-px h-6 bg-gray-500" />
                    <div className="flex items-center gap-1">
                      <div className="w-3 h-3 bg-green-500 rounded-sm" />
                      <span className="text-lg font-bold text-green-400">{stats.available}</span>
                      <span className="text-xs text-gray-300">free</span>
                    </div>
                    <div className="w-px h-6 bg-gray-500" />
                    <div className="flex items-center gap-1">
                      <div className="w-3 h-3 bg-red-500 rounded-sm" />
                      <span className="text-lg font-bold text-red-400">{stats.occupied}</span>
                      <span className="text-xs text-gray-300">occupied</span>
                    </div>
                  </>
                )}
              </div>
              
              {/* Occupancy/Plates */}
              <div className="flex items-center gap-3">
                {stats.plates && stats.plates.length > 0 && (
                  <div className="bg-yellow-600/80 px-2 py-1 rounded-md">
                    <span className="text-xs text-white font-medium">
                      🚗 {stats.plates[0]?.plate_number || 'Plate detected'}
                    </span>
                  </div>
                )}
                
                {mode === "parking" && stats.totalSlots > 0 && (
                  <div className={`px-3 py-1 rounded-full ${
                    stats.occupancyRate > 80 ? 'bg-red-500' : 
                    stats.occupancyRate > 50 ? 'bg-yellow-500' : 'bg-green-500'
                  }`}>
                    <span className="text-white font-bold text-sm">{stats.occupancyRate}%</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

// ==================== PARKING CAMERA GRID ====================

export function ParkingCameraGrid() {
  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCamera, setSelectedCamera] = useState(null);
  const [serverStatus, setServerStatus] = useState({ connected: false, cameras: [] });

  // Load parking areas from Firebase
  useEffect(() => {
    const unsubscribe = onSnapshot(collection(db, "parking"), (snapshot) => {
      const data = snapshot.docs.map(doc => ({
        id: doc.id,
        ...doc.data()
      }));
      setParkingAreas(data);
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  // Check server status
  useEffect(() => {
    const checkServer = async () => {
      try {
        const response = await fetch(`${WEBCAM_SERVER_URL}/api/status`);
        if (response.ok) {
          const data = await response.json();
          setServerStatus({ connected: true, ...data });
        }
      } catch (e) {
        setServerStatus({ connected: false, cameras: [] });
      }
    };

    checkServer();
    const interval = setInterval(checkServer, 10000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <RefreshCw className="w-8 h-8 animate-spin text-blue-600" />
        <span className="ml-3 text-gray-600">Loading parking areas...</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Server Status Banner */}
      <div className={`p-3 rounded-lg flex items-center justify-between ${
        serverStatus.connected ? 'bg-green-50 border border-green-200' : 'bg-orange-50 border border-orange-200'
      }`}>
        <div className="flex items-center gap-2">
          {serverStatus.connected ? (
            <>
              <CheckCircle className="w-5 h-5 text-green-600" />
              <span className="text-green-700 font-medium">
                Webcam Server Connected
              </span>
              <span className="text-green-600 text-sm">
                ({serverStatus.active_cameras || 0} active cameras)
              </span>
              {serverStatus.anpr_engine && (
                <span className="px-2 py-0.5 bg-purple-100 text-purple-700 rounded text-xs">
                  {serverStatus.anpr_engine}
                </span>
              )}
            </>
          ) : (
            <>
              <AlertTriangle className="w-5 h-5 text-orange-600" />
              <span className="text-orange-700 font-medium">
                Webcam Server Offline
              </span>
              <span className="text-orange-600 text-sm">
                Run: python webcam_server.py
              </span>
            </>
          )}
        </div>
        
        <a 
          href={`${WEBCAM_SERVER_URL}/webcam`}
          target="_blank"
          rel="noopener noreferrer"
          className="px-3 py-1 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 flex items-center gap-1"
        >
          <Settings className="w-4 h-4" />
          Webcam Control
        </a>
      </div>

      {/* Camera Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {parkingAreas.map((area) => (
          <div 
            key={area.id}
            className="bg-white rounded-xl border border-gray-200 overflow-hidden hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedCamera(area)}
          >
            {/* Camera Feed */}
            <div className="h-48 relative">
              <LiveStream 
                parkingId={area.id}
                mode="parking"
                showOverlay={true}
              />
            </div>
            
            {/* Camera Info */}
            <div className="p-3 border-t border-gray-100">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold text-gray-800">{area.address || area.name}</h3>
                  <p className="text-sm text-gray-500 flex items-center gap-1">
                    <MapPin className="w-3 h-3" />
                    {area.totalSlots || 20} slots
                  </p>
                </div>
                <button 
                  className="p-2 hover:bg-gray-100 rounded-lg"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedCamera(area);
                  }}
                >
                  <Maximize2 className="w-5 h-5 text-gray-600" />
                </button>
              </div>
            </div>
          </div>
        ))}

        {parkingAreas.length === 0 && (
          <div className="col-span-full text-center py-12 bg-gray-50 rounded-xl">
            <Camera className="w-12 h-12 text-gray-400 mx-auto mb-3" />
            <p className="text-gray-600 font-medium">No parking areas configured</p>
            <p className="text-gray-500 text-sm">Add parking areas from the Parking section</p>
          </div>
        )}
      </div>

      {/* Fullscreen Modal */}
      {selectedCamera && (
        <div className="fixed inset-0 bg-black/90 z-50 flex items-center justify-center p-4">
          <div className="w-full max-w-6xl h-[80vh] relative">
            <button 
              onClick={() => setSelectedCamera(null)}
              className="absolute top-4 right-4 z-10 p-2 bg-white/10 hover:bg-white/20 rounded-full"
            >
              <X className="w-6 h-6 text-white" />
            </button>
            
            <div className="w-full h-full rounded-xl overflow-hidden">
              <LiveStream 
                parkingId={selectedCamera.id}
                mode="parking"
                showOverlay={true}
              />
            </div>
            
            <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black to-transparent">
              <h2 className="text-white text-xl font-bold">
                {selectedCamera.address || selectedCamera.name}
              </h2>
              <p className="text-gray-300">
                {selectedCamera.totalSlots} parking slots • Live AI Detection with ANPR
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ==================== TRAFFIC CAMERA GRID ====================

export function TrafficCameraGrid() {
  const [trafficCameras, setTrafficCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCamera, setSelectedCamera] = useState(null);
  const [detectedPlates, setDetectedPlates] = useState([]);

  // Load traffic cameras from Firebase
  useEffect(() => {
    const unsubscribe = onSnapshot(collection(db, "traffic-cameras"), (snapshot) => {
      const data = snapshot.docs.map(doc => ({
        id: doc.id,
        ...doc.data()
      }));
      setTrafficCameras(data);
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  // Fetch detected plates
  useEffect(() => {
    const fetchPlates = async () => {
      try {
        const response = await fetch(`${WEBCAM_SERVER_URL}/api/detected-plates?limit=20`);
        if (response.ok) {
          const data = await response.json();
          setDetectedPlates(data.plates || []);
        }
      } catch (e) {
        console.error('Failed to fetch plates:', e);
      }
    };

    fetchPlates();
    const interval = setInterval(fetchPlates, 5000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <RefreshCw className="w-8 h-8 animate-spin text-blue-600" />
        <span className="ml-3 text-gray-600">Loading traffic cameras...</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Detected Plates Banner */}
      {detectedPlates.length > 0 && (
        <div className="bg-gradient-to-r from-purple-50 to-blue-50 border border-purple-200 rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-purple-800 flex items-center gap-2">
              <Zap className="w-5 h-5" />
              Recently Detected Plates (ANPR)
            </h3>
            <span className="text-sm text-purple-600">
              {detectedPlates.length} plates detected
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            {detectedPlates.slice(0, 8).map((plate, i) => (
              <div 
                key={i}
                className={`px-3 py-1.5 rounded-lg text-sm font-mono font-bold ${
                  plate.valid 
                    ? 'bg-green-100 text-green-800 border border-green-300' 
                    : 'bg-yellow-100 text-yellow-800 border border-yellow-300'
                }`}
              >
                {plate.plate_number}
                <span className="ml-2 text-xs opacity-60">
                  {Math.round((plate.confidence || 0) * 100)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Camera Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {trafficCameras.map((camera) => (
          <div 
            key={camera.id}
            className="bg-white rounded-xl border border-gray-200 overflow-hidden hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedCamera(camera)}
          >
            {/* Camera Feed */}
            <div className="h-48 relative">
              <LiveStream 
                parkingId={camera.id}
                mode="traffic"
                showOverlay={true}
              />
            </div>
            
            {/* Camera Info */}
            <div className="p-3 border-t border-gray-100">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold text-gray-800">{camera.name}</h3>
                  <p className="text-sm text-gray-500 flex items-center gap-1">
                    <MapPin className="w-3 h-3" />
                    {camera.location || 'Traffic monitoring'}
                  </p>
                </div>
                <button 
                  className="p-2 hover:bg-gray-100 rounded-lg"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedCamera(camera);
                  }}
                >
                  <Maximize2 className="w-5 h-5 text-gray-600" />
                </button>
              </div>
            </div>
          </div>
        ))}

        {trafficCameras.length === 0 && (
          <div className="col-span-full text-center py-12 bg-gray-50 rounded-xl">
            <Camera className="w-12 h-12 text-gray-400 mx-auto mb-3" />
            <p className="text-gray-600 font-medium">No traffic cameras configured</p>
            <p className="text-gray-500 text-sm">Add traffic cameras to start monitoring</p>
          </div>
        )}
      </div>

      {/* Fullscreen Modal */}
      {selectedCamera && (
        <div className="fixed inset-0 bg-black/90 z-50 flex items-center justify-center p-4">
          <div className="w-full max-w-6xl h-[80vh] relative">
            <button 
              onClick={() => setSelectedCamera(null)}
              className="absolute top-4 right-4 z-10 p-2 bg-white/10 hover:bg-white/20 rounded-full"
            >
              <X className="w-6 h-6 text-white" />
            </button>
            
            <div className="w-full h-full rounded-xl overflow-hidden">
              <LiveStream 
                parkingId={selectedCamera.id}
                mode="traffic"
                showOverlay={true}
              />
            </div>
            
            <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black to-transparent">
              <h2 className="text-white text-xl font-bold">
                {selectedCamera.name}
              </h2>
              <p className="text-gray-300">
                {selectedCamera.location} • Live Traffic Monitoring with ANPR
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ==================== DEFAULT EXPORT ====================

export default function WebcamLiveStream({ parkingId, mode = "parking" }) {
  return (
    <LiveStream 
      parkingId={parkingId}
      mode={mode}
      showOverlay={true}
    />
  );
}
