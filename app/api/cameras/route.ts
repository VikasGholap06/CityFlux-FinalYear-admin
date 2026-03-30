import { NextRequest, NextResponse } from "next/server";
import { initializeApp, getApps, cert } from "firebase/app";
import { getFirestore, collection, getDocs } from "firebase/firestore";

// Firebase client config
const firebaseConfig = {
  apiKey: "AIzaSyBJX0hmi01TiQuSt0ZouAdoq9wFOz8g2mo",
  authDomain: "cityflux-1adab.firebaseapp.com",
  databaseURL: "https://cityflux-1adab-default-rtdb.firebaseio.com",
  projectId: "cityflux-1adab",
  storageBucket: "cityflux-1adab.firebasestorage.app",
  messagingSenderId: "856aborrar7442975",
  appId: "1:856457442975:web:7c71f9f4a2f8ec3c20a3ca",
  measurementId: "G-MV8VMS1D8C"
};

// Initialize Firebase
let app;
if (getApps().length === 0) {
  app = initializeApp(firebaseConfig, 'cameras-api');
} else {
  app = getApps().find(a => a.name === 'cameras-api') || initializeApp(firebaseConfig, 'cameras-api');
}
const db = getFirestore(app);

// Static traffic/surveillance cameras
const staticCameras = [
  {
    id: "CAM001",
    name: "Station Road Junction",
    location: { lat: 19.8762, lng: 75.3433 },
    type: "traffic",
    status: "online",
    streamUrl: "/api/cameras/stream/CAM001",
    parkingEnabled: false,
  },
  {
    id: "CAM002",
    name: "Kranti Chowk",
    location: { lat: 19.8755, lng: 75.3512 },
    type: "traffic",
    status: "online",
    streamUrl: "/api/cameras/stream/CAM002",
    parkingEnabled: false,
  },
  {
    id: "CAM003",
    name: "Cidco Bus Stand",
    location: { lat: 19.8823, lng: 75.3421 },
    type: "surveillance",
    status: "online",
    streamUrl: "/api/cameras/stream/CAM003",
    parkingEnabled: false,
  },
  {
    id: "CAM004",
    name: "Mondha Market",
    location: { lat: 19.8645, lng: 75.3389 },
    type: "surveillance",
    status: "online",
    streamUrl: "/api/cameras/stream/CAM004",
    parkingEnabled: false,
  },
  {
    id: "CAM005",
    name: "Airport Road",
    location: { lat: 19.8534, lng: 75.3912 },
    type: "traffic",
    status: "online",
    streamUrl: "/api/cameras/stream/CAM005",
    parkingEnabled: false,
  },
];

// Fetch parking areas from Firebase and convert to camera format
async function getParkingCamerasFromFirebase() {
  try {
    const parkingCollection = collection(db, "parking");
    const snapshot = await getDocs(parkingCollection);
    
    return snapshot.docs.map((doc, index) => {
      const data = doc.data();
      const occupied = data.totalSlots - data.availableSlots;
      
      // Handle both GeoPoint and array formats for location
      let lat = 19.8762 + (index * 0.005);
      let lng = 75.3433 + (index * 0.005);
      
      if (data.location) {
        if (data.location.latitude !== undefined && data.location.longitude !== undefined) {
          // GeoPoint format
          lat = data.location.latitude;
          lng = data.location.longitude;
        } else if (Array.isArray(data.location) && data.location.length === 2) {
          // Array format
          lat = data.location[0];
          lng = data.location[1];
        }
      }
      
      return {
        id: `PARK_${doc.id}`,
        name: `${data.address} Parking`,
        location: { lat, lng },
        type: "parking",
        status: "online",
        streamUrl: `/api/cameras/stream/PARK_${doc.id}`,
        parkingEnabled: true,
        isLegal: data.isLegal,
        parkingData: {
          totalSlots: data.totalSlots || 0,
          occupied: occupied,
          available: data.availableSlots || 0,
          lastUpdated: data.createdAt || new Date().toISOString(),
          address: data.address,
        },
        firestoreId: doc.id,
      };
    });
  } catch (error) {
    console.error("Error fetching parking from Firebase:", error);
    return [];
  }
}

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const type = searchParams.get("type");
  const status = searchParams.get("status");

  // Get parking cameras from Firebase
  const parkingCameras = await getParkingCamerasFromFirebase();
  
  // Combine static cameras with Firebase parking cameras
  const allCameras = [...staticCameras, ...parkingCameras];

  let filteredCameras = [...allCameras];

  if (type && type !== "all") {
    filteredCameras = filteredCameras.filter((cam) => cam.type === type);
  }

  if (status && status !== "all") {
    filteredCameras = filteredCameras.filter((cam) => cam.status === status);
  }

  // Calculate stats
  const stats = {
    total: allCameras.length,
    online: allCameras.filter((c) => c.status === "online").length,
    offline: allCameras.filter((c) => c.status === "offline").length,
    byType: {
      traffic: allCameras.filter((c) => c.type === "traffic").length,
      parking: allCameras.filter((c) => c.type === "parking").length,
      surveillance: allCameras.filter((c) => c.type === "surveillance").length,
    },
  };

  // Calculate parking stats from Firebase data
  const parkingCamerasWithData = allCameras.filter((c: any) => c.parkingEnabled && c.parkingData);
  const parkingStats = {
    totalSlots: parkingCamerasWithData.reduce((sum: number, c: any) => sum + (c.parkingData?.totalSlots || 0), 0),
    occupied: parkingCamerasWithData.reduce((sum: number, c: any) => sum + (c.parkingData?.occupied || 0), 0),
    available: parkingCamerasWithData.reduce((sum: number, c: any) => sum + (c.parkingData?.available || 0), 0),
    occupancyRate: 0,
  };
  if (parkingStats.totalSlots > 0) {
    parkingStats.occupancyRate = Math.round((parkingStats.occupied / parkingStats.totalSlots) * 100);
  }

  return NextResponse.json({
    success: true,
    cameras: filteredCameras,
    stats,
    parkingStats,
  });
}

export async function POST(request: NextRequest) {
  try {
    const { cameraId, action } = await request.json();

    // Get all cameras including Firebase ones
    const parkingCameras = await getParkingCamerasFromFirebase();
    const allCameras = [...staticCameras, ...parkingCameras];

    const camera = allCameras.find((c) => c.id === cameraId);
    if (!camera) {
      return NextResponse.json({ error: "Camera not found" }, { status: 404 });
    }

    switch (action) {
      case "restart":
        return NextResponse.json({
          success: true,
          message: `Camera ${camera.name} restart initiated`,
        });
      case "snapshot":
        return NextResponse.json({
          success: true,
          message: `Snapshot captured from ${camera.name}`,
          snapshotUrl: `/snapshots/${cameraId}_${Date.now()}.jpg`,
        });
      default:
        return NextResponse.json({ error: "Invalid action" }, { status: 400 });
    }
  } catch (error: any) {
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
}
