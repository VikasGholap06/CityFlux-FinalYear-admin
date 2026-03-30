"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { collection, onSnapshot } from "firebase/firestore";
import { db } from "../../services/firebase";
import { 
  Camera, 
  Video, 
  VideoOff, 
  ParkingCircle,
  RefreshCw,
  X,
  Car,
  MapPin,
  Cpu,
  Activity,
  Settings,
  Maximize2,
  AlertTriangle,
  CheckCircle,
  Play,
  Pause,
  Eye,
  Wifi,
  WifiOff,
  Smartphone,
  Zap,
  ExternalLink
} from "lucide-react";

// Python Server URL
const CAMERA_SERVER_URL = process.env.NEXT_PUBLIC_CAMERA_SERVER || "http://localhost:8000";

// AI Detection Overlay Component
function AIDetectionOverlay({ parkingData, cameraConnected = false, isLarge = false }) {
  const totalSlots = parkingData?.totalSlots || parkingData?.total_slots || 0;
  const available = parkingData?.availableSlots || parkingData?.available_slots || 0;
  const occupied = totalSlots - available;
  const occupancyRate = totalSlots > 0 ? Math.round((occupied / totalSlots) * 100) : 0;

  return (
    <div className="absolute inset-0 pointer-events-none">
      {/* AI Status Badge */}
      <div className="absolute top-2 left-2 flex items-center gap-2">
        <div className={`${cameraConnected ? 'bg-green-500/90' : 'bg-gray-500/90'} 
          backdrop-blur-sm px-2 py-1 rounded-md flex items-center gap-1`}>
          <Cpu className={`w-3 h-3 text-white ${cameraConnected ? 'animate-pulse' : ''}`} />
          <span className="text-xs text-white font-medium">
            {cameraConnected ? 'AI Active' : 'AI Standby'}
          </span>
        </div>
        {cameraConnected && (
          <div className="bg-red-600/90 backdrop-blur-sm px-2 py-1 rounded-md flex items-center gap-1">
            <div className="w-2 h-2 bg-white rounded-full animate-pulse" />
            <span className="text-xs text-white font-bold">LIVE</span>
          </div>
        )}
      </div>

      {/* Camera Connection Status */}
      <div className={`absolute top-2 right-2 px-2 py-1 rounded-md flex items-center gap-1
        ${cameraConnected ? 'bg-green-600/90' : 'bg-orange-500/90'} backdrop-blur-sm`}>
        {cameraConnected ? (
          <>
            <Smartphone className="w-3 h-3 text-white" />
            <span className="text-xs text-white">Camera Connected</span>
          </>
        ) : (
          <>
            <WifiOff className="w-3 h-3 text-white" />
            <span className="text-xs text-white">Waiting for Camera</span>
          </>
        )}
      </div>

      {/* Parking Stats Overlay */}
      <div className={`absolute ${isLarge ? 'bottom-4 right-4' : 'bottom-2 right-2'} 
        bg-black/80 backdrop-blur-sm rounded-lg p-3`}>
        <div className="flex items-center gap-3 text-white">
          <div className="text-center">
            <p className={`${isLarge ? 'text-2xl' : 'text-lg'} font-bold text-green-400`}>{available}</p>
            <p className="text-xs text-gray-300">Available</p>
          </div>
          <div className="w-px h-8 bg-gray-500" />
          <div className="text-center">
            <p className={`${isLarge ? 'text-2xl' : 'text-lg'} font-bold text-red-400`}>{occupied}</p>
            <p className="text-xs text-gray-300">Occupied</p>
          </div>
          <div className="w-px h-8 bg-gray-500" />
          <div className="text-center">
            <p className={`${isLarge ? 'text-2xl' : 'text-lg'} font-bold ${
              occupancyRate > 80 ? 'text-red-400' : occupancyRate > 50 ? 'text-yellow-400' : 'text-green-400'
            }`}>{occupancyRate}%</p>
            <p className="text-xs text-gray-300">Full</p>
          </div>
        </div>
      </div>

      {/* Vehicle Detection Count */}
      <div className={`absolute ${isLarge ? 'bottom-4 left-4' : 'bottom-2 left-2'} 
        bg-purple-600/90 backdrop-blur-sm rounded-lg px-3 py-2 flex items-center gap-2`}>
        <Car className="w-4 h-4 text-white" />
        <span className="text-sm text-white font-bold">
          {occupied} vehicles detected
        </span>
      </div>
    </div>
  );
}

