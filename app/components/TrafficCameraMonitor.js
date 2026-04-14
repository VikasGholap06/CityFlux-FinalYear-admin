"use client";

import { useState, useEffect, useRef } from "react";
import { collection, onSnapshot, addDoc, deleteDoc, doc, updateDoc, setDoc, GeoPoint, serverTimestamp } from "firebase/firestore";
import { db } from "../../services/firebase";
import { 
  Camera, 
  Video, 
  RefreshCw,
  X,
  Car,
  MapPin,
  Activity,
  Maximize2,
  CheckCircle,
  Plus,
  Trash2,
  Edit,
  Wifi,
  WifiOff,
  Smartphone,
  Navigation,
  Map
} from "lucide-react";
import { usePersistentState } from "./usePersistentState";

// Python Server URL
// Main backend API server (FastAPI) - runs on port 8000
const CAMERA_SERVER_URL = process.env.NEXT_PUBLIC_CAMERA_SERVER || "http://localhost:8000";

// Webcam/ANPR server (webcam_server.py) - runs on port 8001
const WEBCAM_SERVER_URL = process.env.NEXT_PUBLIC_WEBCAM_SERVER || "http://localhost:8001";
const TRAFFIC_CAMERA_STALE_MS = 15000;
const TRAFFIC_FIRESTORE_SYNC_MS = 1000;

function toIsoString(value) {
  if (!value) return null;
  if (typeof value === "string") return value;
  if (value?.toDate) return value.toDate().toISOString();
  if (value?.seconds) return new Date(value.seconds * 1000).toISOString();
  if (value instanceof Date) return value.toISOString();
  return null;
}

function toTrafficCount(source = {}) {
  const rawValue = source.countedVehicles
    ?? source.counted_vehicles
    ?? source.counted
    ?? source.vehicleCount
    ?? source.vehicle_count
    ?? source.detected
    ?? 0;

  const parsed = Number(rawValue);
  return Number.isFinite(parsed) ? parsed : 0;
}

function isStatusFresh(status) {
  if (!status?.lastUpdate && !status?.timestamp) return false;
  const ts = new Date(status.lastUpdate || status.timestamp).getTime();
  if (Number.isNaN(ts)) return false;
  return (Date.now() - ts) <= TRAFFIC_CAMERA_STALE_MS;
}

