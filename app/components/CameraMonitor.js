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
import {
  FINE_AMOUNTS,
  VIOLATION_TYPES,
  createManualViolation,
  checkRecentViolation,
  findOwnerContactByVehicle,
  normalizeVehicleNumber
} from "../../services/violationService";
import { usePersistentState } from "./usePersistentState";

// Python Server URL - Use HTTPS since server runs with SSL
// Main backend API server (FastAPI) - runs on port 8000
const CAMERA_SERVER_URL = process.env.NEXT_PUBLIC_CAMERA_SERVER || "http://localhost:8000";

// Webcam/ANPR server (webcam_server.py) - runs on port 8001
const WEBCAM_SERVER_URL = process.env.NEXT_PUBLIC_WEBCAM_SERVER || "http://localhost:8001";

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
      // Use WEBCAM_SERVER_URL for MJPEG streams (port 8001)
      setStreamUrl(`${WEBCAM_SERVER_URL}/stream/${parkingId}`);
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
  
  // Use WEBCAM_SERVER_URL for MJPEG streams (port 8001)
  const streamUrl = `${WEBCAM_SERVER_URL}/stream/${camera?.id}`;
  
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

// Violation Alert Component - handles warning and captured states
function ViolationAlertBanner({ violation, onClose }) {
  if (!violation) return null;
  
  const isWarning = violation.isWarning;
  const isCaptured = violation.isCaptured;
  
  // Different styles for warning vs captured
  const bgColor = isCaptured ? 'bg-red-700' : isWarning ? 'bg-orange-600' : 'bg-red-600';
  const borderColor = isCaptured ? 'border-red-500' : isWarning ? 'border-orange-400' : 'border-red-400';
  
  return (
    <div className="fixed top-4 right-4 z-50 animate-pulse">
      <div className={`${bgColor} text-white p-4 rounded-lg shadow-2xl border-2 ${borderColor} max-w-md`}>
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-white/20 p-2 rounded-full">
              <AlertTriangle className="w-6 h-6 text-white animate-bounce" />
            </div>
            <div>
              <h3 className="font-bold text-lg">
                {isCaptured ? '📸 VIOLATION CAPTURED!' : 
                 isWarning ? '⚠️ WARNING: Over Capacity!' : 
                 '🚨 PARKING VIOLATION DETECTED!'}
              </h3>
              <p className="text-red-100 text-sm mt-1">{violation.parkingName}</p>
              {violation.message && (
                <p className="text-yellow-200 text-sm mt-1">{violation.message}</p>
              )}
            </div>
          </div>
          <button onClick={onClose} className="text-white/80 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>
        
        <div className="mt-3 bg-black/20 rounded-lg p-3">
          <div className="grid grid-cols-2 gap-2 text-sm">
            <div>
              <span className="text-red-200">Vehicles Detected:</span>
              <span className="ml-2 font-bold text-2xl">{violation.vehicleCount}</span>
            </div>
            <div>
              <span className="text-red-200">Total Slots:</span>
              <span className="ml-2 font-bold text-2xl">{violation.totalSlots}</span>
            </div>
          </div>
          <div className="mt-2 pt-2 border-t border-white/20">
            <span className="text-red-200">Over Capacity:</span>
            <span className="ml-2 font-bold text-yellow-300 text-xl">+{violation.overCount} vehicles</span>
          </div>
          
          {/* Grace period countdown for warnings */}
          {isWarning && violation.graceRemaining && (
            <div className="mt-2 pt-2 border-t border-white/20">
              <span className="text-yellow-200">⏱️ Time Remaining:</span>
              <span className="ml-2 font-bold text-yellow-300 text-xl">{violation.graceRemaining}s</span>
            </div>
          )}
          
          {/* Violation count for captured */}
          {isCaptured && violation.violationNumber && (
            <div className="mt-2 pt-2 border-t border-white/20">
              <span className="text-red-200">📸 Violation #:</span>
              <span className="ml-2 font-bold text-white text-xl">{violation.violationNumber}</span>
              <span className="ml-2 text-xs text-red-200">(Evidence saved to database)</span>
            </div>
          )}
        </div>
        
        <div className="mt-3 flex items-center justify-between text-xs text-red-200">
          <span>{isCaptured ? 'Evidence captured & saved' : 'AI Camera System'}</span>
          <span>Fine: ₹{(violation.overCount || 1) * 500}</span>
        </div>
      </div>
    </div>
  );
}

function VehicleStatusBadge({ status }) {
  if (status === "BOOKED") {
    return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-green-100 text-green-700 border border-green-200">BOOKED</span>;
  }
  return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-gray-100 text-gray-700 border border-gray-200">OTHER</span>;
}

