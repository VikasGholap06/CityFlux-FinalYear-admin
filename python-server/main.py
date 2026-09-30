"""
CityFlux - Chhatrapati Sambhajinagar Municipal Corporation
Real-Time Camera & AI Parking Detection System v3.0

Features:
- Mobile camera streaming via WebRTC/HTTP
- YOLOv8 based accurate vehicle detection
- Real-time parking slot counting
- Firebase real-time database integration
- Live video feed to dashboard
- Individual slot tracking with vehicle types

Run: python main.py --https
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import cv2
import numpy as np
import asyncio
import json
from datetime import datetime
from typing import Dict, List, Optional, Set
import base64
import firebase_admin
from firebase_admin import credentials, firestore, db as realtime_db
import os
from collections import defaultdict
import time

# Try to import YOLO
YOLO_AVAILABLE = False
yolo_model = None
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
    print("✅ YOLOv8 available")
except ImportError:
    print("⚠️ YOLOv8 not installed. Run: pip install ultralytics")
    print("   Using fallback detection method")

app = FastAPI(
    title="CityFlux Real-Time Camera Server",
    description="AI-powered parking detection with YOLOv8",
    version="3.0.0"
)

# CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all for mobile camera
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Firebase initialization
firebase_initialized = False
firestore_db = None
realtime_database = None

try:
    # Try to initialize Firebase Admin SDK
    if not firebase_admin._apps:
        # Use service account if available, else use default
        cred_path = os.environ.get('FIREBASE_CREDENTIALS', 'firebase-credentials.json')
        if os.path.exists(cred_path):
            cred = credentials.Certificate(cred_path)
            firebase_admin.initialize_app(cred, {
                'databaseURL': 'https://cityflux-1adab-default-rtdb.firebaseio.com'
            })
        else:
            # Initialize without credentials for now
            print("⚠️ Firebase credentials not found. Using simulation mode.")
    
    firestore_db = firestore.client() if firebase_admin._apps else None
    realtime_database = realtime_db if firebase_admin._apps else None
    firebase_initialized = bool(firebase_admin._apps)
except Exception as e:
    print(f"⚠️ Firebase init error: {e}")
    firebase_initialized = False

# ==================== PARKING LOT MANAGEMENT ====================

# Store parking lots with individual slot states
parking_lots: Dict[str, dict] = {}

# Store connected WebSocket clients per parking
connected_clients: Dict[str, Set[WebSocket]] = defaultdict(set)

# Store latest camera frames
latest_frames: Dict[str, bytes] = {}

# Store mobile camera connections
mobile_cameras: Dict[str, dict] = {}

# Vehicle detection model (will be loaded on demand)
vehicle_detector = None


def create_parking_slots(total_slots: int, rows: int = 3) -> List[dict]:
    """Create parking slot grid"""
    slots_per_row = total_slots // rows
    slots = []
    
    for i in range(total_slots):
        row = i // slots_per_row
        col = i % slots_per_row
        slots.append({
            "id": i + 1,
            "occupied": False,
            "vehicle_type": None,  # car, bike, truck
            "entry_time": None,
            "row": row,
            "col": col,
            "confidence": 0.0,
            "bbox": None  # Bounding box coordinates
        })
    
    return slots


def initialize_parking_from_firebase():
    """Load parking areas from Firebase"""
    global parking_lots
    
    if firestore_db:
        try:
            docs = firestore_db.collection('parking').stream()
            for doc in docs:
                data = doc.to_dict()
                parking_id = doc.id
                total_slots = data.get('totalSlots', 20)
                
                parking_lots[parking_id] = {
                    "firebase_id": parking_id,
                    "name": data.get('address', 'Unknown Parking'),
                    "total_slots": total_slots,
                    "available_slots": data.get('availableSlots', total_slots),
                    "location": data.get('location'),
                    "parking_type": data.get('parkingType', 'free'),
                    "vehicle_types": data.get('vehicleTypes', ['car']),
                    "rate_per_hour": data.get('ratePerHour', 0),
                    "slots": create_parking_slots(total_slots),
                    "camera_connected": False,
                    "last_detection": None,
                    "detection_active": False
                }
            print(f"✅ Loaded {len(parking_lots)} parking areas from Firebase")
        except Exception as e:
            print(f"❌ Firebase load error: {e}")
    else:
        # Demo data if Firebase not connected
        demo_parkings = [
            {"id": "DEMO001", "name": "Kranti Chowk Parking", "slots": 15},
            {"id": "DEMO002", "name": "Jalna Road Parking", "slots": 30},
            {"id": "DEMO003", "name": "Bus Stand Parking", "slots": 30}
        ]
        for p in demo_parkings:
            parking_lots[p["id"]] = {
                "firebase_id": p["id"],
                "name": p["name"],
                "total_slots": p["slots"],
                "available_slots": p["slots"],
                "slots": create_parking_slots(p["slots"]),
                "camera_connected": False,
                "last_detection": None,
                "detection_active": False,
                "parking_type": "free",
                "vehicle_types": ["car", "bike"]
            }
        print(f"⚠️ Using demo data: {len(parking_lots)} parking areas")


# ==================== VEHICLE DETECTION ====================

# Vehicle class IDs in COCO dataset
VEHICLE_CLASSES = {
    2: 'car',       # car
    3: 'motorcycle', # motorcycle  
    5: 'bus',       # bus
    7: 'truck',     # truck
    1: 'bicycle',   # bicycle
}

# Colors for different vehicle types (BGR format for OpenCV)
VEHICLE_COLORS = {
    'car': (0, 255, 0),        # Green
    'motorcycle': (0, 255, 255), # Yellow
    'bus': (255, 0, 255),       # Magenta
    'truck': (0, 165, 255),     # Orange
    'bicycle': (255, 255, 0),   # Cyan
    'vehicle': (255, 0, 0),     # Blue
}

class YOLOVehicleDetector:
    """YOLOv8-based Vehicle Detection for Accurate Parking Detection"""
    
    def __init__(self):
        global yolo_model, YOLO_AVAILABLE
        
        self.model = None
        self.use_yolo = False
        self.confidence_threshold = 0.35
        self.iou_threshold = 0.45
        
        # Try to load YOLO model
        if YOLO_AVAILABLE:
            try:
                # Use YOLOv8n (nano) for speed, or yolov8s for better accuracy
                self.model = YOLO('yolov8n.pt')
                self.use_yolo = True
                print("✅ YOLOv8 model loaded successfully")
            except Exception as e:
                print(f"⚠️ YOLOv8 model load failed: {e}")
                self.use_yolo = False
        
        # Fallback: Background subtractor
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=50, detectShadows=True
        )
        self.min_vehicle_area = 1500
        self.frame_count = 0
        self.detection_history = []  # For smoothing
        
    def detect_vehicles(self, frame: np.ndarray) -> List[dict]:
        """Detect vehicles using YOLOv8 or fallback method"""
        self.frame_count += 1
        
        if self.use_yolo and self.model:
            return self._detect_with_yolo(frame)
        else:
            return self._detect_fallback(frame)
    
    def _detect_with_yolo(self, frame: np.ndarray) -> List[dict]:
        """Use YOLOv8 for accurate vehicle detection"""
        detections = []
        
        try:
            # Run YOLOv8 inference
            results = self.model(frame, conf=self.confidence_threshold, 
                                iou=self.iou_threshold, verbose=False)
            
            for result in results:
                boxes = result.boxes
                if boxes is None:
                    continue
                    
                for box in boxes:
                    cls_id = int(box.cls[0])
                    
                    # Only detect vehicles
                    if cls_id in VEHICLE_CLASSES:
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        w = x2 - x1
                        h = y2 - y1
                        confidence = float(box.conf[0])
                        vehicle_type = VEHICLE_CLASSES[cls_id]
                        
                        # Map motorcycle to bike for consistency
                        if vehicle_type == 'motorcycle':
                            vehicle_type = 'bike'
                        if vehicle_type == 'bicycle':
                            vehicle_type = 'bike'
                        
                        color = VEHICLE_COLORS.get(vehicle_type, (255, 255, 255))
                        color_hex = '#{:02x}{:02x}{:02x}'.format(color[2], color[1], color[0])
                        
                        detections.append({
                            "bbox": [x1, y1, w, h],
                            "type": vehicle_type,
                            "confidence": round(confidence, 2),
                            "method": "yolov8",
                            "color": color_hex,
                            "class_id": cls_id
                        })
            
            # Smooth detections over frames
            self.detection_history.append(len(detections))
            if len(self.detection_history) > 5:
                self.detection_history.pop(0)
                
        except Exception as e:
            print(f"YOLO detection error: {e}")
            return self._detect_fallback(frame)
        
        return detections
    
    def _detect_fallback(self, frame: np.ndarray) -> List[dict]:
        """Fallback detection using OpenCV when YOLO not available"""
        detections = []
        h, w = frame.shape[:2]
        
        # Background subtraction
        fg_mask = self.bg_subtractor.apply(frame)
        fg_mask = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)[1]
        
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        
        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > self.min_vehicle_area:
                x, y, cw, ch = cv2.boundingRect(contour)
                aspect_ratio = cw / ch if ch > 0 else 0
                
                # Classify by size
                if area < 3000:
                    vehicle_type = "bike"
                    color = "#FFFF00"
                elif area > 15000:
                    vehicle_type = "truck"
                    color = "#FF6600"
                else:
                    vehicle_type = "car"
                    color = "#00FF00"
                
                detections.append({
                    "bbox": [int(x), int(y), int(cw), int(ch)],
                    "type": vehicle_type,
                    "confidence": min(area / 8000, 0.9),
                    "method": "contour",
                    "color": color
                })
        
        return detections
    
    def count_vehicles_by_type(self, detections: List[dict]) -> dict:
        """Count vehicles by type"""
        counts = {"car": 0, "bike": 0, "truck": 0, "bus": 0, "total": 0}
        
        for det in detections:
            vtype = det.get("type", "car")
            if vtype in counts:
                counts[vtype] += 1
            counts["total"] += 1
        
        return counts
    
    def draw_detections(self, frame: np.ndarray, detections: List[dict], 
                       slots: List[dict] = None, total_slots: int = 0) -> np.ndarray:
        """Draw detection boxes and parking overlay on frame"""
        output = frame.copy()
        h, w = output.shape[:2]
        
        # Draw vehicle detection boxes
        for det in detections:
            x, y, bw, bh = det["bbox"]
            vehicle_type = det.get("type", "vehicle")
            confidence = det.get("confidence", 0)
            
            # Get color
            color = VEHICLE_COLORS.get(vehicle_type, (0, 255, 0))
            
            # Draw thick bounding box
            cv2.rectangle(output, (x, y), (x + bw, y + bh), color, 3)
            
            # Draw filled corner brackets for style
            bracket_len = min(20, bw // 4, bh // 4)
            cv2.line(output, (x, y), (x + bracket_len, y), color, 4)
            cv2.line(output, (x, y), (x, y + bracket_len), color, 4)
            cv2.line(output, (x + bw, y), (x + bw - bracket_len, y), color, 4)
            cv2.line(output, (x + bw, y), (x + bw, y + bracket_len), color, 4)
            cv2.line(output, (x, y + bh), (x + bracket_len, y + bh), color, 4)
            cv2.line(output, (x, y + bh), (x, y + bh - bracket_len), color, 4)
            cv2.line(output, (x + bw, y + bh), (x + bw - bracket_len, y + bh), color, 4)
            cv2.line(output, (x + bw, y + bh), (x + bw, y + bh - bracket_len), color, 4)
            
            # Label with background
            label = f"{vehicle_type.upper()} {int(confidence*100)}%"
            (label_w, label_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            
            # Label background
            cv2.rectangle(output, (x, y - label_h - 10), (x + label_w + 10, y), color, -1)
            cv2.putText(output, label, (x + 5, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        # Count vehicles
        vehicle_counts = self.count_vehicles_by_type(detections)
        vehicle_count = vehicle_counts["total"]
        
        # Calculate parking stats
        if total_slots > 0:
            occupied = min(vehicle_count, total_slots)
            available = max(0, total_slots - occupied)
            occupancy_pct = int((occupied / total_slots) * 100)
        else:
            occupied = vehicle_count
            available = 0
            occupancy_pct = 0
        
        # Draw stats panel (top-left)
        panel_h = 140
        panel_w = 250
        overlay = output.copy()
        cv2.rectangle(overlay, (10, 10), (panel_w, panel_h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, output, 0.3, 0, output)
        cv2.rectangle(output, (10, 10), (panel_w, panel_h), (255, 255, 255), 2)
        
        # Title
        cv2.putText(output, "PARKING AI DETECTION", (20, 35), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        
        # Vehicle count
        cv2.putText(output, f"Vehicles: {vehicle_count}", (20, 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Cars, Bikes, Trucks
        cv2.putText(output, f"Cars: {vehicle_counts['car']}  Bikes: {vehicle_counts['bike']}  Trucks: {vehicle_counts['truck']}", 
                   (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
        
        # Slots info
        if total_slots > 0:
            cv2.putText(output, f"Total Slots: {total_slots}", (20, 100), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # Available (green)
            cv2.putText(output, f"Available: {available}", (20, 120), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            
            # Occupied (red)
            cv2.putText(output, f"Occupied: {occupied} ({occupancy_pct}%)", (130, 120), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        
        # LIVE indicator (top-right)
        cv2.circle(output, (w - 30, 30), 12, (0, 0, 255), -1)
        cv2.circle(output, (w - 30, 30), 12, (255, 255, 255), 2)
        cv2.putText(output, "LIVE", (w - 80, 35), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # AI badge
        cv2.rectangle(output, (w - 150, 50), (w - 10, 80), (138, 43, 226), -1)
        cv2.putText(output, "YOLOv8 AI" if self.use_yolo else "CV AI", (w - 140, 72), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Timestamp (bottom-right)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.rectangle(output, (w - 200, h - 30), (w - 10, h - 5), (0, 0, 0), -1)
        cv2.putText(output, timestamp, (w - 195, h - 12), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # FPS indicator
        cv2.putText(output, f"Frame: {self.frame_count}", (20, h - 12), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
        
        return output


# Initialize detector
vehicle_detector = YOLOVehicleDetector()


# ==================== API ENDPOINTS ====================

@app.on_event("startup")
async def startup():
    """Initialize on startup"""
    initialize_parking_from_firebase()
    print("🚀 CityFlux Camera Server Ready!")


@app.get("/")
async def root():
    return {
        "service": "CityFlux Real-Time Camera Server",
        "version": "2.0.0",
        "city": "Chhatrapati Sambhajinagar Municipal Corporation",
        "status": "running",
        "firebase_connected": firebase_initialized,
        "parking_lots": len(parking_lots),
        "mobile_cameras": len(mobile_cameras),
        "features": [
            "Real-time vehicle detection",
            "Mobile camera streaming",
            "Individual slot tracking",
            "Firebase integration",
            "WebSocket live updates"
        ]
    }


@app.get("/parking")
async def get_all_parking():
    """Get all parking areas with real-time status"""
    result = []
    for pid, lot in parking_lots.items():
        occupied = sum(1 for s in lot["slots"] if s["occupied"])
        available = lot["total_slots"] - occupied
        
        result.append({
            "id": pid,
            "name": lot["name"],
            "total_slots": lot["total_slots"],
            "available_slots": available,
            "occupied_slots": occupied,
            "occupancy_rate": round((occupied / lot["total_slots"]) * 100, 1) if lot["total_slots"] > 0 else 0,
            "camera_connected": lot["camera_connected"],
            "detection_active": lot["detection_active"],
            "parking_type": lot.get("parking_type", "free"),
            "vehicle_types": lot.get("vehicle_types", ["car"]),
            "last_detection": lot["last_detection"]
        })
    
    return {"parking_lots": result, "total": len(result)}


@app.get("/parking/{parking_id}")
async def get_parking_detail(parking_id: str):
    """Get detailed parking info with all slots"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    lot = parking_lots[parking_id]
    occupied = sum(1 for s in lot["slots"] if s["occupied"])
    
    return {
        "id": parking_id,
        "name": lot["name"],
        "total_slots": lot["total_slots"],
        "available_slots": lot["total_slots"] - occupied,
        "occupied_slots": occupied,
        "occupancy_rate": round((occupied / lot["total_slots"]) * 100, 1),
        "camera_connected": lot["camera_connected"],
        "detection_active": lot["detection_active"],
        "slots": lot["slots"],
        "last_detection": lot["last_detection"]
    }