// Simple Map Component using iframe (no external dependencies)
function SimpleMapPicker({ onLocationSelect, selectedLat, selectedLng }) {
  const [lat, setLat] = useState(selectedLat || "19.8762");
  const [lng, setLng] = useState(selectedLng || "75.3433");
  const [searchQuery, setSearchQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchResults, setSearchResults] = useState([]);

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearching(true);
    setSearchResults([]);
    try {
      const response = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(
          searchQuery + ", Maharashtra, India"
        )}&limit=5`
      );
      const data = await response.json();
      if (data.length > 0) {
        setSearchResults(data);
      } else {
        alert("No results found. Try a different search term.");
      }
    } catch (error) {
      console.error("Search error:", error);
      alert("Search failed. Please try again.");
    } finally {
      setSearching(false);
    }
  };

  const handleSelectResult = (result) => {
    const newLat = result.lat;
    const newLng = result.lon;
    setLat(newLat);
    setLng(newLng);
    onLocationSelect(parseFloat(newLat), parseFloat(newLng));
    setSearchResults([]);
    setSearchQuery(result.display_name.split(",")[0]);
  };

  // Update parent when lat/lng changes manually
  useEffect(() => {
    if (lat && lng && !isNaN(parseFloat(lat)) && !isNaN(parseFloat(lng))) {
      const timer = setTimeout(() => {
        onLocationSelect(parseFloat(lat), parseFloat(lng));
      }, 500);
      return () => clearTimeout(timer);
    }
  }, [lat, lng, onLocationSelect]);

  return (
    <div className="space-y-3">
      {/* Search */}
      <div className="space-y-2">
        <div className="flex gap-2">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            placeholder="Search place (e.g., Kranti Chowk, Station Road)"
            className="flex-1 px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="button"
            onClick={handleSearch}
            disabled={searching}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 disabled:opacity-50 whitespace-nowrap"
          >
            {searching ? "Searching..." : "Search"}
          </button>
        </div>

        {/* Search Results */}
        {searchResults.length > 0 && (
          <div className="border rounded-lg max-h-40 overflow-y-auto bg-white">
            {searchResults.map((result, index) => (
              <button
                key={index}
                type="button"
                onClick={() => handleSelectResult(result)}
                className="w-full px-3 py-2 text-left hover:bg-blue-50 border-b last:border-0 text-sm"
              >
                <p className="font-medium text-gray-800">{result.display_name.split(",")[0]}</p>
                <p className="text-xs text-gray-500">{result.display_name.split(",").slice(1, 3).join(", ")}</p>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Current Location Display */}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
        <div className="flex items-center gap-2 mb-2">
          <MapPin className="w-4 h-4 text-blue-600" />
          <span className="text-sm font-medium text-blue-800">Current Selection</span>
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div>
            <span className="text-gray-600">Latitude:</span>
            <p className="font-mono font-semibold text-gray-800">{parseFloat(lat).toFixed(6)}</p>
          </div>
          <div>
            <span className="text-gray-600">Longitude:</span>
            <p className="font-mono font-semibold text-gray-800">{parseFloat(lng).toFixed(6)}</p>
          </div>
        </div>
      </div>

      {/* Map iframe */}
      <div className="border rounded-lg overflow-hidden">
        <iframe
          src={`https://www.openstreetmap.org/export/embed.html?bbox=${parseFloat(lng)-0.01}%2C${parseFloat(lat)-0.01}%2C${parseFloat(lng)+0.01}%2C${parseFloat(lat)+0.01}&layer=mapnik&marker=${lat}%2C${lng}`}
          width="100%"
          height="250"
          style={{ border: 0 }}
          title="Location Map"
        />
        <a
          href={`https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=15/${lat}/${lng}`}
          target="_blank"
          rel="noopener noreferrer"
          className="block w-full bg-gray-50 text-center py-2 text-xs text-blue-600 hover:bg-gray-100"
        >
          View Larger Map →
        </a>
      </div>

      {/* Manual coordinates */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-medium text-gray-700 mb-1">Latitude</label>
          <input
            type="number"
            step="0.000001"
            value={lat}
            onChange={(e) => setLat(e.target.value)}
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-700 mb-1">Longitude</label>
          <input
            type="number"
            step="0.000001"
            value={lng}
            onChange={(e) => setLng(e.target.value)}
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500"
          />
        </div>
      </div>

      <p className="text-xs text-gray-500 text-center">
        💡 Search for a place or manually enter coordinates above
      </p>
    </div>
  );
}