function RaiseViolationModal({
  open,
  onClose,
  zone,
  parkingAreas,
  bookedPlates,
  plate,
  ownerPhone,
  evidencePreview,
  onCreated
}) {
  const [vehicleNumber, setVehicleNumber] = useState("");
  const [selectedParkingId, setSelectedParkingId] = useState("");
  const [violationType, setViolationType] = useState(VIOLATION_TYPES.ILLEGAL_PARKING);
  const [fineAmount, setFineAmount] = useState(FINE_AMOUNTS[VIOLATION_TYPES.ILLEGAL_PARKING] || 500);
  const [note, setNote] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    const normalized = normalizeVehicleNumber(plate || "");
    setVehicleNumber(normalized);
    setSelectedParkingId(zone?.id || "");
    setFineAmount(FINE_AMOUNTS[VIOLATION_TYPES.ILLEGAL_PARKING] || 500);
    setViolationType(VIOLATION_TYPES.ILLEGAL_PARKING);
    setNote("");
    setDueDate("");
  }, [open, plate, zone]);

  useEffect(() => {
    setFineAmount(FINE_AMOUNTS[violationType] || 500);
  }, [violationType]);

  if (!open) return null;
  const optionsMap = new Map();
  (parkingAreas || []).forEach((area) => {
    if (!area?.id) return;
    optionsMap.set(String(area.id), {
      id: String(area.id),
      address: area.address || area.name || String(area.id),
      name: area.name || area.address || String(area.id)
    });
  });
  if (zone?.id) {
    const zoneId = String(zone.id);
    if (!optionsMap.has(zoneId)) {
      optionsMap.set(zoneId, {
        id: zoneId,
        address: zone.address || zone.name || zoneId,
        name: zone.name || zone.address || zoneId
      });
    }
  }
  if (selectedParkingId && !optionsMap.has(String(selectedParkingId))) {
    const fallbackId = String(selectedParkingId);
    optionsMap.set(fallbackId, {
      id: fallbackId,
      address: zone?.address || zone?.name || fallbackId,
      name: zone?.name || zone?.address || fallbackId
    });
  }
  const areaOptions = Array.from(optionsMap.values());
  const selectedParkingArea = areaOptions.find((p) => p.id === selectedParkingId) || zone;

  const submitViolation = async () => {
    const normalizedPlate = normalizeVehicleNumber(vehicleNumber);
    if (!normalizedPlate || !selectedParkingArea?.id) {
      alert("Vehicle number and parking zone are required.");
      return;
    }
    if ((bookedPlates || []).includes(normalizedPlate)) {
      alert("This vehicle is currently in booked list for this zone.");
      return;
    }

    const hasRecentDuplicate = await checkRecentViolation(normalizedPlate, selectedParkingArea.id);
    let allowDuplicate = false;
    if (hasRecentDuplicate) {
      const proceed = window.confirm(
        "Recent violation already exists for this vehicle in this zone (within 1 hour). Do you still want to raise a new violation?"
      );
      if (!proceed) return;
      allowDuplicate = true;
    }

    setSaving(true);
    try {
      const result = await createManualViolation({
        actionType: "illegal_parking",
        violationType,
        fineAmount: Number(fineAmount) || 500,
        imageUrl: evidencePreview || "",
        note: note || "Raised by admin from realtime zone monitor",
        description: `Manual violation raised for ${normalizedPlate} at ${selectedParkingArea.address || selectedParkingArea.name || selectedParkingArea.id}`,
        vehicleNumber: normalizedPlate,
        parkingAreaId: selectedParkingArea.id,
        parkingAreaName: selectedParkingArea.address || selectedParkingArea.name || selectedParkingArea.id,
        address: selectedParkingArea.address || selectedParkingArea.name || "",
        totalSlots: Number(selectedParkingArea.totalSlots || 0),
        detectedVehicles: Number(selectedParkingArea.realTimeData?.vehicleCount || 0),
        ownerPhone: ownerPhone || "",
        dueAt: dueDate ? new Date(dueDate).toISOString() : null,
        status: "Active",
        allowDuplicate
      });

      if (!result.success) {
        alert(result.error || "Failed to raise violation.");
        return;
      }

      if (ownerPhone) {
        await fetch("/api/violations/notify", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            violationId: result.id,
            phone: ownerPhone,
            vehicleNumber: normalizedPlate,
            parkingAreaName: selectedParkingArea.address || selectedParkingArea.name || selectedParkingArea.id,
            fineAmount: Number(fineAmount) || 500,
            dueAt: dueDate || null,
            channel: "sms"
          })
        });
      }

      onCreated?.();
      onClose?.();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[70] flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl w-full max-w-2xl border border-[#e5e7eb] shadow-2xl overflow-hidden">
        <div className="px-6 py-4 border-b bg-gradient-to-r from-[#1e40af] to-[#3b82f6] flex items-center justify-between">
          <div>
            <h3 className="text-lg font-bold text-white">Raise Parking Violation</h3>
            <p className="text-xs text-blue-100">Professional enforcement form</p>
          </div>
          <button onClick={onClose} className="p-2 rounded bg-white/10 hover:bg-white/20">
            <X className="w-5 h-5 text-white" />
          </button>
        </div>
        <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-4 bg-[#f8fafc]">
          <div className="md:col-span-2 bg-white rounded-xl border p-3">
            <p className="text-xs font-semibold text-gray-500 mb-1">Zone</p>
            <select
              value={selectedParkingId}
              onChange={(e) => setSelectedParkingId(e.target.value)}
              className="w-full mt-1 border border-gray-200 rounded-lg px-3 py-2 text-sm bg-white text-[#1e40af] font-semibold"
            >
              <option value="">Select parking area</option>
              {areaOptions.map((area) => (
                <option key={area.id} value={area.id}>
                  {area.address || area.name || area.id}
                </option>
              ))}
            </select>
            {areaOptions.length === 0 && (
              <p className="text-[11px] text-red-500 mt-1">No parking area found. Please select a zone from camera list first.</p>
            )}
          </div>
          <div>
            <label className="text-xs text-gray-600 font-semibold">Vehicle Number</label>
            <input
              value={vehicleNumber}
              onChange={(e) => setVehicleNumber(e.target.value.toUpperCase())}
              className="mt-1 w-full border border-gray-200 rounded-lg px-3 py-2 text-sm bg-white"
              placeholder="MH12AB1234"
            />
          </div>
          <div>
            <label className="text-xs text-gray-600 font-semibold">Violation Type</label>
            <select
              value={violationType}
              onChange={(e) => setViolationType(e.target.value)}
              className="mt-1 w-full border border-gray-200 rounded-lg px-3 py-2 text-sm bg-white"
            >
              {Object.values(VIOLATION_TYPES).map((type) => (
                <option key={type} value={type}>{type}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-600 font-semibold">Fine Amount (INR)</label>
            <input
              type="number"
              min="0"
              value={fineAmount}
              onChange={(e) => setFineAmount(e.target.value)}
              className="mt-1 w-full border border-gray-200 rounded-lg px-3 py-2 text-sm bg-white"
            />
          </div>
          <div>
            <label className="text-xs text-gray-600 font-semibold">Due Date</label>
            <input
              type="datetime-local"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              className="mt-1 w-full border border-gray-200 rounded-lg px-3 py-2 text-sm bg-white"
            />
          </div>
          <div className="md:col-span-2 bg-white rounded-xl border p-3">
            <p className="text-xs text-gray-600 font-semibold mb-2">Evidence Preview (Realtime)</p>
            {evidencePreview ? (
              <img src={evidencePreview} alt="Evidence preview" className="w-full h-40 object-cover rounded-lg border" />
            ) : (
              <p className="text-xs text-gray-500">No live frame preview available right now. Violation will still be recorded.</p>
            )}
          </div>
          <div className="md:col-span-2">
            <label className="text-xs text-gray-600 font-semibold">Notes</label>
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="mt-1 w-full border border-gray-200 rounded-lg px-3 py-2 text-sm min-h-24 bg-white"
              placeholder="Add details for violation..."
            />
          </div>
        </div>
        <div className="p-5 border-t flex justify-end gap-2 bg-white">
          <button onClick={onClose} className="px-4 py-2 rounded-lg bg-gray-100 text-gray-700 hover:bg-gray-200">Cancel</button>
          <button
            onClick={submitViolation}
            disabled={saving}
            className="px-4 py-2 rounded-lg bg-[#1e40af] text-white hover:bg-[#1d4ed8] disabled:opacity-50 font-semibold"
          >
            {saving ? "Raising..." : "Raise Violation"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function CameraMonitor() {
  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCamera, setSelectedCamera] = usePersistentState("parking-cctv.selectedCamera", null);
  const [viewMode, setViewMode] = usePersistentState("parking-cctv.viewMode", "grid"); // grid or list
  const [activeTab, setActiveTab] = usePersistentState("parking-cctv.activeTab", "cameras"); // "cameras" or "slots"
  const [wsConnected, setWsConnected] = useState(false);
  const [cameraStatus, setCameraStatus] = useState({}); // Track which cameras have mobile connected
  const [violationAlert, setViolationAlert] = useState(null); // Track active violation alert
  const [zoneSearch, setZoneSearch] = usePersistentState("parking-cctv.zoneSearch", "");
  const [zoneBookingsByParking, setZoneBookingsByParking] = useState({});
  const [bookingsSyncReady, setBookingsSyncReady] = useState(false);
  const [raiseModalOpen, setRaiseModalOpen] = useState(false);
  const [raiseContext, setRaiseContext] = useState({ zone: null, plate: "", phone: "", evidencePreview: "" });
  const wsRef = useRef(null);

  // Auto-dismiss violation alert after 10 seconds
  useEffect(() => {
    if (violationAlert) {
      const timer = setTimeout(() => setViolationAlert(null), 10000);
      return () => clearTimeout(timer);
    }
  }, [violationAlert]);

  // Removed static traffic and surveillance cameras - showing only parking cameras

  // Connect to Webcam server WebSocket for real-time updates (port 8001)
  useEffect(() => {
    const connectWebSocket = () => {
      try {
        // Use WEBCAM_SERVER_URL for WebSocket (webcam_server.py on port 8001)
        const wsUrl = WEBCAM_SERVER_URL.replace('http', 'ws').replace('https', 'wss') + '/ws/webcam-dashboard';
        console.log('🔌 Connecting to Webcam WebSocket:', wsUrl);
        const ws = new WebSocket(wsUrl);
        
        ws.onopen = () => {
          console.log('✅ Connected to Webcam Server WebSocket');
          setWsConnected(true);
        };
        
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            if (data.type === 'init') {
              // Initial parking data from Python server
              console.log('📊 Received initial parking data:', data.parking_lots?.length);
            } else if (data.type === 'parking_update' || data.type === 'detection_update') {
              // Real-time update from webcam camera
              const targetId = data.target_id || data.parking_id;
              console.log('🚗 Parking update:', targetId, 'Vehicles:', data.vehicle_count);
              
              // Check for violations
              if (data.is_violation) {
                console.log('🚨 VIOLATION DETECTED:', targetId, 'Over:', data.over_count);
                setViolationAlert({
                  parkingId: targetId,
                  parkingName: data.target_name || targetId,
                  vehicleCount: data.vehicle_count,
                  totalSlots: data.total_slots,
                  overCount: data.over_count,
                  timestamp: data.timestamp,
                  isViolation: true
                });
              }
              
              // Update camera status with full detection data
              setCameraStatus(prev => ({
                ...prev,
                [targetId]: {
                  cameraConnected: true,
                  lastUpdate: new Date().toISOString(),
                  vehicleCount: data.vehicle_count || 0,
                  occupied: data.occupied || 0,
                  available: data.available || 0,
                  totalSlots: data.total_slots || 0,
                  occupancyRate: data.occupancy_rate || 0,
                  slots: data.slots || [],
                  detections: data.detections || [],
                  processedFrame: data.processed_frame || null,
                  ai_method: data.anpr_active ? 'ANPR' : 'YOLO',
                  vehicleCounts: data.vehicle_counts || {},
                  timestamp: data.timestamp,
                  isViolation: data.is_violation || false,
                  overCount: data.over_count || 0,
                  recentPlates: data.recent_plates || [],
                  unbookedPlates: data.unbooked_plates || [],
                  unbookedCount: data.unbooked_count || 0,
                  bookingValidationActive: data.booking_validation_active || false,
                  bookingSyncReady: data.booking_sync_ready || false
                }
              }));
              
              // Also update parking areas with real-time data
              setParkingAreas(prev => prev.map(area => 
                area.id === targetId 
                  ? {
                      ...area,
                      availableSlots: data.available || area.availableSlots,
                      lastAIUpdate: data.timestamp
                    }
                  : area
              ));
            } else if (data.type === 'violation_warning') {
              // Violation warning - grace period countdown
              console.log('⚠️ Violation Warning:', data.target_name, 'Grace:', data.grace_remaining);
              setViolationAlert({
                parkingId: data.target_id,
                parkingName: data.target_name,
                vehicleCount: data.vehicle_count,
                totalSlots: data.total_slots,
                overCount: data.over_count,
                graceRemaining: data.grace_remaining,
                message: data.message,
                isWarning: true,
                timestamp: data.timestamp
              });
            } else if (data.type === 'violation_captured') {
              // Violation was captured!
              console.log('🚨 VIOLATION CAPTURED:', data.target_name);
              setViolationAlert({
                parkingId: data.target_id,
                parkingName: data.target_name,
                vehicleCount: data.vehicle_count,
                totalSlots: data.total_slots,
                overCount: data.over_count,
                violationNumber: data.violation_number,
                message: data.message,
                isCaptured: true,
                timestamp: data.timestamp
              });
            } else if (data.type === 'violation_cleared') {
              // Violation cleared
              console.log('✅ Violation Cleared:', data.target_name);
              setViolationAlert(null);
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

  // Show only parking cameras (grouped by parking area)
  const allCameras = [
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

  // Show only parking cameras (no filtering needed)
  const filteredCameras = allCameras;
  const selectedCameraLive = selectedCamera
    ? filteredCameras.find((c) => c.id === selectedCamera.id) || selectedCamera
    : null;

  useEffect(() => {
    const unsubscribe = onSnapshot(collection(db, "bookings"), (snapshot) => {
      const nextByParking = {};

      snapshot.docs.forEach((d) => {
        const data = d.data() || {};
        const parkingId = String(
          data.parkingSpotId
          || data.parkingAreaId
          || data.parkingId
          || data.parking_id
          || data.zoneId
          || ""
        );

        if (!parkingId) {
          return;
        }

        const plateRaw = data.vehicleNumber || data.vehicle_number || data.vehicleNo || "";
        const plate = normalizeVehicleNumber(plateRaw);
        const statusRaw = String(data.status || data.bookingStatus || "").toUpperCase();
        const isBooked = ["CONFIRMED", "BOOKED", "ACTIVE"].includes(statusRaw);

        if (!isBooked) {
          return;
        }

        if (!nextByParking[parkingId]) {
          nextByParking[parkingId] = [];
        }

        nextByParking[parkingId].push({
          bookingId: d.id,
          plateNumber: plate || "UNKNOWN",
          vehicleType: data.vehicleType || data.vehicle_type || "car",
          status: "BOOKED"
        });
      });

      Object.keys(nextByParking).forEach((parkingId) => {
        nextByParking[parkingId].sort((a, b) => a.plateNumber.localeCompare(b.plateNumber));
      });

      setZoneBookingsByParking(nextByParking);
      setBookingsSyncReady(true);
    }, (error) => {
      console.error("Bookings sync error:", error);
      setBookingsSyncReady(false);
    });

    return () => unsubscribe();
  }, []);

  const zoneVehicleRows = selectedCameraLive?.id
    ? (zoneBookingsByParking[String(selectedCameraLive.id)] || [])
    : [];

  const filteredZoneVehicleRows = zoneVehicleRows.filter((row) => {
    if (!zoneSearch.trim()) return true;
    return row.plateNumber.includes(normalizeVehicleNumber(zoneSearch));
  });

  const openRaiseModal = async (zone, plateNumber) => {
    const normalizedPlate = normalizeVehicleNumber(plateNumber || "");
    if (!normalizedPlate) {
      setRaiseContext({
        zone,
        plate: "",
        phone: "",
        evidencePreview: zone?.realTimeData?.processedFrame || ""
      });
      setRaiseModalOpen(true);
      return;
    }

    try {
      const contact = await findOwnerContactByVehicle(normalizedPlate);
      setRaiseContext({
        zone,
        plate: normalizedPlate,
        phone: contact?.phone || "",
        evidencePreview: zone?.realTimeData?.processedFrame || ""
      });
    } catch (error) {
      setRaiseContext({
        zone,
        plate: normalizedPlate,
        phone: "",
        evidencePreview: zone?.realTimeData?.processedFrame || ""
      });
    }
    setRaiseModalOpen(true);
  };

  // Calculate stats
  const connectedCameras = Object.values(cameraStatus).filter(s => s.cameraConnected).length;
  const stats = {
    total: allCameras.length,
    online: allCameras.filter(c => c.status === "online").length,
    offline: allCameras.filter(c => c.status === "offline").length,
    parking: parkingAreas.length,
    camerasConnected: connectedCameras
  };

  const parkingStats = {
    totalSlots: parkingAreas.reduce((sum, a) => sum + (a.totalSlots || 0), 0),
    available: parkingAreas.reduce((sum, a) => sum + (a.availableSlots || 0), 0),
    occupied: parkingAreas.reduce((sum, a) => sum + ((a.totalSlots || 0) - (a.availableSlots || 0)), 0),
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
      {/* Violation Alert Banner */}
      <ViolationAlertBanner 
        violation={violationAlert} 
        onClose={() => setViolationAlert(null)} 
      />
      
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

      {/* Tab Navigation */}
      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        <div className="flex items-center justify-between p-4 border-b">
          <div className="flex items-center gap-3">
            <ParkingCircle className="w-6 h-6 text-purple-600" />
            <div>
              <h2 className="text-lg font-bold text-gray-800">Parking Area Live</h2>
              <p className="text-xs text-gray-500">Showing {stats.parking} parking area{stats.parking !== 1 ? 's' : ''}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* WebSocket Connection Status */}
            <span className={`text-sm flex items-center gap-1 px-2 py-1 rounded ${
              wsConnected ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
            }`}>
              {wsConnected ? (
                <>
                  <Wifi className="w-4 h-4" />
                  Server Connected
                </>
              ) : (
                <>
                  <WifiOff className="w-4 h-4" />
                  Server Offline
                </>
              )}
            </span>
            
            <span className="text-sm text-gray-500 flex items-center gap-1">
              <Cpu className="w-4 h-4 text-green-500" />
              AI Detection
            </span>
            {activeTab === "cameras" && (
              <button
                onClick={() => setViewMode(viewMode === "grid" ? "list" : "grid")}
                className="p-2 rounded-lg bg-gray-100 hover:bg-gray-200 transition"
              >
                <Maximize2 className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>

        {/* Tabs */}
        <div className="flex border-b bg-gray-50">
          <button
            onClick={() => setActiveTab("cameras")}
            className={`flex-1 px-6 py-3 font-medium transition flex items-center justify-center gap-2 ${
              activeTab === "cameras"
                ? "bg-white text-blue-600 border-b-2 border-blue-600"
                : "text-gray-600 hover:text-gray-800"
            }`}
          >
            <Video className="w-4 h-4" />
            Parking Cameras
            <span className="text-xs bg-red-500 text-white px-2 py-0.5 rounded-full animate-pulse">LIVE</span>
          </button>
          <button
            onClick={() => setActiveTab("slots")}
            className={`flex-1 px-6 py-3 font-medium transition flex items-center justify-center gap-2 ${
              activeTab === "slots"
                ? "bg-white text-blue-600 border-b-2 border-blue-600"
                : "text-gray-600 hover:text-gray-800"
            }`}
          >
            <ParkingCircle className="w-4 h-4" />
            Camera Slots
          </button>
        </div>
      </div>

      {/* Tab Content */}
      {activeTab === "cameras" ? (
        /* PARKING CAMERAS TAB - FULL Live Video Only */
        <div>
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
                {/* FULL Live Video Feed */}
                <div className={`relative ${viewMode === "grid" ? "h-64" : "h-96"} bg-gray-900`}>
                  {/* Priority: processedFrame > MJPEG stream > waiting */}
                  {camera.realTimeData?.processedFrame ? (
                    <img 
                      src={camera.realTimeData.processedFrame}
                      alt="Live AI Detection Feed"
                      className="w-full h-full object-cover"
                    />
                  ) : camera.cameraConnected ? (
                    /* MJPEG Stream from Webcam Server (port 8001) */
                    <img 
                      src={`${WEBCAM_SERVER_URL}/stream/${camera.id}`}
                      alt="Live Camera Stream"
                      className="w-full h-full object-cover"
                      onError={(e) => {
                        e.target.onerror = null;
                        e.target.style.display = 'none';
                      }}
                    />
                  ) : (
                    /* Waiting for Camera Connection - Show connect button */
                    <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-gray-800 via-gray-900 to-black">
                      <Video className="w-16 h-16 text-gray-600 mb-4 animate-pulse" />
                      <p className="text-white text-lg font-medium mb-2">{camera.name || camera.address}</p>
                      <p className="text-orange-400 text-sm animate-pulse mb-4">⏳ Waiting for camera...</p>
                      
                      {/* Connect Mobile Button */}
                      <a 
                        href={`${WEBCAM_SERVER_URL}/webcam`}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="px-4 py-2 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg 
                          text-sm font-medium hover:from-blue-700 hover:to-purple-700 transition flex items-center gap-2"
                      >
                        <Smartphone className="w-4 h-4" />
                        Connect Camera
                      </a>
                    </div>
                  )}

                  {/* LIVE Badge */}
                  {(camera.cameraConnected || camera.realTimeData?.processedFrame) && (
                    <div className="absolute top-3 left-3 bg-red-600 px-3 py-1.5 rounded-lg flex items-center gap-2 animate-pulse shadow-lg">
                      <div className="w-2.5 h-2.5 bg-white rounded-full" />
                      <span className="text-sm text-white font-bold">LIVE</span>
                    </div>
                  )}

                  {/* Detection Count */}
                  {camera.realTimeData?.vehicleCount > 0 && (
                    <div className="absolute top-3 right-14 bg-green-600 px-2 py-1 rounded-lg flex items-center gap-1 shadow-lg">
                      <Car className="w-4 h-4 text-white" />
                      <span className="text-sm text-white font-bold">{camera.realTimeData.vehicleCount}</span>
                    </div>
                  )}

                  {/* Expand button */}
                  <button 
                    className="absolute top-3 right-3 p-2 bg-black/60 rounded-lg opacity-0 group-hover:opacity-100 transition z-10"
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedCamera(camera);
                    }}
                  >
                    <Maximize2 className="w-5 h-5 text-white" />
                  </button>

                  {/* Camera Name Overlay */}
                  <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent p-4">
                    <h3 className="text-white font-semibold text-lg">{camera.name || camera.address}</h3>
                    {camera.location && (
                      <p className="text-gray-300 text-sm flex items-center gap-1">
                        <MapPin className="w-3 h-3" />
                        {camera.location.lat?.toFixed(4)}, {camera.location.lng?.toFixed(4)}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Empty State for Cameras Tab */}
          {filteredCameras.length === 0 && (
            <div className="text-center py-12 bg-white rounded-xl border">
              <Video className="w-16 h-16 text-gray-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-700">No parking cameras found</h3>
              <p className="text-gray-500 mt-1">
                Add parking areas in the Parking section to see live camera feeds
              </p>
            </div>
          )}
        </div>
      ) : (
        /* CAMERA SLOTS TAB - Previous Slot Grid with Canvas Drawing */
        <div>
          {/* Slots Grid */}
          <div className="grid gap-4 grid-cols-1 md:grid-cols-2 lg:grid-cols-3">
            {filteredCameras.map((camera) => (
              <div
                key={camera.id}
                className="bg-white rounded-xl shadow-sm border overflow-hidden hover:shadow-lg transition"
              >
                {/* Previous Slot Visualization with Canvas */}
                <div className="relative h-64 bg-gray-900">
                  <LiveCameraFeed 
                    camera={camera} 
                    parkingData={camera.parkingData}
                    isLarge={false} 
                  />
                </div>

                {/* Slot Info */}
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
                  </div>

                  <div className="flex items-center justify-between mt-3">
                    <span className="flex items-center gap-2 text-sm text-blue-600 bg-blue-50 px-2 py-1 rounded font-medium">
                      <ParkingCircle className="w-4 h-4" />
                      {camera.parkingData.totalSlots} Total Slots
                    </span>

                    <div className={`px-2 py-1 rounded-full text-xs font-bold ${
                      (camera.parkingData.occupied / camera.parkingData.totalSlots) > 0.8 
                        ? 'bg-red-100 text-red-600' 
                        : (camera.parkingData.occupied / camera.parkingData.totalSlots) > 0.5
                          ? 'bg-yellow-100 text-yellow-600'
                          : 'bg-green-100 text-green-600'
                    }`}>
                      {Math.round((camera.parkingData.occupied / camera.parkingData.totalSlots) * 100)}% Full
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Empty State for Slots Tab */}
          {filteredCameras.length === 0 && (
            <div className="text-center py-12 bg-white rounded-xl border">
              <ParkingCircle className="w-16 h-16 text-gray-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-700">No parking slots found</h3>
              <p className="text-gray-500 mt-1">
                Add parking areas in the Parking section to see slot visualizations
              </p>
            </div>
          )}
        </div>
      )}

      {/* Camera Detail Modal - FULL SCREEN LIVE VIDEO ONLY */}
      {selectedCameraLive && (
        <div className="fixed inset-0 bg-black z-50">
          {/* Close Button */}
          <button
            onClick={() => setSelectedCamera(null)}
            className="absolute top-4 right-4 z-30 p-3 bg-black/60 hover:bg-black/80 rounded-full transition"
          >
            <X className="w-6 h-6 text-white" />
          </button>

          <div className="h-full w-full flex flex-col lg:flex-row">
            {/* Left: Live Camera View */}
            <div className="relative flex-1 min-h-[62vh] bg-black border-r border-white/10">
              <div className="absolute top-4 left-4 z-20 bg-black/60 backdrop-blur-sm px-4 py-2 rounded-lg border border-white/10">
                <h2 className="text-white font-bold text-lg">{selectedCameraLive.name || selectedCameraLive.address}</h2>
                {selectedCameraLive.location && (
                  <p className="text-gray-300 text-sm flex items-center gap-1">
                    <MapPin className="w-3 h-3" />
                    {selectedCameraLive.location.lat?.toFixed(4)}, {selectedCameraLive.location.lng?.toFixed(4)}
                  </p>
                )}
              </div>

              {(selectedCameraLive.cameraConnected || selectedCameraLive.realTimeData?.processedFrame) && (
                <div className="absolute top-4 left-1/2 -translate-x-1/2 z-20 bg-red-600 px-4 py-2 rounded-lg flex items-center gap-2 animate-pulse">
                  <div className="w-3 h-3 bg-white rounded-full" />
                  <span className="text-white font-bold">LIVE</span>
                </div>
              )}

              {selectedCameraLive.realTimeData?.processedFrame ? (
                <img
                  src={selectedCameraLive.realTimeData.processedFrame}
                  alt="Live AI Detection Feed"
                  className="w-full h-full object-contain"
                />
              ) : selectedCameraLive.cameraConnected ? (
                <img
                  src={`${WEBCAM_SERVER_URL}/stream/${selectedCameraLive.id}`}
                  alt="Live Camera Stream"
                  className="w-full h-full object-contain"
                />
              ) : (
                <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-gray-900 via-black to-gray-900">
                  <Video className="w-24 h-24 text-gray-600 mb-6 animate-pulse" />
                  <p className="text-white text-2xl font-medium mb-3">{selectedCameraLive.name || selectedCameraLive.address}</p>
                  <p className="text-orange-400 text-lg animate-pulse">⏳ Waiting for camera feed...</p>
                  <p className="text-gray-500 mt-4">Connect your mobile camera to start live streaming</p>
                  <a
                    href={`${WEBCAM_SERVER_URL}/webcam`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-8 px-6 py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg text-lg font-medium hover:from-blue-700 hover:to-purple-700 transition flex items-center gap-3"
                  >
                    <Smartphone className="w-6 h-6" />
                    Connect Mobile Camera
                  </a>
                </div>
              )}
            </div>

            {/* Right: Compact Realtime Zone Vehicles */}
            <aside className="w-full lg:w-[390px] xl:w-[420px] bg-gradient-to-b from-[#0a1628] via-[#0d1d35] to-[#0a1628] border-l border-white/10 p-4 flex flex-col">
              <div className="bg-white/5 border border-white/10 rounded-xl p-3 mb-3">
                <h4 className="text-white font-bold text-base">Current Booked Vehicles</h4>
                <p className="text-[11px] text-blue-100 mt-0.5">Live zone-wise booking list from Firestore</p>
                <div className="grid grid-cols-2 gap-2 mt-3">
                  <div className="bg-white/10 rounded-lg p-2 text-center">
                    <p className="text-[11px] text-gray-300">Available</p>
                    <p className="text-xl font-bold text-green-400">{selectedCameraLive.realTimeData?.available || selectedCameraLive.parkingData?.available || 0}</p>
                  </div>
                  <div className="bg-white/10 rounded-lg p-2 text-center">
                    <p className="text-[11px] text-gray-300">Detected</p>
                    <p className="text-xl font-bold text-purple-400">{selectedCameraLive.realTimeData?.vehicleCount || 0}</p>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 mb-3">
                <input
                  value={zoneSearch}
                  onChange={(e) => setZoneSearch(e.target.value)}
                  className="h-9 px-3 rounded-lg bg-white text-sm text-gray-800 outline-none flex-1"
                  placeholder="Search plate..."
                />
                <button
                  onClick={() => openRaiseModal(selectedCameraLive, zoneSearch.trim() ? zoneSearch : "")}
                  className="h-9 px-3 rounded-lg bg-red-600 text-white text-xs font-semibold hover:bg-red-700 whitespace-nowrap"
                >
                  Raise Unbooked
                </button>
              </div>

              <div className="bg-black/30 border border-white/10 rounded-xl p-2 flex-1 overflow-y-auto space-y-2 min-h-0">
                {filteredZoneVehicleRows.length === 0 && (
                  <p className="text-xs text-gray-300 py-3 text-center">No active booked vehicles found for this zone.</p>
                )}
                {filteredZoneVehicleRows.map((row, idx) => (
                  <div key={`${row.plateNumber}-${idx}`} className="bg-white/10 rounded-lg px-3 py-2.5 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-bold text-white truncate">{row.plateNumber}</p>
                      <p className="text-[11px] text-gray-300 truncate">{row.vehicleType}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <VehicleStatusBadge status={row.status} />
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-3 text-[11px] text-gray-300 flex items-center justify-between px-1">
                <span>{bookingsSyncReady ? "Firestore booking sync active" : "Firestore booking sync reconnecting..."}</span>
                <span>{filteredZoneVehicleRows.length} listed</span>
              </div>
            </aside>
          </div>
        </div>
      )}

      <RaiseViolationModal
        open={raiseModalOpen}
        onClose={() => setRaiseModalOpen(false)}
        zone={raiseContext.zone}
        parkingAreas={parkingAreas}
        plate={raiseContext.plate}
        ownerPhone={raiseContext.phone}
        evidencePreview={raiseContext.evidencePreview}
        onCreated={() => {
          setZoneSearch("");
        }}
        bookedPlates={zoneVehicleRows.map((row) => row.plateNumber)}
      />
    </div>
  );
}