@app.get("/parking/{parking_id}/slots")
async def get_parking_slots(parking_id: str):
    """Get individual slot status"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    return {"parking_id": parking_id, "slots": parking_lots[parking_id]["slots"]}


# ==================== MOBILE CAMERA STREAMING ====================

@app.get("/camera/connect")
async def get_camera_page():
    """Return HTML page for mobile camera streaming"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>CityFlux - Mobile Camera</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { 
                font-family: -apple-system, BlinkMacSystemFont, sans-serif;
                background: #1a1a2e; 
                color: white;
                min-height: 100vh;
                display: flex;
                flex-direction: column;
                align-items: center;
                padding: 20px;
            }
            h1 { margin-bottom: 20px; color: #60a5fa; }
            .status { 
                padding: 10px 20px; 
                border-radius: 20px;
                margin-bottom: 20px;
                font-weight: bold;
            }
            .connected { background: #10b981; }
            .disconnected { background: #ef4444; }
            .streaming { background: #8b5cf6; }
            select, button {
                padding: 15px 30px;
                font-size: 16px;
                border: none;
                border-radius: 10px;
                margin: 10px;
                cursor: pointer;
            }
            select { background: #374151; color: white; }
            button { background: #3b82f6; color: white; }
            button:hover { background: #2563eb; }
            button.stop { background: #ef4444; }
            video {
                width: 100%;
                max-width: 640px;
                border-radius: 15px;
                margin: 20px 0;
                background: #000;
            }
            .stats {
                background: #374151;
                padding: 15px;
                border-radius: 10px;
                margin-top: 20px;
                text-align: center;
            }
            .detection-result {
                margin-top: 20px;
                padding: 15px;
                background: #1f2937;
                border-radius: 10px;
            }
            .slot { 
                display: inline-block; 
                width: 30px; 
                height: 30px; 
                margin: 3px;
                border-radius: 5px;
                text-align: center;
                line-height: 30px;
                font-size: 12px;
                font-weight: bold;
            }
            .slot.free { background: #10b981; color: white; }
            .slot.occupied { background: #ef4444; color: white; }
        </style>
    </head>
    <body>
        <h1>📹 CityFlux Camera</h1>
        <div id="status" class="status disconnected">Disconnected</div>
        
        <select id="parkingSelect">
            <option value="">Select Parking Area</option>
        </select>
        
        <button id="startBtn" onclick="startCamera()">📷 Start Camera</button>
        <button id="stopBtn" onclick="stopCamera()" class="stop" style="display:none">⏹️ Stop Camera</button>
        
        <video id="video" autoplay playsinline></video>
        <canvas id="canvas" style="display:none"></canvas>
        
        <div class="stats">
            <p>📊 FPS: <span id="fps">0</span></p>
            <p>🚗 Vehicles Detected: <span id="vehicleCount">0</span></p>
        </div>
        
        <div id="detection" class="detection-result">
            <h3>🅿️ Slot Status</h3>
            <div id="slots"></div>
        </div>
        
        <script>
            let video, canvas, ctx;
            let streaming = false;
            let ws = null;
            let frameCount = 0;
            let lastFpsTime = Date.now();
            let parkingId = '';
            
            // Load parking areas
            async function loadParkings() {
                const res = await fetch('/parking');
                const data = await res.json();
                const select = document.getElementById('parkingSelect');
                data.parking_lots.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = p.id;
                    opt.textContent = p.name + ' (' + p.total_slots + ' slots)';
                    select.appendChild(opt);
                });
            }
            loadParkings();
            
            document.getElementById('parkingSelect').onchange = (e) => {
                parkingId = e.target.value;
            };
            
            async function startCamera() {
                if (!parkingId) {
                    alert('Please select a parking area first');
                    return;
                }
                
                video = document.getElementById('video');
                canvas = document.getElementById('canvas');
                ctx = canvas.getContext('2d');
                
                try {
                    const stream = await navigator.mediaDevices.getUserMedia({
                        video: { 
                            facingMode: 'environment',
                            width: { ideal: 1280 },
                            height: { ideal: 720 }
                        }
                    });
                    
                    video.srcObject = stream;
                    await video.play();
                    
                    canvas.width = video.videoWidth;
                    canvas.height = video.videoHeight;
                    
                    streaming = true;
                    updateStatus('streaming', 'Streaming to ' + parkingId);
                    document.getElementById('startBtn').style.display = 'none';
                    document.getElementById('stopBtn').style.display = 'inline';
                    
                    // Connect WebSocket
                    connectWS();
                    
                    // Start sending frames
                    sendFrames();
                    
                } catch (err) {
                    alert('Camera access error: ' + err.message);
                }
            }
            
            function connectWS() {
                const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
                ws = new WebSocket(protocol + '//' + location.host + '/ws/camera/' + parkingId);
                
                ws.onopen = () => updateStatus('connected', 'Connected');
                ws.onclose = () => updateStatus('disconnected', 'Disconnected');
                ws.onerror = (e) => console.error('WS Error:', e);
                
                ws.onmessage = (e) => {
                    const data = JSON.parse(e.data);
                    if (data.detection) {
                        document.getElementById('vehicleCount').textContent = data.detection.vehicle_count;
                        renderSlots(data.detection.slots);
                    }
                };
            }
            
            function renderSlots(slots) {
                const container = document.getElementById('slots');
                container.innerHTML = '';
                slots.forEach(s => {
                    const div = document.createElement('div');
                    div.className = 'slot ' + (s.occupied ? 'occupied' : 'free');
                    div.textContent = s.id;
                    div.title = s.occupied ? 'Occupied' : 'Free';
                    container.appendChild(div);
                });
            }
            
            async function sendFrames() {
                if (!streaming) return;
                
                ctx.drawImage(video, 0, 0);
                const imageData = canvas.toDataURL('image/jpeg', 0.7);
                
                if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.send(JSON.stringify({
                        type: 'frame',
                        parking_id: parkingId,
                        image: imageData,
                        timestamp: Date.now()
                    }));
                }
                
                // FPS counter
                frameCount++;
                const now = Date.now();
                if (now - lastFpsTime > 1000) {
                    document.getElementById('fps').textContent = frameCount;
                    frameCount = 0;
                    lastFpsTime = now;
                }
                
                // Send next frame after short delay
                setTimeout(sendFrames, 100); // ~10 FPS
            }
            
            function stopCamera() {
                streaming = false;
                if (ws) ws.close();
                if (video.srcObject) {
                    video.srcObject.getTracks().forEach(t => t.stop());
                }
                updateStatus('disconnected', 'Stopped');
                document.getElementById('startBtn').style.display = 'inline';
                document.getElementById('stopBtn').style.display = 'none';
            }
            
            function updateStatus(type, text) {
                const el = document.getElementById('status');
                el.className = 'status ' + type;
                el.textContent = text;
            }
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@app.websocket("/ws/camera/{parking_id}")
async def camera_websocket(websocket: WebSocket, parking_id: str):
    """WebSocket for mobile camera streaming"""
    await websocket.accept()
    
    if parking_id not in parking_lots:
        await websocket.send_json({"error": "Parking not found"})
        await websocket.close()
        return
    
    # Mark camera as connected
    parking_lots[parking_id]["camera_connected"] = True
    parking_lots[parking_id]["detection_active"] = True
    mobile_cameras[parking_id] = {
        "websocket": websocket,
        "connected_at": datetime.now().isoformat(),
        "frames_received": 0
    }
    
    print(f"📹 Camera connected for: {parking_lots[parking_id]['name']}")
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data.get("type") == "frame":
                # Process incoming frame
                mobile_cameras[parking_id]["frames_received"] += 1
                
                # Decode base64 image
                image_data = data.get("image", "")
                if image_data.startswith("data:image"):
                    image_data = image_data.split(",")[1]
                
                try:
                    # Decode image
                    img_bytes = base64.b64decode(image_data)
                    nparr = np.frombuffer(img_bytes, np.uint8)
                    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    
                    if frame is not None:
                        # Detect vehicles using YOLOv8 or fallback
                        detections = vehicle_detector.detect_vehicles(frame)
                        
                        lot = parking_lots[parking_id]
                        vehicle_count = len(detections)
                        total_slots = lot["total_slots"]
                        
                        # Get vehicle counts by type
                        vehicle_counts = vehicle_detector.count_vehicles_by_type(detections)
                        
                        # ACCURATE SLOT CALCULATION:
                        # Occupied = detected vehicles (max = total slots)
                        occupied = min(vehicle_count, total_slots)
                        available = max(0, total_slots - occupied)
                        
                        # Update slots based on detections
                        # Sort detections by position (top to bottom, left to right)
                        sorted_detections = sorted(detections, key=lambda d: (d["bbox"][1], d["bbox"][0]))
                        
                        for i, slot in enumerate(lot["slots"]):
                            if i < len(sorted_detections):
                                det = sorted_detections[i]
                                slot["occupied"] = True
                                slot["confidence"] = det.get("confidence", 0.8)
                                slot["vehicle_type"] = det.get("type", "car")
                                slot["bbox"] = det.get("bbox")
                            else:
                                slot["occupied"] = False
                                slot["confidence"] = 0
                                slot["vehicle_type"] = None
                                slot["bbox"] = None
                        
                        lot["last_detection"] = datetime.now().isoformat()
                        
                        # Draw detections on frame for dashboard
                        processed_frame = vehicle_detector.draw_detections(
                            frame, detections, lot["slots"], total_slots
                        )
                        
                        # Encode processed frame
                        _, buffer = cv2.imencode('.jpg', processed_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                        processed_bytes = buffer.tobytes()
                        processed_b64 = base64.b64encode(processed_bytes).decode('utf-8')
                        
                        # Store processed frame for streaming
                        latest_frames[parking_id] = processed_bytes
                        
                        # Update Firebase with real-time data
                        await update_firebase_parking(parking_id, available, occupied)
                        
                        # Send detection result back to camera
                        await websocket.send_json({
                            "type": "detection_result",
                            "detection": {
                                "vehicle_count": vehicle_count,
                                "occupied_slots": occupied,
                                "available_slots": available,
                                "total_slots": total_slots,
                                "vehicle_counts": vehicle_counts,
                                "ai_method": "yolov8" if vehicle_detector.use_yolo else "opencv",
                                "slots": [
                                    {
                                        "id": s["id"], 
                                        "occupied": s["occupied"],
                                        "vehicle_type": s.get("vehicle_type"),
                                        "confidence": s.get("confidence", 0)
                                    } 
                                    for s in lot["slots"]
                                ],
                                "detections": [
                                    {
                                        "bbox": d["bbox"],
                                        "type": d["type"],
                                        "confidence": d["confidence"]
                                    }
                                    for d in detections
                                ],
                                "timestamp": datetime.now().isoformat()
                            }
                        })
                        
                        # Broadcast to dashboard clients with processed frame
                        await broadcast_to_dashboard(parking_id, {
                            "parking_id": parking_id,
                            "name": lot["name"],
                            "vehicle_count": vehicle_count,
                            "occupied": occupied,
                            "available": available,
                            "total_slots": total_slots,
                            "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                            "vehicle_counts": vehicle_counts,
                            "ai_method": "yolov8" if vehicle_detector.use_yolo else "opencv",
                            "slots": [
                                {
                                    "id": s["id"], 
                                    "occupied": s["occupied"],
                                    "vehicle_type": s.get("vehicle_type"),
                                    "confidence": s.get("confidence", 0)
                                } 
                                for s in lot["slots"]
                            ],
                            "detections": [
                                {
                                    "bbox": d["bbox"],
                                    "type": d["type"],
                                    "confidence": d["confidence"],
                                    "color": d.get("color", "#00FF00")
                                }
                                for d in detections
                            ],
                            "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                            "timestamp": datetime.now().isoformat()
                        })
                        
                except Exception as e:
                    print(f"Frame processing error: {e}")
                    
    except WebSocketDisconnect:
        print(f"📹 Camera disconnected: {parking_lots[parking_id]['name']}")
    except Exception as e:
        print(f"Camera WebSocket error: {e}")
    finally:
        parking_lots[parking_id]["camera_connected"] = False
        parking_lots[parking_id]["detection_active"] = False
        if parking_id in mobile_cameras:
            del mobile_cameras[parking_id]


async def update_firebase_parking(parking_id: str, available: int, occupied: int):
    """Update Firebase with latest parking status"""
    if not firebase_initialized or not firestore_db:
        return
    
    try:
        lot = parking_lots[parking_id]
        firebase_id = lot.get("firebase_id", parking_id)
        
        # Update Firestore
        doc_ref = firestore_db.collection('parking').document(firebase_id)
        doc_ref.update({
            'availableSlots': available,
            'lastUpdated': firestore.SERVER_TIMESTAMP,
            'cameraStatus': 'active',
            'aiDetectionActive': True
        })
        
        # Also update Realtime Database for faster sync
        if realtime_database:
            ref = realtime_database.reference(f'parking_live/{firebase_id}')
            ref.update({
                'available': available,
                'occupied': occupied,
                'total': lot["total_slots"],
                'timestamp': int(time.time() * 1000)
            })
            
    except Exception as e:
        print(f"Firebase update error: {e}")


# ==================== DASHBOARD WEBSOCKET ====================

@app.websocket("/ws/dashboard")
async def dashboard_websocket(websocket: WebSocket):
    """WebSocket for dashboard real-time updates"""
    await websocket.accept()
    connected_clients["dashboard"].add(websocket)
    
    try:
        # Send initial state
        await websocket.send_json({
            "type": "init",
            "parking_lots": [{
                "id": pid,
                "name": lot["name"],
                "total_slots": lot["total_slots"],
                "available_slots": lot["total_slots"] - sum(1 for s in lot["slots"] if s["occupied"]),
                "camera_connected": lot["camera_connected"],
                "detection_active": lot["detection_active"],
                "slots": lot["slots"]
            } for pid, lot in parking_lots.items()]
        })
        
        while True:
            # Keep connection alive, wait for messages
            try:
                data = await asyncio.wait_for(websocket.receive_json(), timeout=30)
                # Handle any dashboard commands here
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await websocket.send_json({"type": "ping"})
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"Dashboard WS error: {e}")
    finally:
        connected_clients["dashboard"].discard(websocket)


async def broadcast_to_dashboard(parking_id: str, data: dict):
    """Broadcast updates to all dashboard clients"""
    message = {
        "type": "parking_update",
        "parking_id": parking_id,
        "data": data
    }
    
    dead_clients = set()
    for client in connected_clients["dashboard"]:
        try:
            await client.send_json(message)
        except:
            dead_clients.add(client)
    
    # Remove dead connections
    connected_clients["dashboard"] -= dead_clients


# ==================== VIDEO STREAM ENDPOINTS ====================

@app.get("/stream/{parking_id}")
async def get_video_stream(parking_id: str):
    """Get MJPEG video stream from parking camera"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    async def generate():
        while True:
            if parking_id in latest_frames:
                frame = latest_frames[parking_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            else:
                # Generate placeholder frame
                placeholder = generate_placeholder_frame(parking_lots[parking_id])
                _, buffer = cv2.imencode('.jpg', placeholder)
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            
            await asyncio.sleep(0.1)
    
    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


def generate_placeholder_frame(lot: dict) -> np.ndarray:
    """Generate placeholder frame when no camera connected"""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[:] = (30, 30, 45)
    
    # Draw parking grid
    occupied = sum(1 for s in lot["slots"] if s["occupied"])
    total = lot["total_slots"]
    
    slots_per_row = min(10, total)
    rows = (total + slots_per_row - 1) // slots_per_row
    
    slot_w = 50
    slot_h = 40
    start_x = 40
    start_y = 80
    
    for i, slot in enumerate(lot["slots"]):
        row = i // slots_per_row
        col = i % slots_per_row
        
        x = start_x + col * (slot_w + 8)
        y = start_y + row * (slot_h + 8)
        
        color = (0, 0, 200) if slot["occupied"] else (0, 200, 0)
        cv2.rectangle(frame, (x, y), (x + slot_w, y + slot_h), color, -1)
        cv2.rectangle(frame, (x, y), (x + slot_w, y + slot_h), (100, 100, 100), 1)
        
        # Slot number
        cv2.putText(frame, str(slot["id"]), (x + 15, y + 28),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    
    # Header
    cv2.putText(frame, lot["name"], (20, 40),
               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    
    # Status
    camera_status = "CAMERA CONNECTED" if lot["camera_connected"] else "WAITING FOR CAMERA"
    status_color = (0, 255, 0) if lot["camera_connected"] else (0, 165, 255)
    cv2.putText(frame, camera_status, (20, 450),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)
    
    # Stats
    cv2.putText(frame, f"Available: {total - occupied} / {total}", (400, 450),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 255, 100), 1)
    
    # Timestamp
    timestamp = datetime.now().strftime("%H:%M:%S")
    cv2.putText(frame, timestamp, (560, 30),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (150, 150, 150), 1)
    
    # Recording indicator
    cv2.circle(frame, (30, 30), 8, (0, 0, 255), -1)
    
    return frame


# ==================== SIMULATION ENDPOINTS (for testing) ====================

@app.post("/simulate/{parking_id}/toggle")
async def simulate_toggle_slot(parking_id: str, slot_id: int = None):
    """Simulate toggling a parking slot"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    lot = parking_lots[parking_id]
    
    if slot_id is not None:
        # Toggle specific slot
        for slot in lot["slots"]:
            if slot["id"] == slot_id:
                slot["occupied"] = not slot["occupied"]
                break
    else:
        # Toggle random slot
        import random
        slot = random.choice(lot["slots"])
        slot["occupied"] = not slot["occupied"]
    
    occupied = sum(1 for s in lot["slots"] if s["occupied"])
    available = lot["total_slots"] - occupied
    
    # Update Firebase
    await update_firebase_parking(parking_id, available, occupied)
    
    # Broadcast update
    await broadcast_to_dashboard(parking_id, {
        "parking_id": parking_id,
        "occupied": occupied,
        "available": available,
        "slots": lot["slots"]
    })
    
    return {"success": True, "occupied": occupied, "available": available}


@app.post("/simulate/{parking_id}/random")
async def simulate_random_activity(parking_id: str):
    """Simulate random parking activity"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    import random
    lot = parking_lots[parking_id]
    
    # Toggle 1-3 random slots
    changes = random.randint(1, 3)
    for _ in range(changes):
        slot = random.choice(lot["slots"])
        slot["occupied"] = not slot["occupied"]
    
    occupied = sum(1 for s in lot["slots"] if s["occupied"])
    available = lot["total_slots"] - occupied
    
    lot["last_detection"] = datetime.now().isoformat()
    
    await update_firebase_parking(parking_id, available, occupied)
    await broadcast_to_dashboard(parking_id, {
        "parking_id": parking_id,
        "name": lot["name"],
        "occupied": occupied,
        "available": available,
        "slots": lot["slots"]
    })
    
    return {"success": True, "changes": changes, "occupied": occupied, "available": available}


# ==================== MAIN ====================

def generate_ssl_cert():
    """Generate self-signed SSL certificate for HTTPS"""
    import subprocess
    import os
    
    cert_dir = os.path.dirname(os.path.abspath(__file__))
    key_file = os.path.join(cert_dir, "key.pem")
    cert_file = os.path.join(cert_dir, "cert.pem")
    
    if os.path.exists(key_file) and os.path.exists(cert_file):
        return key_file, cert_file
    
    try:
        # Try using OpenSSL if available
        subprocess.run([
            "openssl", "req", "-x509", "-newkey", "rsa:4096",
            "-keyout", key_file, "-out", cert_file,
            "-days", "365", "-nodes",
            "-subj", "/CN=localhost/O=CityFlux/C=IN"
        ], check=True, capture_output=True)
        print("✅ SSL certificate generated")
        return key_file, cert_file
    except:
        return None, None


if __name__ == "__main__":
    import uvicorn
    import sys
    
    # Check for HTTPS mode
    use_https = "--https" in sys.argv or "-s" in sys.argv
    
    print("=" * 50)
    print("🚀 CityFlux Real-Time Camera Server v2.0")
    print("=" * 50)
    print(f"🔥 Firebase: {'Connected' if firebase_initialized else 'Simulation Mode'}")
    print(f"🅿️ Parking Lots: {len(parking_lots)}")
    
    if use_https:
        key_file, cert_file = generate_ssl_cert()
        if key_file and cert_file:
            print(f"🔒 HTTPS Mode: Enabled")
            print(f"📹 Mobile Camera Page: https://YOUR_IP:8000/camera/connect")
            print(f"📊 API Docs: https://localhost:8000/docs")
            print(f"🌐 Server: https://0.0.0.0:8000")
            print("=" * 50)
            print("⚠️  Phone pe 'Advanced' > 'Proceed' click karna hoga (self-signed cert)")
            uvicorn.run(app, host="0.0.0.0", port=8000, ssl_keyfile=key_file, ssl_certfile=cert_file)
        else:
            print("❌ SSL certificate generate nahi ho paya")
            print("💡 OpenSSL install karo: https://slproweb.com/products/Win32OpenSSL.html")
            print("   Ya HTTP mode use karo with PC browser (localhost)")
            sys.exit(1)
    else:
        print(f"📹 Mobile Camera Page: http://localhost:8000/camera/connect")
        print(f"📊 API Docs: http://localhost:8000/docs")
        print(f"🌐 Server: http://0.0.0.0:8000")
        print("=" * 50)
        print("💡 Mobile camera ke liye HTTPS chahiye:")
        print("   python main.py --https")
        print("   Ya PC browser mein localhost use karo")
        uvicorn.run(app, host="0.0.0.0", port=8000)