// Add Traffic Camera Modal with Map Selection
function AddTrafficCameraModal({ isOpen, onClose, onSave, editCamera = null }) {
  const [formData, setFormData] = useState({
    name: "",
    location: "",
    latitude: "",
    longitude: "",
    description: ""
  });
  const [saving, setSaving] = useState(false);
  const [showMap, setShowMap] = useState(false);

  useEffect(() => {
    if (editCamera) {
      setFormData({
        name: editCamera.name || "",
        location: editCamera.location || "",
        latitude: editCamera.coordinates?.lat?.toString() || "",
        longitude: editCamera.coordinates?.lng?.toString() || "",
        description: editCamera.description || ""
      });
    } else {
      setFormData({
        name: "",
        location: "",
        latitude: "",
        longitude: "",
        description: ""
      });
    }
    setShowMap(false);
  }, [editCamera, isOpen]);

  const handleLocationSelect = (lat, lng) => {
    setFormData(prev => ({
      ...prev,
      latitude: lat.toString(),
      longitude: lng.toString()
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.name || !formData.location) return;
    
    setSaving(true);
    try {
      const cameraData = {
        name: formData.name,
        location: formData.location,
        coordinates: formData.latitude && formData.longitude 
          ? new GeoPoint(parseFloat(formData.latitude), parseFloat(formData.longitude))
          : null,
        description: formData.description,
        status: "online",
        createdAt: new Date()
      };
      
      console.log("Saving camera:", cameraData);
      console.log("Coordinates:", {
        lat: formData.latitude,
        lng: formData.longitude,
        geopoint: cameraData.coordinates
      });
      
      await onSave(cameraData);
      onClose();
    } catch (error) {
      console.error("Error saving camera:", error);
      alert("Failed to save camera: " + error.message);
    } finally {
      setSaving(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4 overflow-y-auto">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-2xl my-4">
        <div className="p-5 border-b">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-gray-800">
              {editCamera ? "Edit Traffic Camera" : "Add Traffic Camera"}
            </h2>
            <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Camera Name *
              </label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({...formData, name: e.target.value})}
                placeholder="e.g., Junction Camera 1"
                className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Location/Address *
              </label>
              <input
                type="text"
                value={formData.location}
                onChange={(e) => setFormData({...formData, location: e.target.value})}
                placeholder="e.g., Main Road Junction"
                className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                required
              />
            </div>
          </div>

          {/* Map Selection Section */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="block text-sm font-medium text-gray-700">
                Select Location on Map
              </label>
              <button
                type="button"
                onClick={() => setShowMap(!showMap)}
                className={`px-3 py-1.5 text-sm rounded-lg flex items-center gap-2 transition ${
                  showMap 
                    ? 'bg-blue-100 text-blue-700' 
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                <Map className="w-4 h-4" />
                {showMap ? 'Hide Map' : 'Show Map'}
              </button>
            </div>

            {showMap && (
              <SimpleMapPicker 
                onLocationSelect={handleLocationSelect}
                selectedLat={formData.latitude}
                selectedLng={formData.longitude}
              />
            )}

            {/* Selected Coordinates Display */}
            {formData.latitude && formData.longitude && !showMap && (
              <div className="p-3 bg-green-50 border border-green-200 rounded-lg">
                <div className="flex items-center gap-2 text-green-700">
                  <MapPin className="w-4 h-4" />
                  <span className="text-sm font-medium">Location Selected</span>
                </div>
                <div className="flex gap-4 mt-1 text-sm text-green-600">
                  <span>Lat: <strong>{parseFloat(formData.latitude).toFixed(6)}</strong></span>
                  <span>Lng: <strong>{parseFloat(formData.longitude).toFixed(6)}</strong></span>
                </div>
              </div>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Description (Optional)
            </label>
            <textarea
              value={formData.description}
              onChange={(e) => setFormData({...formData, description: e.target.value})}
              placeholder="Optional description..."
              rows={2}
              className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>

          <div className="flex gap-3 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 px-4 py-2.5 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving || !formData.name || !formData.location}
              className="flex-1 px-4 py-2.5 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg 
                hover:from-blue-700 hover:to-purple-700 disabled:opacity-50 flex items-center justify-center gap-2 font-medium"
            >
              {saving ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <Plus className="w-4 h-4" />
                  {editCamera ? "Update Camera" : "Add Camera"}
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function TrafficCameraMonitor() {
  const [trafficCameras, setTrafficCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCamera, setSelectedCamera] = usePersistentState("traffic-cctv.selectedCamera", null);
  const [showAddModal, setShowAddModal] = usePersistentState("traffic-cctv.showAddModal", false);
  const [editCamera, setEditCamera] = usePersistentState("traffic-cctv.editCamera", null);
  const [wsConnected, setWsConnected] = useState(false);
  const [cameraStatus, setCameraStatus] = useState({});
  const wsRef = useRef(null);
  const lastPersistRef = useRef({});
  const persistInFlightRef = useRef({});

  const persistTrafficCount = async (cameraId, updateData) => {
    if (!cameraId) return;

    const countedVehicles = toTrafficCount(updateData);
    const now = Date.now();
    const previous = lastPersistRef.current[cameraId] || { at: 0, count: null };
    const countChanged = previous.count !== countedVehicles;
    const staleEnough = (now - previous.at) >= TRAFFIC_FIRESTORE_SYNC_MS;

    if (!countChanged && !staleEnough) {
      return;
    }

    if (persistInFlightRef.current[cameraId]) {
      return;
    }

    persistInFlightRef.current[cameraId] = true;

    try {
      await setDoc(doc(db, "traffic-cameras", cameraId), {
        vehicleCount: countedVehicles,
        countedVehicles,
        counted: countedVehicles,
        detected: Number(updateData.detected ?? updateData.vehicle_count ?? countedVehicles) || countedVehicles,
        vehicleCounts: updateData.vehicle_counts || {},
        cameraSource: updateData.cameraSource || "USB_WEBCAM",
        lastUpdated: serverTimestamp(),
      }, { merge: true });

      lastPersistRef.current[cameraId] = {
        at: now,
        count: countedVehicles,
      };
    } catch (error) {
      console.error("Traffic Firestore sync error:", error);
    } finally {
      persistInFlightRef.current[cameraId] = false;
    }
  };

  // Safety timeout - stop loading after 5 seconds max
  useEffect(() => {
    const timeout = setTimeout(() => {
      setLoading(false);
    }, 5000);
    return () => clearTimeout(timeout);
  }, []);

  // Connect to Webcam server WebSocket for traffic updates (port 8001)
  useEffect(() => {
    const connectWebSocket = () => {
      try {
        // Use WEBCAM_SERVER_URL for WebSocket (webcam_server.py on port 8001)
        const wsUrl = WEBCAM_SERVER_URL.replace('http', 'ws').replace('https', 'wss') + '/ws/webcam-dashboard';
        console.log('🔌 Connecting to Traffic WebSocket:', wsUrl);
        const ws = new WebSocket(wsUrl);
        
        ws.onopen = () => {
          console.log('✅ Connected to Webcam Traffic Server');
          setWsConnected(true);
        };
        
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            if (data.type === 'traffic_update') {
              const updateData = data.data || data;
              const updateTargetId = updateData.target_id || data.target_id || data.camera_id;
              console.log('🚗 Traffic camera update:', updateTargetId);
              
              const countedVehicles = toTrafficCount(updateData);

              setCameraStatus(prev => ({
                ...prev,
                [updateTargetId]: {
                  ...(prev[updateTargetId] || {}),
                  cameraConnected: true,
                  lastUpdate: new Date().toISOString(),
                  vehicleCount: countedVehicles,
                  countedVehicles,
                  detected: Number(updateData.detected ?? updateData.vehicle_count ?? 0) || 0,
                  vehicleCounts: updateData.vehicle_counts || prev[updateTargetId]?.vehicleCounts || {},
                  cameraSource: updateData.cameraSource || "USB_WEBCAM",
                  processedFrame: updateData.processed_frame || null,
                  timestamp: updateData.timestamp
                }
              }));

              persistTrafficCount(updateTargetId, updateData);
            }
          } catch (e) {
            console.error('WS message parse error:', e);
          }
        };
        
        ws.onclose = () => {
          console.log('🔌 Traffic WebSocket disconnected, reconnecting...');
          setWsConnected(false);
          setTimeout(connectWebSocket, 3000);
        };
        
        ws.onerror = () => {
          console.log('⚠️ Traffic WebSocket error');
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

  // Listen to Firebase traffic-cameras collection
  useEffect(() => {
    try {
      const unsubscribe = onSnapshot(
        collection(db, "traffic-cameras"), 
        (snapshot) => {
          const data = snapshot.docs.map(doc => {
            const docData = doc.data();
            const countedVehicles = toTrafficCount(docData);
            const lastUpdated = toIsoString(docData.lastUpdated);
            
            let coords = null;
            if (docData.coordinates) {
              if (docData.coordinates.latitude !== undefined) {
                coords = { lat: docData.coordinates.latitude, lng: docData.coordinates.longitude };
              }
            }

            return {
              id: doc.id,
              name: docData.name,
              location: docData.location,
              coordinates: coords,
              description: docData.description || "",
              status: docData.status || "online",
              createdAt: docData.createdAt,
              firebaseRealtimeData: {
                cameraConnected: !!lastUpdated,
                lastUpdate: lastUpdated,
                timestamp: lastUpdated,
                vehicleCount: countedVehicles,
                countedVehicles,
                detected: Number(docData.detected ?? docData.vehicleCount ?? 0) || 0,
                vehicleCounts: docData.vehicleCounts || {},
                cameraSource: docData.cameraSource || null
              }
            };
          });
          
          setTrafficCameras(data);
          setCameraStatus(prev => {
            const next = { ...prev };

            data.forEach((camera) => {
              next[camera.id] = {
                ...(prev[camera.id] || {}),
                ...(camera.firebaseRealtimeData || {}),
                processedFrame: prev[camera.id]?.processedFrame || null,
                cameraConnected: isStatusFresh(camera.firebaseRealtimeData)
                  || prev[camera.id]?.cameraConnected
                  || false,
              };
            });

            return next;
          });
          setLoading(false);
        },
        (error) => {
          console.error("Firebase error:", error);
          setLoading(false); // Stop loading even on error
        }
      );

      return () => unsubscribe();
    } catch (error) {
      console.error("Firebase connection error:", error);
      const failTimer = setTimeout(() => setLoading(false), 0);
      return () => clearTimeout(failTimer);
    }
  }, []);

  // Add new traffic camera
  const handleAddCamera = async (cameraData) => {
    if (editCamera) {
      await updateDoc(doc(db, "traffic-cameras", editCamera.id), cameraData);
      setEditCamera(null);
    } else {
      await addDoc(collection(db, "traffic-cameras"), cameraData);
    }
  };

  // Delete traffic camera
  const handleDeleteCamera = async (cameraId) => {
    if (confirm("Are you sure you want to delete this camera?")) {
      await deleteDoc(doc(db, "traffic-cameras", cameraId));
    }
  };

  // Get cameras with real-time status
  const camerasWithStatus = trafficCameras.map(camera => ({
    ...camera,
    cameraConnected: isStatusFresh(cameraStatus[camera.id]),
    realTimeData: cameraStatus[camera.id] || null
  }));

  const connectedCount = Object.values(cameraStatus).filter(isStatusFresh).length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <RefreshCw className="w-10 h-10 animate-spin text-blue-500 mx-auto mb-3" />
          <p className="text-gray-500">Loading traffic cameras...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
              <Camera className="w-5 h-5 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-800">{trafficCameras.length}</p>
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
              <p className="text-2xl font-bold text-green-600">{connectedCount}</p>
              <p className="text-xs text-gray-500">Connected</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-orange-100 rounded-lg flex items-center justify-center">
              <Activity className="w-5 h-5 text-orange-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-orange-600">
                {Object.values(cameraStatus).reduce((sum, s) => sum + (s.vehicleCount || 0), 0)}
              </p>
              <p className="text-xs text-gray-500">Vehicles Detected</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-sm border">
          <div className="flex items-center gap-3">
            <div className={`w-10 h-10 ${wsConnected ? 'bg-green-100' : 'bg-red-100'} rounded-lg flex items-center justify-center`}>
              {wsConnected ? <Wifi className="w-5 h-5 text-green-600" /> : <WifiOff className="w-5 h-5 text-red-600" />}
            </div>
            <div>
              <p className={`text-sm font-bold ${wsConnected ? 'text-green-600' : 'text-red-600'}`}>
                {wsConnected ? 'Connected' : 'Offline'}
              </p>
              <p className="text-xs text-gray-500">Server Status</p>
            </div>
          </div>
        </div>
      </div>

      {/* Header with Add Button */}
      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        <div className="flex items-center justify-between p-4 border-b">
          <div className="flex items-center gap-3">
            <Navigation className="w-6 h-6 text-orange-600" />
            <div>
              <h2 className="text-lg font-bold text-gray-800">Traffic Cameras</h2>
              <p className="text-xs text-gray-500">Monitor traffic flow with live camera feeds</p>
            </div>
          </div>

          <button
            onClick={() => {
              setEditCamera(null);
              setShowAddModal(true);
            }}
            className="px-4 py-2 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg 
              font-medium hover:from-blue-700 hover:to-purple-700 transition flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            Add Camera
          </button>
        </div>

        {/* Camera Grid */}
        <div className="p-4">
          {camerasWithStatus.length === 0 ? (
            <div className="text-center py-12">
              <Camera className="w-16 h-16 text-gray-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-700">No traffic cameras added</h3>
              <p className="text-gray-500 mt-1 mb-4">
                Add traffic cameras to monitor live traffic feeds
              </p>
              <button
                onClick={() => setShowAddModal(true)}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 inline-flex items-center gap-2"
              >
                <Plus className="w-4 h-4" />
                Add First Camera
              </button>
            </div>
          ) : (
            <div className="grid gap-4 grid-cols-1 md:grid-cols-2 lg:grid-cols-3">
              {camerasWithStatus.map((camera) => (
                <div
                  key={camera.id}
                  className="bg-white rounded-xl shadow-sm border overflow-hidden hover:shadow-lg transition group"
                >
                  {/* Camera Feed */}
                  <div className="relative h-48 bg-gray-900 cursor-pointer" onClick={() => setSelectedCamera(camera)}>
                    {camera.realTimeData?.processedFrame ? (
                      <img 
                        src={camera.realTimeData.processedFrame}
                        alt="Live Traffic Feed"
                        className="w-full h-full object-cover"
                      />
                    ) : camera.cameraConnected ? (
                      <img 
                        src={`${WEBCAM_SERVER_URL}/traffic-stream/${camera.id}`}
                        alt="Live Camera Stream"
                        className="w-full h-full object-cover"
                        onError={(e) => {
                          e.target.onerror = null;
                          e.target.style.display = 'none';
                        }}
                      />
                    ) : (
                      <div className="w-full h-full flex flex-col items-center justify-center">
                        <Video className="w-12 h-12 text-gray-600 mb-3 animate-pulse" />
                        <p className="text-white text-sm font-medium">{camera.name}</p>
                        <p className="text-orange-400 text-xs animate-pulse mt-1">⏳ Waiting for camera...</p>
                      </div>
                    )}

                    {/* LIVE Badge */}
                    {camera.cameraConnected && (
                      <div className="absolute top-2 left-2 bg-red-600 px-2 py-1 rounded-md flex items-center gap-1 animate-pulse">
                        <div className="w-2 h-2 bg-white rounded-full" />
                        <span className="text-xs text-white font-bold">LIVE</span>
                      </div>
                    )}

                    {/* Vehicle Count */}
                    {camera.realTimeData?.vehicleCount > 0 && (
                      <div className="absolute top-2 right-2 bg-green-600 px-2 py-1 rounded-md flex items-center gap-1">
                        <Car className="w-3 h-3 text-white" />
                        <span className="text-xs text-white font-bold">{camera.realTimeData.vehicleCount}</span>
                      </div>
                    )}

                    {/* Expand Button */}
                    <button 
                      className="absolute bottom-2 right-2 p-2 bg-black/60 rounded-lg opacity-0 group-hover:opacity-100 transition"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedCamera(camera);
                      }}
                    >
                      <Maximize2 className="w-4 h-4 text-white" />
                    </button>
                  </div>

                  {/* Camera Info */}
                  <div className="p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <h3 className="font-semibold text-gray-800">{camera.name}</h3>
                        <p className="text-xs text-gray-500 flex items-center gap-1 mt-1">
                          <MapPin className="w-3 h-3" />
                          {camera.location}
                        </p>
                        {/* Show coordinates if available */}
                        {camera.coordinates && (
                          <p className="text-xs text-gray-400 mt-1 font-mono">
                            📍 {camera.coordinates.lat.toFixed(4)}, {camera.coordinates.lng.toFixed(4)}
                          </p>
                        )}
                      </div>
                      <div className="flex gap-1">
                        <button
                          onClick={() => {
                            setEditCamera(camera);
                            setShowAddModal(true);
                          }}
                          className="p-2 hover:bg-gray-100 rounded-lg transition"
                        >
                          <Edit className="w-4 h-4 text-gray-500" />
                        </button>
                        <button
                          onClick={() => handleDeleteCamera(camera.id)}
                          className="p-2 hover:bg-red-50 rounded-lg transition"
                        >
                          <Trash2 className="w-4 h-4 text-red-500" />
                        </button>
                      </div>
                    </div>

                    {/* Connect Button */}
                    {!camera.cameraConnected && (
                      <a 
                        href={`${WEBCAM_SERVER_URL}/webcam?mode=traffic&camera_id=${camera.id}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-3 w-full px-3 py-2 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg 
                          text-sm font-medium hover:from-blue-700 hover:to-purple-700 transition flex items-center justify-center gap-2"
                      >
                        <Smartphone className="w-4 h-4" />
                        Connect Camera
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Add/Edit Modal */}
      <AddTrafficCameraModal
        isOpen={showAddModal}
        onClose={() => {
          setShowAddModal(false);
          setEditCamera(null);
        }}
        onSave={handleAddCamera}
        editCamera={editCamera}
      />

      {/* Fullscreen Camera Modal */}
      {selectedCamera && (
        <div className="fixed inset-0 bg-black flex items-center justify-center z-50">
          <button
            onClick={() => setSelectedCamera(null)}
            className="absolute top-4 right-4 z-20 p-3 bg-black/60 hover:bg-black/80 rounded-full transition"
          >
            <X className="w-6 h-6 text-white" />
          </button>

          <div className="absolute top-4 left-4 z-20 bg-black/60 backdrop-blur-sm px-4 py-2 rounded-lg">
            <h2 className="text-white font-bold text-lg">{selectedCamera.name}</h2>
            <p className="text-gray-300 text-sm flex items-center gap-1">
              <MapPin className="w-3 h-3" />
              {selectedCamera.location}
            </p>
          </div>

          {selectedCamera.cameraConnected && (
            <div className="absolute top-4 left-1/2 -translate-x-1/2 z-20 bg-red-600 px-4 py-2 rounded-lg flex items-center gap-2 animate-pulse">
              <div className="w-3 h-3 bg-white rounded-full" />
              <span className="text-white font-bold">LIVE</span>
            </div>
          )}

          <div className="w-full h-full">
            {selectedCamera.realTimeData?.processedFrame ? (
              <img 
                src={selectedCamera.realTimeData.processedFrame}
                alt="Live Traffic Feed"
                className="w-full h-full object-contain"
              />
            ) : selectedCamera.cameraConnected ? (
              <img 
                src={`${WEBCAM_SERVER_URL}/traffic-stream/${selectedCamera.id}`}
                alt="Live Camera Stream"
                className="w-full h-full object-contain"
              />
            ) : (
              <div className="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-gray-900 via-black to-gray-900">
                <Video className="w-32 h-32 text-gray-600 mb-6 animate-pulse" />
                <p className="text-white text-2xl font-medium mb-3">{selectedCamera.name}</p>
                <p className="text-orange-400 text-lg animate-pulse">⏳ Waiting for camera feed...</p>
                <a 
                  href={`${WEBCAM_SERVER_URL}/webcam?mode=traffic&camera_id=${selectedCamera.id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-8 px-6 py-3 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg 
                    text-lg font-medium hover:from-blue-700 hover:to-purple-700 transition flex items-center gap-3"
                >
                  <Smartphone className="w-6 h-6" />
                  Connect Mobile Camera
                </a>
              </div>
            )}
          </div>

          {selectedCamera.realTimeData?.vehicleCount > 0 && (
            <div className="absolute bottom-4 left-1/2 -translate-x-1/2 z-20 bg-black/80 backdrop-blur-sm px-6 py-3 rounded-lg">
              <div className="flex items-center gap-4 text-white">
                <Car className="w-6 h-6 text-green-400" />
                <span className="text-2xl font-bold">{selectedCamera.realTimeData.vehicleCount}</span>
                <span className="text-gray-300">Vehicles Detected</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