// Slot Grid Visualization Component - Real-Time with Vehicle Types
function SlotGridVisualization({ slots = [], totalSlots = 20, isLarge = false, realTimeData = null }) {
  const slotsPerRow = isLarge ? 10 : 5;
  
  // Use real-time slots if available, otherwise generate default
  const displaySlots = realTimeData?.slots?.length > 0 
    ? realTimeData.slots 
    : slots.length > 0 
      ? slots 
      : Array.from({ length: totalSlots }, (_, i) => ({ id: i + 1, occupied: false }));

  const getVehicleColor = (vehicleType) => {
    switch(vehicleType) {
      case 'car': return 'bg-blue-500';
      case 'bike': return 'bg-yellow-500';
      case 'truck': return 'bg-orange-500';
      case 'bus': return 'bg-purple-500';
      default: return 'bg-gray-500';
    }
  };

  const getVehicleIcon = (vehicleType) => {
    switch(vehicleType) {
      case 'car': return '🚗';
      case 'bike': return '🏍️';
      case 'truck': return '🚛';
      case 'bus': return '🚌';
      default: return '🚗';
    }
  };

  return (
    <div className="absolute inset-0 flex items-center justify-center p-4">
      <div className="grid gap-1" style={{ 
        gridTemplateColumns: `repeat(${slotsPerRow}, minmax(0, 1fr))` 
      }}>
        {displaySlots.map((slot, i) => (
          <div
            key={slot.id || i}
            className={`${isLarge ? 'w-14 h-10' : 'w-10 h-7'} rounded flex flex-col items-center justify-center relative
              ${slot.occupied 
                ? `${getVehicleColor(slot.vehicle_type)} shadow-lg` 
                : 'bg-green-500/80 shadow-lg shadow-green-500/30 border-2 border-green-400 border-dashed'
              } transition-all duration-300`}
            title={`Slot ${slot.id || i + 1}: ${slot.occupied ? `${slot.vehicle_type || 'Vehicle'} (${Math.round((slot.confidence || 0) * 100)}%)` : 'Free'}`}
          >
            {slot.occupied ? (
              <>
                <span className={`${isLarge ? 'text-base' : 'text-xs'}`}>
                  {getVehicleIcon(slot.vehicle_type)}
                </span>
                {isLarge && slot.confidence && (
                  <span className="text-[8px] text-white/80">
                    {Math.round(slot.confidence * 100)}%
                  </span>
                )}
              </>
            ) : (
              <span className={`${isLarge ? 'text-[10px]' : 'text-[8px]'} text-white font-bold`}>
                FREE
              </span>
            )}
            {/* Slot number badge */}
            <div className={`absolute -top-1 -left-1 ${isLarge ? 'w-4 h-4 text-[8px]' : 'w-3 h-3 text-[6px]'} 
              bg-gray-800 rounded-full flex items-center justify-center text-white font-bold`}>
              {slot.id || i + 1}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// Live Video Feed Component
function LiveVideoFeed({ parkingId, cameraConnected, fallbackSlots = [], realTimeData = null }) {
  const [streamUrl, setStreamUrl] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (cameraConnected) {
      setStreamUrl(`${CAMERA_SERVER_URL}/stream/${parkingId}`);
      setError(false);
    }
  }, [parkingId, cameraConnected]);

  if (!cameraConnected || error) {
    return (
      <div className="absolute inset-0 bg-gradient-to-br from-gray-800 via-gray-900 to-black">
        <SlotGridVisualization slots={fallbackSlots} isLarge={false} realTimeData={realTimeData} />
      </div>
    );
  }

  return (
    <img
      src={streamUrl}
      alt="Live Camera Feed"
      className="absolute inset-0 w-full h-full object-cover"
      onError={() => setError(true)}
    />
  );
}

// Real-Time AI Video Feed Component - Shows LIVE processed frame with detections
function RealTimeAIFeed({ camera, realTimeData, isLarge = false }) {
  const [imageError, setImageError] = useState(false);
  const [lastFrame, setLastFrame] = useState(null);
  
  // Use stream URL for continuous video
  const streamUrl = `${CAMERA_SERVER_URL}/stream/${camera?.id}`;
  
  const hasProcessedFrame = realTimeData?.processedFrame;
  const vehicleCount = realTimeData?.vehicleCount || 0;
  const occupied = realTimeData?.occupied || 0;
  const available = realTimeData?.available || 0;
  const totalSlots = realTimeData?.totalSlots || camera?.totalSlots || 0;
  const occupancyRate = totalSlots > 0 ? Math.round((occupied / totalSlots) * 100) : 0;
  const aiMethod = realTimeData?.ai_method || 'AI';

  // Update last frame when new one arrives
  useEffect(() => {
    if (hasProcessedFrame) {
      setLastFrame(hasProcessedFrame);
      setImageError(false);
    }
  }, [hasProcessedFrame]);

  // Use either: 1) Real-time processed frame, 2) MJPEG stream, 3) Fallback visualization
  const displayFrame = hasProcessedFrame || lastFrame;

  return (
    <div className="relative w-full h-full bg-gray-900 rounded-lg overflow-hidden">
      {/* Main Video Display */}
      {displayFrame && !imageError ? (
        // Show the AI-processed frame from WebSocket
        <img 
          src={displayFrame}
          alt="Live AI Detection Feed"
          className="w-full h-full object-cover"
          onError={() => setImageError(true)}
        />
      ) : (
        // Fallback: Try MJPEG stream or show waiting message
        <div className="w-full h-full relative">
          <img 
            src={streamUrl}
            alt="Camera Stream"
            className="w-full h-full object-cover"
            onError={(e) => {
              e.target.style.display = 'none';
            }}
          />
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-gradient-to-br from-gray-800 via-gray-900 to-black">
            <div className="text-center">
              <Video className="w-16 h-16 text-gray-600 mx-auto mb-3 animate-pulse" />
              <p className="text-gray-400 text-lg mb-2">{camera?.name || 'Camera'}</p>
              <p className="text-orange-400 text-sm animate-pulse">⏳ Waiting for camera feed...</p>
              <p className="text-gray-500 text-xs mt-3">Connect mobile camera to see live detection</p>
            </div>
          </div>
        </div>
      )}
      
      {/* LIVE Badge + AI Status */}
      <div className="absolute top-2 left-2 flex items-center gap-2 z-10">
        {displayFrame && (
          <div className="bg-red-600 px-2 py-1 rounded-md flex items-center gap-1 animate-pulse shadow-lg">
            <div className="w-2 h-2 bg-white rounded-full" />
            <span className="text-xs text-white font-bold">LIVE</span>
          </div>
        )}
        <div className={`${displayFrame ? 'bg-purple-600' : 'bg-gray-600'} px-2 py-1 rounded-md flex items-center gap-1 shadow-lg`}>
          <Cpu className={`w-3 h-3 text-white ${displayFrame ? 'animate-pulse' : ''}`} />
          <span className="text-xs text-white font-medium">
            {displayFrame ? aiMethod.toUpperCase() : 'AI Standby'}
          </span>
        </div>
      </div>
      
      {/* Detection Count Badge */}
      {displayFrame && (
        <div className="absolute top-2 right-2 bg-green-600/90 backdrop-blur-sm px-2 py-1 rounded-md flex items-center gap-1 shadow-lg z-10">
          <Car className="w-3 h-3 text-white" />
          <span className="text-xs text-white font-bold">{vehicleCount} Detected</span>
        </div>
      )}
      
      {/* Bottom Stats Panel - Always show when connected */}
      {displayFrame && (
        <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/95 to-transparent p-3 z-10">
          <div className="flex justify-between items-center">
            {/* Slot Stats */}
            <div className="flex items-center gap-4 text-white">
              <div className="flex items-center gap-1">
                <div className="w-3 h-3 bg-green-500 rounded-sm shadow" />
                <span className={`${isLarge ? 'text-xl' : 'text-lg'} font-bold text-green-400`}>{available}</span>
                <span className="text-xs text-gray-300">Free</span>
              </div>
              <div className="w-px h-6 bg-gray-500" />
              <div className="flex items-center gap-1">
                <div className="w-3 h-3 bg-red-500 rounded-sm shadow" />
                <span className={`${isLarge ? 'text-xl' : 'text-lg'} font-bold text-red-400`}>{occupied}</span>
                <span className="text-xs text-gray-300">Occupied</span>
              </div>
              <div className="w-px h-6 bg-gray-500" />
              <div className="flex items-center gap-1">
                <div className="w-3 h-3 bg-blue-500 rounded-sm shadow" />
                <span className={`${isLarge ? 'text-xl' : 'text-lg'} font-bold text-blue-400`}>{totalSlots}</span>
                <span className="text-xs text-gray-300">Total</span>
              </div>
            </div>
            
            {/* Occupancy Rate */}
            <div className="flex items-center gap-2">
              <div className={`px-3 py-1 rounded-full ${
                occupancyRate > 80 ? 'bg-red-500' : 
                occupancyRate > 50 ? 'bg-yellow-500' : 'bg-green-500'
              }`}>
                <span className="text-white font-bold">{occupancyRate}% Full</span>
              </div>
            </div>
          </div>
        </div>
      )}
      
      {/* Camera Name */}
      {!displayFrame && (
        <div className="absolute bottom-2 left-2 bg-black/70 backdrop-blur-sm px-3 py-1 rounded text-sm text-white z-10">
          📹 {camera?.name || camera?.address || 'Camera'}
        </div>
      )}
    </div>
  );
}

// Live Camera Feed Component with Canvas Animation
function LiveCameraFeed({ camera, parkingData, isLarge = false }) {
  const canvasRef = useRef(null);
  const [time, setTime] = useState(new Date());

  const totalSlots = parkingData?.totalSlots || parkingData?.total_slots || 20;
  const availableSlots = parkingData?.availableSlots || parkingData?.available_slots || 10;
  const occupiedSlots = totalSlots - availableSlots;

  useEffect(() => {
    const timeInterval = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(timeInterval);
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    const drawFrame = () => {
      // Background
      ctx.fillStyle = '#1a1a2e';
      ctx.fillRect(0, 0, width, height);

      // Parking lot surface
      ctx.fillStyle = '#374151';
      ctx.fillRect(20, 30, width - 40, height - 60);

      // Draw parking slots
      const cols = isLarge ? 10 : 6;
      const rows = isLarge ? 4 : 3;
      const slotWidth = (width - 60) / cols;
      const slotHeight = (height - 80) / rows;

      let slotIndex = 0;
      const displaySlots = Math.min(totalSlots, cols * rows);

      for (let row = 0; row < rows && slotIndex < displaySlots; row++) {
        for (let col = 0; col < cols && slotIndex < displaySlots; col++) {
          const x = 30 + col * slotWidth;
          const y = 40 + row * slotHeight;
          const isOccupied = slotIndex < occupiedSlots;

          // Slot border
          ctx.strokeStyle = '#60a5fa';
          ctx.lineWidth = 2;
          ctx.strokeRect(x, y, slotWidth - 5, slotHeight - 5);

          // Slot number
          ctx.fillStyle = '#94a3b8';
          ctx.font = `${isLarge ? '12' : '10'}px Arial`;
          ctx.fillText(`${slotIndex + 1}`, x + 5, y + 15);

          if (isOccupied) {
            // Draw car
            const carColors = ['#dc2626', '#2563eb', '#16a34a', '#eab308', '#7c3aed', '#f97316', '#0ea5e9', '#ec4899'];
            ctx.fillStyle = carColors[slotIndex % carColors.length];
            
            const carPadding = isLarge ? 12 : 8;
            ctx.beginPath();
            ctx.roundRect(x + carPadding, y + carPadding, slotWidth - carPadding * 2 - 5, slotHeight - carPadding * 2 - 5, 4);
            ctx.fill();
            
            // Car roof
            ctx.fillStyle = 'rgba(0,0,0,0.2)';
            ctx.beginPath();
            ctx.roundRect(x + carPadding + 5, y + carPadding + 5, slotWidth - carPadding * 2 - 15, slotHeight - carPadding * 2 - 15, 3);
            ctx.fill();

            // AI detection box (green border)
            ctx.strokeStyle = '#22c55e';
            ctx.lineWidth = 2;
            ctx.setLineDash([4, 2]);
            ctx.strokeRect(x + carPadding - 2, y + carPadding - 2, slotWidth - carPadding * 2 - 1, slotHeight - carPadding * 2 - 1);
            ctx.setLineDash([]);
          } else {
            // Empty slot indicator
            ctx.fillStyle = '#22c55e';
            ctx.beginPath();
            ctx.arc(x + slotWidth / 2 - 2, y + slotHeight / 2 - 2, isLarge ? 8 : 5, 0, Math.PI * 2);
            ctx.fill();
            
            // "FREE" text
            ctx.fillStyle = '#22c55e';
            ctx.font = `bold ${isLarge ? '10' : '8'}px Arial`;
            ctx.fillText('FREE', x + slotWidth / 2 - (isLarge ? 15 : 12), y + slotHeight / 2 + (isLarge ? 20 : 15));
          }

          slotIndex++;
        }
      }

      // Entry/Exit gates
      const gateY = height - 25;
      ctx.fillStyle = '#22c55e';
      ctx.fillRect(width / 2 - 40, gateY, 30, 20);
      ctx.fillStyle = '#dc2626';
      ctx.fillRect(width / 2 + 10, gateY, 30, 20);
      
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 10px Arial';
      ctx.fillText('IN', width / 2 - 32, gateY + 14);
      ctx.fillText('OUT', width / 2 + 15, gateY + 14);

      // Camera name overlay
      ctx.fillStyle = 'rgba(0,0,0,0.7)';
      ctx.fillRect(0, 0, width, 25);
      ctx.fillStyle = '#fff';
      ctx.font = `bold ${isLarge ? '14' : '11'}px Arial`;
      ctx.fillText(`📹 ${camera?.name || camera?.address || 'Camera'}`, 10, 17);

      // Timestamp
      ctx.fillStyle = '#22c55e';
      ctx.font = `${isLarge ? '12' : '10'}px Arial`;
      ctx.fillText(time.toLocaleTimeString(), width - (isLarge ? 80 : 65), 17);
    };

    drawFrame();
    const intervalId = setInterval(drawFrame, 100);
    return () => clearInterval(intervalId);
  }, [camera, totalSlots, availableSlots, occupiedSlots, isLarge, time]);

  return (
    <div className="relative w-full h-full">
      <canvas 
        ref={canvasRef} 
        width={isLarge ? 800 : 400}
        height={isLarge ? 450 : 220}
        className="w-full h-full object-cover rounded-lg"
      />
      <AIDetectionOverlay parkingData={parkingData} isLarge={isLarge} />
    </div>
  );
}

// Real Camera Feed Component (for RTSP/HTTP streams)
function RealCameraFeed({ streamUrl, camera, parkingData, isLarge = false }) {
  const [error, setError] = useState(false);

  if (!streamUrl || error) {
    // Fallback to simulated feed
    return <LiveCameraFeed camera={camera} parkingData={parkingData} isLarge={isLarge} />;
  }

  return (
    <div className="relative w-full h-full">
      <img 
        src={streamUrl}
        alt={camera.name || camera.address}
        className="w-full h-full object-cover rounded-lg"
        onError={() => setError(true)}
      />
      <AIDetectionOverlay parkingData={parkingData} isLarge={isLarge} />
    </div>
  );
}

export default function CameraMonitor() {
  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCamera, setSelectedCamera] = useState(null);
  const [filter, setFilter] = useState("all");
  const [viewMode, setViewMode] = useState("grid"); // grid or list
  const [wsConnected, setWsConnected] = useState(false);
  const [cameraStatus, setCameraStatus] = useState({}); // Track which cameras have mobile connected
  const wsRef = useRef(null);

  // Static traffic cameras
  const staticCameras = [
    { id: "CAM001", name: "Station Road Junction", type: "traffic", status: "online", location: { lat: 19.8762, lng: 75.3433 } },
    { id: "CAM002", name: "Kranti Chowk", type: "traffic", status: "online", location: { lat: 19.8755, lng: 75.3512 } },
    { id: "CAM003", name: "Cidco Bus Stand", type: "surveillance", status: "online", location: { lat: 19.8823, lng: 75.3421 } },
    { id: "CAM004", name: "Mondha Market", type: "surveillance", status: "online", location: { lat: 19.8645, lng: 75.3389 } },
    { id: "CAM005", name: "Airport Road", type: "traffic", status: "online", location: { lat: 19.8534, lng: 75.3912 } },
  ];

  // Connect to Python server WebSocket for real-time updates
  useEffect(() => {
    const connectWebSocket = () => {
      try {
        const wsUrl = CAMERA_SERVER_URL.replace('http', 'ws').replace('https', 'wss') + '/ws/dashboard';
        const ws = new WebSocket(wsUrl);
        
        ws.onopen = () => {
          console.log('🔌 Connected to Camera Server WebSocket');
          setWsConnected(true);
        };
        
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            if (data.type === 'init') {
              // Initial parking data from Python server
              console.log('📊 Received initial parking data:', data.parking_lots?.length);
            } else if (data.type === 'parking_update') {
              // Real-time update from mobile camera
              console.log('🚗 Parking update:', data.parking_id, 'Vehicles:', data.data?.vehicle_count);
              
              const updateData = data.data || {};
              
              // Update camera status with full detection data
              setCameraStatus(prev => ({
                ...prev,
                [data.parking_id]: {
                  cameraConnected: true,
                  lastUpdate: new Date().toISOString(),
                  vehicleCount: updateData.vehicle_count || 0,
                  occupied: updateData.occupied || 0,
                  available: updateData.available || 0,
                  totalSlots: updateData.total_slots || 0,
                  occupancyRate: updateData.occupancy_rate || 0,
                  slots: updateData.slots || [],
                  detections: updateData.detections || [],
                  processedFrame: updateData.processed_frame || null,
                  ai_method: updateData.ai_method || 'AI',
                  vehicleCounts: updateData.vehicle_counts || {},
                  timestamp: updateData.timestamp
                }
              }));
              
              // Also update parking areas with real-time data
              setParkingAreas(prev => prev.map(area => 
                area.id === data.parking_id 
                  ? {
                      ...area,
                      availableSlots: updateData.available || area.availableSlots,
                      lastAIUpdate: updateData.timestamp
                    }
                  : area
              ));
            }
          } catch (e) {
            console.error('WS message parse error:', e);
          }
        };
        
        ws.onclose = () => {
          console.log('🔌 WebSocket disconnected, reconnecting...');
          setWsConnected(false);
          setTimeout(connectWebSocket, 3000);
        };
        
        ws.onerror = (err) => {
          console.log('⚠️ WebSocket error (Python server may not be running)');
        };
        
        wsRef.current = ws;
      } catch (e) {
        console.log('⚠️ WebSocket connection failed');
      }
    };
    
    connectWebSocket();
    
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  // Listen to Firebase parking collection directly
  useEffect(() => {
    const unsubscribe = onSnapshot(collection(db, "parking"), (snapshot) => {
      const data = snapshot.docs.map(doc => {
        const docData = doc.data();
        
        // Handle GeoPoint format
        let locationArray = null;
        if (docData.location) {
          if (docData.location.latitude !== undefined) {
            locationArray = [docData.location.latitude, docData.location.longitude];
          } else if (Array.isArray(docData.location)) {
            locationArray = docData.location;
          }
        }

        return {
          id: doc.id,
          name: docData.address,
          address: docData.address,
          type: "parking",
          status: "online",
          totalSlots: docData.totalSlots,
          availableSlots: docData.availableSlots,
          isLegal: docData.isLegal,
          location: locationArray ? { lat: locationArray[0], lng: locationArray[1] } : null,
          streamUrl: docData.streamUrl || null, // Support for real camera streams
          parkingType: docData.parkingType || "free",
          vehicleTypes: docData.vehicleTypes || ["car"],
          ratePerHour: docData.ratePerHour || 0
        };
      });
      
      setParkingAreas(data);
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  // Combine static cameras with parking cameras
  const allCameras = [
    ...staticCameras,
    ...parkingAreas.map(area => {
      const realTimeInfo = cameraStatus[area.id];
      return {
        ...area,
        type: "parking", // Mark as parking camera
        status: "online", // Parking cameras are always online
        name: area.name || area.address || `Parking ${area.id}`, // Ensure name exists
        parkingEnabled: true,
        cameraConnected: realTimeInfo?.cameraConnected || false,
        vehicleCount: realTimeInfo?.vehicleCount || 0,
        realTimeData: realTimeInfo || null,
        parkingData: {
          totalSlots: area.totalSlots,
          availableSlots: realTimeInfo?.available || area.availableSlots,
          occupied: realTimeInfo?.occupied || (area.totalSlots - area.availableSlots),
          available: realTimeInfo?.available || area.availableSlots,
          slots: realTimeInfo?.slots || [],
          detections: realTimeInfo?.detections || []
        }
      };
    })
  ];

  // Filter cameras
  const filteredCameras = filter === "all" 
    ? allCameras 
    : allCameras.filter(c => c.type === filter);

  // Calculate stats
  const connectedCameras = Object.values(cameraStatus).filter(s => s.cameraConnected).length;
  const stats = {
    total: allCameras.length,
    online: allCameras.filter(c => c.status === "online").length,
    offline: allCameras.filter(c => c.status === "offline").length,
    parking: parkingAreas.length,
    traffic: staticCameras.filter(c => c.type === "traffic").length,
    surveillance: staticCameras.filter(c => c.type === "surveillance").length,
    camerasConnected: connectedCameras
  };

  const parkingStats = {
    totalSlots: parkingAreas.reduce((sum, a) => sum + (a.totalSlots || 0), 0),
    available: parkingAreas.reduce((sum, a) => sum + (a.availableSlots || 0), 0),
    occupied: parkingAreas.reduce((sum, a) => sum + ((a.totalSlots || 0) - (a.availableSlots || 0)), 0),
  };

  const getTypeIcon = (type) => {
    switch (type) {
      case "traffic": return <Camera className="w-4 h-4" />;
      case "parking": return <ParkingCircle className="w-4 h-4" />;
      default: return <Video className="w-4 h-4" />;
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <RefreshCw className="w-10 h-10 animate-spin text-blue-500 mx-auto mb-3" />
          <p className="text-gray-500">Loading cameras from Firebase...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
              <Camera className="w-5 h-5 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-800">{stats.total}</p>
              <p className="text-xs text-gray-500">Total Cameras</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
              <CheckCircle className="w-5 h-5 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-green-600">{stats.online}</p>
              <p className="text-xs text-gray-500">Online</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center">
              <ParkingCircle className="w-5 h-5 text-purple-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-purple-600">{stats.parking}</p>
              <p className="text-xs text-gray-500">Parking Cams</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-orange-100 rounded-lg flex items-center justify-center">
              <Car className="w-5 h-5 text-orange-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-orange-600">{parkingStats.totalSlots}</p>
              <p className="text-xs text-gray-500">Total Slots</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
              <Activity className="w-5 h-5 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-green-600">{parkingStats.available}</p>
              <p className="text-xs text-gray-500">Available</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
              <AlertTriangle className="w-5 h-5 text-red-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-red-600">{parkingStats.occupied}</p>
              <p className="text-xs text-gray-500">Occupied</p>
            </div>
          </div>
        </div>
      </div>

      {/* Filter and View Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4 bg-white p-4 rounded-xl shadow-sm border">
        <div className="flex flex-wrap gap-2">
          {["all", "parking", "traffic", "surveillance"].map((type) => (
            <button
              key={type}
              onClick={() => setFilter(type)}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
                filter === type
                  ? "bg-blue-600 text-white"
                  : "bg-gray-100 text-gray-700 hover:bg-gray-200"
              }`}
            >
              {type === "all" ? "All Cameras" : 
               type === "parking" ? `🅿 Parking (${stats.parking})` :
               type === "traffic" ? `🚦 Traffic (${stats.traffic})` :
               `📹 Surveillance (${stats.surveillance})`}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-500 flex items-center gap-1">
            <Cpu className="w-4 h-4 text-green-500" />
            AI Detection Active
          </span>
          <button
            onClick={() => setViewMode(viewMode === "grid" ? "list" : "grid")}
            className="p-2 rounded-lg bg-gray-100 hover:bg-gray-200 transition"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Camera Grid */}
      <div className={`grid gap-4 ${
        viewMode === "grid" 
          ? "grid-cols-1 md:grid-cols-2 lg:grid-cols-3" 
          : "grid-cols-1"
      }`}>
        {filteredCameras.map((camera) => (
          <div
            key={camera.id}
            className="bg-white rounded-xl shadow-sm border overflow-hidden hover:shadow-lg transition cursor-pointer group"
            onClick={() => setSelectedCamera(camera)}
          >
            {/* Camera Feed */}
            <div className={`relative ${viewMode === "grid" ? "h-52" : "h-72"} bg-gray-900`}>
              {camera.status === "online" ? (
                camera.type === "parking" ? (
                  // Use Real-Time AI Feed for parking cameras
                  camera.cameraConnected || camera.realTimeData ? (
                    <RealTimeAIFeed 
                      camera={camera} 
                      realTimeData={camera.realTimeData}
                      isLarge={viewMode === "list"} 
                    />
                  ) : (
                    <LiveCameraFeed 
                      camera={camera} 
                      parkingData={camera.parkingData}
                      isLarge={viewMode === "list"} 
                    />
                  )
                ) : (
                  // Traffic/Surveillance simulated feed
                  <div className="w-full h-full bg-gradient-to-br from-gray-800 to-gray-900 flex items-center justify-center">
                    <div className="text-center">
                      <Video className="w-12 h-12 text-gray-600 mx-auto mb-2" />
                      <p className="text-gray-500 text-sm">{camera.name}</p>
                      <p className="text-green-500 text-xs mt-1">● Live Stream</p>
                    </div>
                    {/* Live indicator */}
                    <div className="absolute top-2 left-2 flex items-center gap-2">
                      <div className="bg-red-500/90 px-2 py-1 rounded-md flex items-center gap-1">
                        <div className="w-2 h-2 bg-white rounded-full animate-pulse" />
                        <span className="text-xs text-white">LIVE</span>
                      </div>
                    </div>
                    <div className="absolute bottom-2 right-2 bg-black/60 px-2 py-1 rounded-md">
                      <span className="text-xs text-white font-mono">
                        {new Date().toLocaleTimeString()}
                      </span>
                    </div>
                  </div>
                )
              ) : (
                <div className="w-full h-full flex items-center justify-center">
                  <div className="text-center">
                    <VideoOff className="w-12 h-12 text-red-400 mx-auto mb-2" />
                    <p className="text-gray-400 text-sm">Camera Offline</p>
                  </div>
                </div>
              )}

              {/* Expand button */}
              <button 
                className="absolute top-2 right-2 p-2 bg-black/50 rounded-lg opacity-0 group-hover:opacity-100 transition z-10"
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedCamera(camera);
                }}
              >
                <Maximize2 className="w-4 h-4 text-white" />
              </button>
              
              {/* Camera connection status for parking */}
              {camera.type === "parking" && (
                <div className={`absolute top-2 right-12 px-2 py-1 rounded-md text-xs font-medium
                  ${camera.cameraConnected 
                    ? 'bg-green-500 text-white' 
                    : 'bg-orange-500 text-white'
                  }`}>
                  {camera.cameraConnected ? '📹 Camera Live' : '⏳ Waiting'}
                </div>
              )}
            </div>

            {/* Camera Info */}
            <div className="p-4">
              <div className="flex items-start justify-between mb-2">
                <div>
                  <h3 className="font-semibold text-gray-800">{camera.name || camera.address}</h3>
                  {camera.location && (
                    <p className="text-xs text-gray-500 flex items-center gap-1 mt-1">
                      <MapPin className="w-3 h-3" />
                      {camera.location.lat?.toFixed(4)}, {camera.location.lng?.toFixed(4)}
                    </p>
                  )}
                </div>
                <div className={`px-2 py-1 rounded-full text-xs font-medium flex items-center gap-1
                  ${camera.status === "online" ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"}`}>
                  <div className={`w-2 h-2 rounded-full ${camera.status === "online" ? "bg-green-500" : "bg-red-500"}`} />
                  {camera.status}
                </div>
              </div>

              <div className="flex items-center justify-between mt-3">
                <span className="flex items-center gap-2 text-sm text-gray-600 bg-gray-100 px-2 py-1 rounded">
                  {getTypeIcon(camera.type)}
                  {camera.type}
                </span>

                {camera.parkingEnabled && camera.parkingData && (
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-green-600">
                      {camera.parkingData.available} free
                    </span>
                    <span className="text-gray-400">/</span>
                    <span className="text-sm text-gray-500">
                      {camera.parkingData.totalSlots}
                    </span>
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Empty State */}
      {filteredCameras.length === 0 && (
        <div className="text-center py-12 bg-white rounded-xl border">
          <Camera className="w-16 h-16 text-gray-300 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-700">No cameras found</h3>
          <p className="text-gray-500 mt-1">
            {filter === "parking" 
              ? "Add parking areas in the Parking section to see parking cameras"
              : "No cameras match the current filter"}
          </p>
        </div>
      )}

      {/* Camera Detail Modal */}
      {selectedCamera && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl max-w-5xl w-full max-h-[90vh] overflow-auto">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-xl font-bold text-gray-800">{selectedCamera.name || selectedCamera.address}</h2>
                  <p className="text-sm text-gray-500 flex items-center gap-1 mt-1">
                    <MapPin className="w-4 h-4" />
                    {selectedCamera.location?.lat?.toFixed(6)}, {selectedCamera.location?.lng?.toFixed(6)}
                  </p>
                </div>
                <button
                  onClick={() => setSelectedCamera(null)}
                  className="p-2 hover:bg-gray-100 rounded-lg transition"
                >
                  <X className="w-6 h-6" />
                </button>
              </div>

              {/* Large Live Preview */}
              <div className="relative h-[450px] bg-gray-900 rounded-xl overflow-hidden mb-4">
                {selectedCamera.status === "online" ? (
                  selectedCamera.type === "parking" ? (
                    // Use Real-Time AI Feed for parking cameras in modal
                    selectedCamera.cameraConnected || selectedCamera.realTimeData ? (
                      <RealTimeAIFeed 
                        camera={selectedCamera} 
                        realTimeData={selectedCamera.realTimeData}
                        isLarge={true} 
                      />
                    ) : (
                      <LiveCameraFeed 
                        camera={selectedCamera} 
                        parkingData={selectedCamera.parkingData}
                        isLarge={true} 
                      />
                    )
                  ) : (
                    <div className="w-full h-full bg-gradient-to-br from-gray-800 to-gray-900 flex items-center justify-center">
                      <div className="text-center">
                        <Video className="w-20 h-20 text-gray-600 mx-auto mb-3" />
                        <p className="text-gray-400 text-lg">{selectedCamera.name}</p>
                        <p className="text-green-500 text-sm mt-2">● Live Stream Active</p>
                        <p className="text-gray-500 text-xs mt-4">
                          Connect real RTSP camera for live feed
                        </p>
                      </div>
                      <div className="absolute top-4 left-4 flex items-center gap-2">
                        <div className="bg-red-500/90 px-3 py-1.5 rounded-md flex items-center gap-2">
                          <div className="w-2 h-2 bg-white rounded-full animate-pulse" />
                          <span className="text-sm text-white font-medium">LIVE</span>
                        </div>
                        <div className="bg-green-500/90 px-3 py-1.5 rounded-md flex items-center gap-2">
                          <Cpu className="w-4 h-4 text-white" />
                          <span className="text-sm text-white">AI Active</span>
                        </div>
                      </div>
                      <div className="absolute bottom-4 right-4 bg-black/60 px-3 py-1.5 rounded-md">
                        <span className="text-sm text-white font-mono">
                          {new Date().toLocaleTimeString()}
                        </span>
                      </div>
                    </div>
                  )
                ) : (
                  <div className="absolute inset-0 flex items-center justify-center">
                    <VideoOff className="w-20 h-20 text-red-400" />
                  </div>
                )}
              </div>

              {/* Parking Details */}
              {selectedCamera.parkingEnabled && selectedCamera.parkingData && (
                <div className="bg-gradient-to-r from-purple-50 to-blue-50 rounded-xl p-5 mb-4 border border-purple-100">
                  <h3 className="font-semibold mb-4 flex items-center gap-2 text-purple-800">
                    <Cpu className="w-5 h-5" />
                    AI Parking Detection - Live from Firebase
                  </h3>
                  <div className="grid grid-cols-4 gap-4">
                    <div className="bg-white p-4 rounded-xl text-center shadow-sm">
                      <p className="text-3xl font-bold text-blue-600">{selectedCamera.parkingData.totalSlots}</p>
                      <p className="text-sm text-gray-500 mt-1">Total Slots</p>
                    </div>
                    <div className="bg-white p-4 rounded-xl text-center shadow-sm">
                      <p className="text-3xl font-bold text-red-600">{selectedCamera.parkingData.occupied}</p>
                      <p className="text-sm text-gray-500 mt-1">Occupied</p>
                    </div>
                    <div className="bg-white p-4 rounded-xl text-center shadow-sm">
                      <p className="text-3xl font-bold text-green-600">{selectedCamera.parkingData.available}</p>
                      <p className="text-sm text-gray-500 mt-1">Available</p>
                    </div>
                    <div className="bg-white p-4 rounded-xl text-center shadow-sm">
                      <p className={`text-3xl font-bold ${
                        (selectedCamera.parkingData.occupied / selectedCamera.parkingData.totalSlots) > 0.8 
                          ? 'text-red-600' 
                          : 'text-green-600'
                      }`}>
                        {Math.round((selectedCamera.parkingData.occupied / selectedCamera.parkingData.totalSlots) * 100)}%
                      </p>
                      <p className="text-sm text-gray-500 mt-1">Occupancy</p>
                    </div>
                  </div>
                </div>
              )}

              {/* Real Camera Integration Info */}
              <div className="bg-gradient-to-r from-blue-50 to-purple-50 rounded-xl p-4 mb-4 border border-blue-200">
                <h3 className="font-semibold mb-2 flex items-center gap-2 text-blue-800">
                  <Smartphone className="w-5 h-5" />
                  📱 Connect Mobile Camera (Real-Time Detection)
                </h3>
                <p className="text-sm text-gray-600 mb-3">
                  Use your phone camera for live parking detection. Opens camera streaming page.
                </p>
                <div className="flex gap-3">
                  <a 
                    href={`${CAMERA_SERVER_URL}/camera/connect`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex-1 px-4 py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg 
                      text-sm font-medium hover:from-blue-700 hover:to-purple-700 transition flex items-center justify-center gap-2"
                  >
                    <Smartphone className="w-5 h-5" />
                    Open Mobile Camera
                    <ExternalLink className="w-4 h-4" />
                  </a>
                  <a 
                    href={`${CAMERA_SERVER_URL}/docs`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="px-4 py-3 bg-gray-200 text-gray-700 rounded-lg text-sm hover:bg-gray-300 transition flex items-center gap-2"
                  >
                    API Docs
                    <ExternalLink className="w-4 h-4" />
                  </a>
                </div>
                <div className="mt-3 p-3 bg-white rounded-lg border">
                  <p className="text-xs text-gray-500 flex items-center gap-2">
                    <Zap className="w-4 h-4 text-yellow-500" />
                    <strong>How it works:</strong> Open the link on your phone → Select this parking → 
                    Start camera → AI will detect vehicles and update slots in real-time!
                  </p>
                </div>
                <p className="text-xs text-gray-400 mt-2">
                  🔧 Python server must be running: <code className="bg-gray-100 px-1 rounded">cd python-server && python main.py</code>
                </p>
              </div>

              {/* Actions */}
              <div className="flex gap-3">
                <button className="flex-1 py-3 bg-blue-600 text-white rounded-lg 
                hover:bg-blue-700 transition flex items-center justify-center gap-2">
                  <RefreshCw className="w-4 h-4" />
                  Refresh Feed
                </button>
                <button className="flex-1 py-3 bg-purple-600 text-white rounded-lg 
                hover:bg-purple-700 transition flex items-center justify-center gap-2">
                  <Eye className="w-4 h-4" />
                  View Analytics
                </button>
                <button className="flex-1 py-3 bg-gray-100 text-gray-700 rounded-lg 
                hover:bg-gray-200 transition flex items-center justify-center gap-2">
                  <Camera className="w-4 h-4" />
                  Take Snapshot
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
