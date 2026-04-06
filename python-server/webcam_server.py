"""
🎥 CityFlux USB Webcam Detection Server
========================================
Direct USB Webcam Support for Traffic & Parking Detection
Replaces Mobile Camera with Zebion USB Webcam / CCTV

Features:
- USB webcam device enumeration and selection
- Direct OpenCV VideoCapture integration
- Support for both Traffic and Parking detection
- YOLOv8 AI vehicle detection
- Real-time dashboard updates via WebSocket
- Firebase integration for status updates

Run: python webcam_server.py
"""

import asyncio
import base64
import json
import os
import socket
import ssl
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
import uvicorn
import httpx

# ==================== FIREBASE CONFIG ====================

FIREBASE_CONFIG = {
    "apiKey": "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
    "projectId": "cityflux-1adab",
    "databaseURL": "https://cityflux-1adab-default-rtdb.firebaseio.com"
}

FIRESTORE_URL = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_CONFIG['projectId']}/databases/(default)/documents"

# ==================== YOLOV8 AI DETECTION ====================

class CameraMode(Enum):
    PARKING = "parking"
    TRAFFIC = "traffic"

@dataclass
class WebcamDevice:
    index: int
    name: str
    available: bool

class ParkingAI:
    """YOLOv8-based vehicle detection for parking and traffic"""
    
    VEHICLE_CLASSES = {
        2: ("car", "#00FF00", "🚗"),
        3: ("motorcycle", "#FFFF00", "🏍️"),
        5: ("bus", "#FF8800", "🚌"),
        7: ("truck", "#FF0000", "🚛"),
        1: ("bicycle", "#00FFFF", "🚲"),
    }
    
    SLOT_SIZES = {
        "car": 1,
        "motorcycle": 0.5,
        "bicycle": 0.25,
        "bus": 2,
        "truck": 2,
    }
    
    def __init__(self):
        self.use_yolo = False
        self.model = None
        self.frame_count = 0
        # Detection smoothing - keeps last N detections to reduce flickering
        self.detection_history: Dict[str, List[int]] = {}
        self.history_size = 5  # Average over last 5 frames
        self._init_yolo()
    
    def _init_yolo(self):
        """Initialize YOLOv8 model"""
        try:
            from ultralytics import YOLO
            model_path = Path(__file__).parent / "yolov8n.pt"
            
            if model_path.exists():
                self.model = YOLO(str(model_path))
                self.use_yolo = True
                print("✅ YOLOv8 model loaded successfully!")
            else:
                print(f"⚠️ YOLOv8 model not found at {model_path}")
                self._init_fallback()
        except Exception as e:
            print(f"⚠️ YOLOv8 init failed: {e}")
            self._init_fallback()
    
    def _init_fallback(self):
        """Initialize OpenCV fallback detection"""
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=50, detectShadows=True
        )
        print("📷 Using OpenCV fallback detection")
    
    def detect_vehicles(self, frame: np.ndarray) -> List[dict]:
        """Detect vehicles in frame using YOLOv8 or fallback"""
        self.frame_count += 1
        
        if self.use_yolo and self.model:
            return self._yolo_detection(frame)
        return self._fallback_detection(frame)
    
    def get_smoothed_count(self, camera_id: str, current_count: int) -> int:
        """Get smoothed vehicle count to reduce flickering"""
        if camera_id not in self.detection_history:
            self.detection_history[camera_id] = []
        
        history = self.detection_history[camera_id]
        history.append(current_count)
        
        # Keep only last N frames
        if len(history) > self.history_size:
            history.pop(0)
        
        # Return rounded average (biased towards detecting more vehicles)
        if history:
            avg = sum(history) / len(history)
            # Bias towards ceiling to avoid under-counting parked vehicles
            return int(round(avg + 0.2))
        return current_count
    
    def _yolo_detection(self, frame: np.ndarray) -> List[dict]:
        """YOLOv8 vehicle detection with improved partial vehicle detection"""
        detections = []
        
        try:
            # Lower confidence threshold (0.15) to detect partial vehicles
            # Use larger input size (640) for better accuracy with close-up views
            results = self.model(frame, conf=0.15, iou=0.4, imgsz=640, verbose=False)
            
            for result in results:
                boxes = result.boxes
                for box in boxes:
                    cls_id = int(box.cls[0])
                    
                    if cls_id in self.VEHICLE_CLASSES:
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        conf = float(box.conf[0])
                        
                        # Check if box is at frame edges (partial vehicle)
                        h, w = frame.shape[:2]
                        is_partial = (x1 <= 5 or y1 <= 5 or x2 >= w - 5 or y2 >= h - 5)
                        
                        # Boost confidence for edge detections (partial vehicles)
                        if is_partial and conf >= 0.12:
                            conf = min(conf + 0.1, 0.95)
                        
                        vehicle_type, color, emoji = self.VEHICLE_CLASSES[cls_id]
                        
                        # Calculate box area ratio for filtering tiny false positives
                        box_area = (x2 - x1) * (y2 - y1)
                        frame_area = w * h
                        area_ratio = box_area / frame_area
                        
                        # Filter out very small detections (noise) but keep medium ones
                        if area_ratio < 0.005:  # Less than 0.5% of frame
                            continue
                        
                        detections.append({
                            "type": vehicle_type,
                            "bbox": [x1, y1, x2, y2],
                            "confidence": round(conf, 2),
                            "color": color,
                            "emoji": emoji,
                            "slot_size": self.SLOT_SIZES.get(vehicle_type, 1),
                            "is_partial": is_partial
                        })
        except Exception as e:
            print(f"YOLO detection error: {e}")
        
        return detections
    
    def _fallback_detection(self, frame: np.ndarray) -> List[dict]:
        """OpenCV fallback detection using background subtraction"""
        detections = []
        
        try:
            fg_mask = self.bg_subtractor.apply(frame)
            _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
            
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
            thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
            
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                area = cv2.contourArea(contour)
                
                if area > 3000:
                    x, y, w, h = cv2.boundingRect(contour)
                    
                    # Classify by size
                    if area > 20000:
                        vehicle_type = "truck"
                    elif area > 10000:
                        vehicle_type = "car"
                    else:
                        vehicle_type = "motorcycle"
                    
                    _, color, emoji = self.VEHICLE_CLASSES.get(
                        2 if vehicle_type == "car" else 3,
                        ("car", "#00FF00", "🚗")
                    )
                    
                    detections.append({
                        "type": vehicle_type,
                        "bbox": [x, y, x + w, y + h],
                        "confidence": 0.6,
                        "color": color,
                        "emoji": emoji,
                        "slot_size": self.SLOT_SIZES.get(vehicle_type, 1)
                    })
        except Exception as e:
            print(f"Fallback detection error: {e}")
        
        return detections
    
    def draw_overlay(self, frame: np.ndarray, detections: List[dict], info: dict) -> np.ndarray:
        """Draw professional HUD overlay on frame"""
        overlay = frame.copy()
        h, w = frame.shape[:2]
        
        # Draw detection boxes
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            color_hex = det.get("color", "#00FF00")
            
            # Convert hex to BGR
            color_bgr = tuple(int(color_hex.lstrip('#')[i:i+2], 16) for i in (4, 2, 0))
            
            # Draw box
            cv2.rectangle(overlay, (x1, y1), (x2, y2), color_bgr, 2)
            
            # Draw label
            label = f"{det['emoji']} {det['type'].upper()} {det['confidence']:.0%}"
            font_scale = 0.5
            thickness = 1
            (label_w, label_h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)
            
            cv2.rectangle(overlay, (x1, y1 - label_h - 10), (x1 + label_w + 10, y1), color_bgr, -1)
            cv2.putText(overlay, label, (x1 + 5, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
        
        # Draw top info bar
        cv2.rectangle(overlay, (0, 0), (w, 60), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, overlay)
        
        # Mode indicator
        mode = info.get("mode", "PARKING")
        mode_color = (0, 255, 136) if mode == "PARKING" else (0, 165, 255)
        cv2.putText(overlay, f"🎥 {mode} MODE", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, mode_color, 2)
        
        # Camera name
        cam_name = info.get("name", "USB Webcam")[:30]
        cv2.putText(overlay, cam_name, (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # Stats on right side
        if mode == "PARKING":
            total = info.get("total_slots", 0)
            occupied = info.get("occupied", 0)
            available = info.get("available", 0)
            
            stats_text = f"Available: {available}/{total}"
            cv2.putText(overlay, stats_text, (w - 180, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            occupancy = round((occupied / total) * 100) if total > 0 else 0
            occ_color = (0, 255, 0) if occupancy < 70 else (0, 165, 255) if occupancy < 90 else (0, 0, 255)
            cv2.putText(overlay, f"Occupancy: {occupancy}%", (w - 180, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, occ_color, 1)
        else:
            vehicle_count = len(detections)
            cv2.putText(overlay, f"Vehicles: {vehicle_count}", (w - 150, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        
        # LIVE indicator
        cv2.circle(overlay, (w - 20, 30), 8, (0, 0, 255), -1)
        cv2.putText(overlay, "LIVE", (w - 60, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
        
        # AI badge
        ai_text = "YOLOv8" if self.use_yolo else "OpenCV"
        cv2.putText(overlay, f"AI: {ai_text}", (w - 100, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 136), 1)
        
        # Timestamp
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(overlay, ts, (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
        
        return overlay


# ==================== WEBCAM MANAGER ====================

class WebcamManager:
    """Manages USB webcam devices and streaming"""
    
    def __init__(self):
        self.active_cameras: Dict[str, cv2.VideoCapture] = {}
        self.camera_threads: Dict[str, threading.Thread] = {}
        self.camera_running: Dict[str, bool] = {}
        self.latest_frames: Dict[str, bytes] = {}
        self.camera_info: Dict[str, dict] = {}
    
    def enumerate_devices(self) -> List[WebcamDevice]:
        """Find all available webcam devices"""
        devices = []
        
        # Try indices 0-5 for USB webcams
        for i in range(6):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)  # DirectShow for Windows
            
            if cap.isOpened():
                # Get device name if possible
                name = f"Camera {i}"
                
                # Try to get actual name (Windows specific)
                try:
                    backend = cap.getBackendName()
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    name = f"USB Camera {i} ({width}x{height})"
                except:
                    pass
                
                devices.append(WebcamDevice(index=i, name=name, available=True))
                cap.release()
            else:
                cap.release()
        
        if not devices:
            print("⚠️ No USB webcams found!")
        else:
            print(f"📷 Found {len(devices)} webcam(s):")
            for d in devices:
                print(f"   [{d.index}] {d.name}")
        
        return devices
    
    def start_camera(self, camera_id: str, device_index: int, mode: CameraMode, 
                     target_id: str, target_name: str, total_slots: int = 20) -> bool:
        """Start streaming from a webcam device"""
        if camera_id in self.active_cameras:
            print(f"⚠️ Camera {camera_id} already active")
            return False
        
        cap = cv2.VideoCapture(device_index, cv2.CAP_DSHOW)
        
        if not cap.isOpened():
            print(f"❌ Failed to open camera {device_index}")
            return False
        
        # Set camera properties for better quality and reduced lag
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)
        
        # Reduce buffer size to minimize latency (less lag)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        # Auto-focus and auto-exposure for varying distances
        cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
        
        self.active_cameras[camera_id] = cap
        self.camera_running[camera_id] = True
        self.camera_info[camera_id] = {
            "device_index": device_index,
            "mode": mode.value,
            "target_id": target_id,
            "target_name": target_name,
            "total_slots": total_slots,
            "started_at": datetime.now().isoformat()
        }
        
        print(f"✅ Camera {camera_id} started (Device {device_index}, Mode: {mode.value})")
        return True
    
    def stop_camera(self, camera_id: str) -> bool:
        """Stop a webcam stream"""
        if camera_id not in self.active_cameras:
            return False
        
        self.camera_running[camera_id] = False
        
        cap = self.active_cameras.pop(camera_id, None)
        if cap:
            cap.release()
        
        self.camera_info.pop(camera_id, None)
        self.latest_frames.pop(camera_id, None)
        
        print(f"⏹️ Camera {camera_id} stopped")
        return True
    
    def read_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """Read a single frame from camera"""
        if camera_id not in self.active_cameras:
            return None
        
        cap = self.active_cameras[camera_id]
        ret, frame = cap.read()
        
        if not ret:
            return None
        
        return frame
    
    def get_active_cameras(self) -> List[dict]:
        """Get list of active camera streams"""
        return [
            {"camera_id": cid, **info}
            for cid, info in self.camera_info.items()
        ]


# ==================== FASTAPI APP ====================

app = FastAPI(
    title="CityFlux Webcam Detection Server",
    description="USB Webcam support for Traffic & Parking AI Detection",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global instances
parking_ai = ParkingAI()
webcam_manager = WebcamManager()

# WebSocket connections
connected_dashboards: Set[WebSocket] = set()
connected_traffic_dashboards: Set[WebSocket] = set()

# Frame storage
latest_frames: Dict[str, bytes] = {}
latest_traffic_frames: Dict[str, bytes] = {}

# Parking data
parking_data: Dict[str, dict] = {}
traffic_data: Dict[str, dict] = {}


# ==================== FIREBASE HELPERS ====================

async def fetch_parking_areas():
    """Fetch parking areas from Firebase"""
    try:
        url = f"{FIRESTORE_URL}/parking?key={FIREBASE_CONFIG['apiKey']}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                areas = []
                
                for doc in data.get("documents", []):
                    doc_id = doc["name"].split("/")[-1]
                    fields = doc.get("fields", {})
                    
                    def get_val(f):
                        if not f:
                            return None
                        return f.get("stringValue") or f.get("integerValue") or f.get("booleanValue")
                    
                    areas.append({
                        "id": doc_id,
                        "name": get_val(fields.get("name")) or get_val(fields.get("address")) or doc_id,
                        "totalSlots": int(get_val(fields.get("totalSlots")) or 20),
                        "address": get_val(fields.get("address")) or ""
                    })
                
                return areas
    except Exception as e:
        print(f"Firebase fetch error: {e}")
    
    return []


async def fetch_traffic_cameras():
    """Fetch traffic cameras from Firebase"""
    try:
        url = f"{FIRESTORE_URL}/traffic-cameras?key={FIREBASE_CONFIG['apiKey']}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                cameras = []
                
                for doc in data.get("documents", []):
                    doc_id = doc["name"].split("/")[-1]
                    fields = doc.get("fields", {})
                    
                    def get_val(f):
                        if not f:
                            return None
                        return f.get("stringValue") or f.get("integerValue") or f.get("booleanValue")
                    
                    cameras.append({
                        "id": doc_id,
                        "name": get_val(fields.get("name")) or "Camera",
                        "location": get_val(fields.get("location")) or ""
                    })
                
                return cameras
    except Exception as e:
        print(f"Firebase fetch error: {e}")
    
    return []


async def update_parking_in_firebase(parking_id: str, available: int, occupied: int, vehicle_counts: dict):
    """Update parking status in Firebase"""
    try:
        url = f"{FIRESTORE_URL}/parking/{parking_id}?key={FIREBASE_CONFIG['apiKey']}&updateMask.fieldPaths=availableSlots&updateMask.fieldPaths=occupiedSlots&updateMask.fieldPaths=lastUpdated&updateMask.fieldPaths=cameraSource"
        
        payload = {
            "fields": {
                "availableSlots": {"integerValue": str(available)},
                "occupiedSlots": {"integerValue": str(occupied)},
                "lastUpdated": {"stringValue": datetime.now().isoformat()},
                "cameraSource": {"stringValue": "USB_WEBCAM"}
            }
        }
        
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.patch(url, json=payload)
    except Exception as e:
        print(f"Firebase update error: {e}")


# ==================== API ENDPOINTS ====================

@app.get("/")
async def root():
    return {"message": "CityFlux Webcam Detection Server", "version": "1.0.0"}


@app.get("/api/webcams")
async def list_webcams():
    """List available USB webcam devices"""
    devices = webcam_manager.enumerate_devices()
    return {
        "devices": [{"index": d.index, "name": d.name, "available": d.available} for d in devices],
        "count": len(devices)
    }


@app.get("/api/active-cameras")
async def list_active_cameras():
    """List currently active camera streams"""
    return {
        "cameras": webcam_manager.get_active_cameras(),
        "count": len(webcam_manager.active_cameras)
    }


@app.get("/api/parking-areas")
async def get_parking_areas():
    """Get parking areas from Firebase"""
    areas = await fetch_parking_areas()
    return {"parking_areas": areas, "count": len(areas)}


@app.get("/api/traffic-cameras")
async def get_traffic_cameras():
    """Get traffic cameras from Firebase"""
    cameras = await fetch_traffic_cameras()
    return {"cameras": cameras, "count": len(cameras)}


@app.post("/api/start-camera")
async def start_camera(
    device_index: int = Query(..., description="Webcam device index (0, 1, 2...)"),
    mode: str = Query(..., description="parking or traffic"),
    target_id: str = Query(..., description="Parking area ID or Traffic camera ID"),
    target_name: str = Query("", description="Name for display"),
    total_slots: int = Query(20, description="Total parking slots (for parking mode)")
):
    """Start webcam stream for detection"""
    camera_mode = CameraMode.PARKING if mode == "parking" else CameraMode.TRAFFIC
    camera_id = f"{mode}_{target_id}"
    
    success = webcam_manager.start_camera(
        camera_id=camera_id,
        device_index=device_index,
        mode=camera_mode,
        target_id=target_id,
        target_name=target_name,
        total_slots=total_slots
    )
    
    if success:
        return {"success": True, "camera_id": camera_id, "message": f"Camera started for {mode} detection"}
    else:
        raise HTTPException(status_code=400, detail="Failed to start camera")


@app.post("/api/stop-camera")
async def stop_camera(camera_id: str = Query(...)):
    """Stop a webcam stream"""
    success = webcam_manager.stop_camera(camera_id)
    return {"success": success, "camera_id": camera_id}


@app.get("/api/status")
async def server_status():
    """Get server status"""
    return {
        "status": "running",
        "ai_engine": "YOLOv8" if parking_ai.use_yolo else "OpenCV",
        "active_cameras": len(webcam_manager.active_cameras),
        "connected_dashboards": len(connected_dashboards),
        "timestamp": datetime.now().isoformat()
    }


# ==================== WEBCAM CONTROL PAGE ====================

WEBCAM_CONTROL_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🎥 CityFlux Webcam Control</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh;
            color: white;
            padding: 20px;
        }
        
        .header {
            text-align: center;
            margin-bottom: 30px;
            padding: 20px;
            background: rgba(0,0,0,0.3);
            border-radius: 15px;
        }
        
        .header h1 {
            font-size: 2em;
            background: linear-gradient(90deg, #00ff88, #00d4ff);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 10px;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .card {
            background: rgba(255,255,255,0.1);
            border-radius: 15px;
            padding: 20px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255,255,255,0.1);
        }
        
        .card h2 {
            color: #00ff88;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .form-group {
            margin-bottom: 15px;
        }
        
        .form-group label {
            display: block;
            margin-bottom: 5px;
            color: #888;
            font-size: 0.9em;
        }
        
        select, input {
            width: 100%;
            padding: 12px;
            border-radius: 8px;
            border: 2px solid #333;
            background: rgba(0,0,0,0.5);
            color: white;
            font-size: 1em;
        }
        
        select:focus, input:focus {
            border-color: #00ff88;
            outline: none;
        }
        
        .btn {
            padding: 15px 30px;
            border: none;
            border-radius: 10px;
            font-size: 1em;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
            width: 100%;
            margin-top: 10px;
        }
        
        .btn-primary {
            background: linear-gradient(135deg, #00ff88 0%, #00d4ff 100%);
            color: #000;
        }
        
        .btn-danger {
            background: linear-gradient(135deg, #ff4444 0%, #ff6b6b 100%);
            color: white;
        }
        
        .btn-secondary {
            background: linear-gradient(135deg, #ff6b00 0%, #ff0000 100%);
            color: white;
        }
        
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(0,0,0,0.3);
        }
        
        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            transform: none;
        }
        
        .video-container {
            position: relative;
            width: 100%;
            aspect-ratio: 16/9;
            background: #000;
            border-radius: 10px;
            overflow: hidden;
            margin-bottom: 15px;
        }
        
        .video-container img {
            width: 100%;
            height: 100%;
            object-fit: contain;
        }
        
        .status-badge {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: bold;
        }
        
        .status-badge.online {
            background: rgba(0, 255, 136, 0.2);
            color: #00ff88;
        }
        
        .status-badge.offline {
            background: rgba(255, 68, 68, 0.2);
            color: #ff4444;
        }
        
        .status-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            animation: pulse 1s infinite;
        }
        
        .status-dot.online { background: #00ff88; }
        .status-dot.offline { background: #ff4444; }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        
        .stats {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            margin-top: 15px;
        }
        
        .stat-item {
            text-align: center;
            padding: 10px;
            background: rgba(0,0,0,0.3);
            border-radius: 8px;
        }
        
        .stat-value {
            font-size: 1.5em;
            font-weight: bold;
            color: #00ff88;
        }
        
        .stat-label {
            font-size: 0.75em;
            color: #888;
            text-transform: uppercase;
        }
        
        .device-list {
            margin-top: 15px;
        }
        
        .device-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px;
            background: rgba(0,0,0,0.3);
            border-radius: 8px;
            margin-bottom: 8px;
        }
        
        .active-streams {
            margin-top: 20px;
        }
        
        .stream-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px;
            background: rgba(0,255,136,0.1);
            border-radius: 10px;
            margin-bottom: 10px;
            border-left: 4px solid #00ff88;
        }
        
        .stream-info h4 {
            margin-bottom: 5px;
        }
        
        .stream-info span {
            color: #888;
            font-size: 0.9em;
        }
        
        .tabs {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
        }
        
        .tab {
            padding: 10px 20px;
            border-radius: 8px;
            background: rgba(255,255,255,0.1);
            cursor: pointer;
            transition: all 0.3s;
        }
        
        .tab.active {
            background: #00ff88;
            color: #000;
        }
        
        .tab-content {
            display: none;
        }
        
        .tab-content.active {
            display: block;
        }
        
        #log {
            background: rgba(0,0,0,0.5);
            padding: 15px;
            border-radius: 10px;
            font-family: monospace;
            font-size: 0.85em;
            max-height: 200px;
            overflow-y: auto;
            margin-top: 15px;
        }
        
        .log-entry {
            padding: 3px 0;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        
        .log-entry.success { color: #00ff88; }
        .log-entry.error { color: #ff4444; }
        .log-entry.info { color: #00d4ff; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎥 CityFlux Webcam Control Center</h1>
            <p>USB Webcam AI Detection for Traffic & Parking</p>
            <div style="margin-top: 10px;">
                <span class="status-badge" id="serverStatus">
                    <span class="status-dot offline"></span>
                    Checking...
                </span>
            </div>
        </div>
        
        <div class="tabs">
            <div class="tab active" onclick="switchTab('parking')">🅿️ Parking Detection</div>
            <div class="tab" onclick="switchTab('traffic')">🚦 Traffic Detection</div>
        </div>
        
        <div class="grid">
            <!-- Webcam Devices -->
            <div class="card">
                <h2>📷 USB Webcam Devices</h2>
                <button class="btn btn-secondary" onclick="refreshDevices()">🔄 Refresh Devices</button>
                <div class="device-list" id="deviceList">
                    <p style="color: #888;">Click refresh to scan for webcams...</p>
                </div>
            </div>
            
            <!-- Parking Tab -->
            <div class="card tab-content active" id="parking-tab">
                <h2>🅿️ Parking Detection Setup</h2>
                <div class="form-group">
                    <label>Select Webcam Device</label>
                    <select id="parkingWebcam">
                        <option value="">-- Scan for devices first --</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Select Parking Area</label>
                    <select id="parkingArea">
                        <option value="">-- Loading... --</option>
                    </select>
                </div>
                <button class="btn btn-primary" onclick="startParkingDetection()" id="startParkingBtn">
                    ▶️ Start Parking Detection
                </button>
            </div>
            
            <!-- Traffic Tab -->
            <div class="card tab-content" id="traffic-tab">
                <h2>🚦 Traffic Detection Setup</h2>
                <div class="form-group">
                    <label>Select Webcam Device</label>
                    <select id="trafficWebcam">
                        <option value="">-- Scan for devices first --</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Select Traffic Camera Location</label>
                    <select id="trafficCamera">
                        <option value="">-- Loading... --</option>
                    </select>
                </div>
                <button class="btn btn-secondary" onclick="startTrafficDetection()" id="startTrafficBtn">
                    ▶️ Start Traffic Detection
                </button>
            </div>
        </div>
        
        <!-- Active Streams -->
        <div class="card">
            <h2>📡 Active Camera Streams</h2>
            <div class="active-streams" id="activeStreams">
                <p style="color: #888;">No active streams. Start a detection above.</p>
            </div>
        </div>
        
        <!-- Live Preview -->
        <div class="card" id="previewCard" style="display: none;">
            <h2>📺 Live Preview</h2>
            <div class="video-container">
                <img id="previewImg" src="" alt="Live Preview">
            </div>
            <div class="stats" id="liveStats">
                <div class="stat-item">
                    <div class="stat-value" id="vehicleCount">0</div>
                    <div class="stat-label">Vehicles</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value" id="availableSlots">-</div>
                    <div class="stat-label">Available</div>
                </div>
                <div class="stat-item">
                    <div class="stat-value" id="occupancy">0%</div>
                    <div class="stat-label">Occupancy</div>
                </div>
            </div>
            <button class="btn btn-danger" onclick="stopCurrentStream()" style="margin-top: 15px;">
                ⏹️ Stop Stream
            </button>
        </div>
        
        <!-- Log -->
        <div class="card">
            <h2>📋 Activity Log</h2>
            <div id="log"></div>
        </div>
    </div>
    
    <script>
        let ws = null;
        let currentStreamId = null;
        let parkingAreas = [];
        let trafficCameras = [];
        let webcamDevices = [];
        
        // Initialize
        document.addEventListener('DOMContentLoaded', () => {
            checkServerStatus();
            loadParkingAreas();
            loadTrafficCameras();
            refreshDevices();
            connectWebSocket();
            
            // Auto-refresh
            setInterval(checkServerStatus, 5000);
            setInterval(loadActiveStreams, 3000);
        });
        
        function log(message, type = 'info') {
            const logDiv = document.getElementById('log');
            const entry = document.createElement('div');
            entry.className = `log-entry ${type}`;
            entry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
            logDiv.insertBefore(entry, logDiv.firstChild);
            
            // Keep only last 50 entries
            while (logDiv.children.length > 50) {
                logDiv.removeChild(logDiv.lastChild);
            }
        }
        
        async function checkServerStatus() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                
                const badge = document.getElementById('serverStatus');
                badge.innerHTML = `<span class="status-dot online"></span> ${data.ai_engine} Ready`;
                badge.className = 'status-badge online';
            } catch (e) {
                const badge = document.getElementById('serverStatus');
                badge.innerHTML = `<span class="status-dot offline"></span> Offline`;
                badge.className = 'status-badge offline';
            }
        }
        
        async function refreshDevices() {
            log('Scanning for USB webcams...', 'info');
            try {
                const response = await fetch('/api/webcams');
                const data = await response.json();
                webcamDevices = data.devices || [];
                
                const deviceList = document.getElementById('deviceList');
                const parkingSelect = document.getElementById('parkingWebcam');
                const trafficSelect = document.getElementById('trafficWebcam');
                
                if (webcamDevices.length === 0) {
                    deviceList.innerHTML = '<p style="color: #ff4444;">⚠️ No USB webcams detected. Please connect a webcam and refresh.</p>';
                    parkingSelect.innerHTML = '<option value="">No webcams found</option>';
                    trafficSelect.innerHTML = '<option value="">No webcams found</option>';
                    log('No webcams found', 'error');
                    return;
                }
                
                deviceList.innerHTML = webcamDevices.map(d => `
                    <div class="device-item">
                        <span>📷 ${d.name}</span>
                        <span class="status-badge online">Index: ${d.index}</span>
                    </div>
                `).join('');
                
                const options = webcamDevices.map(d => 
                    `<option value="${d.index}">${d.name}</option>`
                ).join('');
                
                parkingSelect.innerHTML = '<option value="">-- Select Webcam --</option>' + options;
                trafficSelect.innerHTML = '<option value="">-- Select Webcam --</option>' + options;
                
                log(`Found ${webcamDevices.length} webcam(s)`, 'success');
            } catch (e) {
                log('Failed to scan webcams: ' + e.message, 'error');
            }
        }
        
        async function loadParkingAreas() {
            try {
                const response = await fetch('/api/parking-areas');
                const data = await response.json();
                parkingAreas = data.parking_areas || [];
                
                const select = document.getElementById('parkingArea');
                
                if (parkingAreas.length === 0) {
                    select.innerHTML = '<option value="">No parking areas found</option>';
                    return;
                }
                
                select.innerHTML = '<option value="">-- Select Parking Area --</option>' +
                    parkingAreas.map(p => 
                        `<option value="${p.id}" data-name="${p.name}" data-slots="${p.totalSlots}">${p.name} (${p.totalSlots} slots)</option>`
                    ).join('');
                
                log(`Loaded ${parkingAreas.length} parking areas`, 'success');
            } catch (e) {
                log('Failed to load parking areas', 'error');
            }
        }
        
        async function loadTrafficCameras() {
            try {
                const response = await fetch('/api/traffic-cameras');
                const data = await response.json();
                trafficCameras = data.cameras || [];
                
                const select = document.getElementById('trafficCamera');
                
                if (trafficCameras.length === 0) {
                    select.innerHTML = '<option value="">No traffic cameras found</option>';
                    return;
                }
                
                select.innerHTML = '<option value="">-- Select Traffic Camera --</option>' +
                    trafficCameras.map(c => 
                        `<option value="${c.id}" data-name="${c.name}">${c.name} - ${c.location || 'Unknown'}</option>`
                    ).join('');
                
                log(`Loaded ${trafficCameras.length} traffic cameras`, 'success');
            } catch (e) {
                log('Failed to load traffic cameras', 'error');
            }
        }
        
        async function loadActiveStreams() {
            try {
                const response = await fetch('/api/active-cameras');
                const data = await response.json();
                
                const container = document.getElementById('activeStreams');
                
                if (data.cameras.length === 0) {
                    container.innerHTML = '<p style="color: #888;">No active streams.</p>';
                    return;
                }
                
                container.innerHTML = data.cameras.map(c => `
                    <div class="stream-item">
                        <div class="stream-info">
                            <h4>${c.mode === 'parking' ? '🅿️' : '🚦'} ${c.target_name}</h4>
                            <span>Device ${c.device_index} | Started: ${new Date(c.started_at).toLocaleTimeString()}</span>
                        </div>
                        <button class="btn btn-danger" style="width: auto; padding: 8px 15px;" onclick="stopStream('${c.camera_id}')">
                            ⏹️ Stop
                        </button>
                    </div>
                `).join('');
            } catch (e) {
                // Ignore errors during polling
            }
        }
        
        async function startParkingDetection() {
            const webcamIndex = document.getElementById('parkingWebcam').value;
            const parkingSelect = document.getElementById('parkingArea');
            const parkingId = parkingSelect.value;
            const parkingName = parkingSelect.options[parkingSelect.selectedIndex]?.dataset?.name || '';
            const totalSlots = parkingSelect.options[parkingSelect.selectedIndex]?.dataset?.slots || 20;
            
            if (!webcamIndex || !parkingId) {
                alert('Please select both a webcam and parking area');
                return;
            }
            
            log(`Starting parking detection for ${parkingName}...`, 'info');
            
            try {
                const response = await fetch(`/api/start-camera?device_index=${webcamIndex}&mode=parking&target_id=${parkingId}&target_name=${encodeURIComponent(parkingName)}&total_slots=${totalSlots}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    log(`Parking detection started: ${parkingName}`, 'success');
                    currentStreamId = data.camera_id;
                    showPreview(data.camera_id);
                    loadActiveStreams();
                } else {
                    log('Failed to start parking detection', 'error');
                }
            } catch (e) {
                log('Error: ' + e.message, 'error');
            }
        }
        
        async function startTrafficDetection() {
            const webcamIndex = document.getElementById('trafficWebcam').value;
            const cameraSelect = document.getElementById('trafficCamera');
            const cameraId = cameraSelect.value;
            const cameraName = cameraSelect.options[cameraSelect.selectedIndex]?.dataset?.name || '';
            
            if (!webcamIndex || !cameraId) {
                alert('Please select both a webcam and traffic camera location');
                return;
            }
            
            log(`Starting traffic detection for ${cameraName}...`, 'info');
            
            try {
                const response = await fetch(`/api/start-camera?device_index=${webcamIndex}&mode=traffic&target_id=${cameraId}&target_name=${encodeURIComponent(cameraName)}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    log(`Traffic detection started: ${cameraName}`, 'success');
                    currentStreamId = data.camera_id;
                    showPreview(data.camera_id);
                    loadActiveStreams();
                } else {
                    log('Failed to start traffic detection', 'error');
                }
            } catch (e) {
                log('Error: ' + e.message, 'error');
            }
        }
        
        async function stopStream(cameraId) {
            try {
                const response = await fetch(`/api/stop-camera?camera_id=${cameraId}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    log(`Stream stopped: ${cameraId}`, 'success');
                    if (currentStreamId === cameraId) {
                        hidePreview();
                    }
                    loadActiveStreams();
                }
            } catch (e) {
                log('Error stopping stream: ' + e.message, 'error');
            }
        }
        
        function stopCurrentStream() {
            if (currentStreamId) {
                stopStream(currentStreamId);
            }
        }
        
        function showPreview(cameraId) {
            document.getElementById('previewCard').style.display = 'block';
            // Connect to MJPEG stream
            const isParking = cameraId.startsWith('parking_');
            const streamUrl = isParking ? `/stream/${cameraId}` : `/traffic-stream/${cameraId}`;
            document.getElementById('previewImg').src = streamUrl;
        }
        
        function hidePreview() {
            document.getElementById('previewCard').style.display = 'none';
            document.getElementById('previewImg').src = '';
            currentStreamId = null;
        }
        
        function connectWebSocket() {
            const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
            ws = new WebSocket(`${protocol}//${location.host}/ws/webcam-dashboard`);
            
            ws.onopen = () => {
                log('Dashboard connected', 'success');
            };
            
            ws.onmessage = (event) => {
                const data = JSON.parse(event.data);
                
                if (data.type === 'detection_update') {
                    document.getElementById('vehicleCount').textContent = data.vehicle_count || 0;
                    document.getElementById('availableSlots').textContent = data.available || '-';
                    document.getElementById('occupancy').textContent = (data.occupancy_rate || 0) + '%';
                }
            };
            
            ws.onclose = () => {
                log('Dashboard disconnected, reconnecting...', 'info');
                setTimeout(connectWebSocket, 3000);
            };
        }
        
        function switchTab(tabName) {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
            
            document.querySelector(`.tab:nth-child(${tabName === 'parking' ? 1 : 2})`).classList.add('active');
            document.getElementById(`${tabName}-tab`).classList.add('active');
        }
    </script>
</body>
</html>
"""

@app.get("/webcam", response_class=HTMLResponse)
async def webcam_control_page():
    """Webcam control panel page"""
    return HTMLResponse(content=WEBCAM_CONTROL_HTML)


# ==================== WEBSOCKET FOR DASHBOARD ====================

@app.websocket("/ws/webcam-dashboard")
async def webcam_dashboard_websocket(websocket: WebSocket):
    """Handle webcam dashboard connections"""
    await websocket.accept()
    connected_dashboards.add(websocket)
    
    print(f"📊 Webcam dashboard connected. Total: {len(connected_dashboards)}")
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        print("📊 Webcam dashboard disconnected")
    finally:
        connected_dashboards.discard(websocket)


# ==================== WEBCAM STREAM PROCESSOR ====================

async def process_webcam_frames():
    """Background task to process webcam frames with optimized performance"""
    while True:
        for camera_id, cap in list(webcam_manager.active_cameras.items()):
            if not webcam_manager.camera_running.get(camera_id, False):
                continue
            
            try:
                # Grab frame (non-blocking read for reduced latency)
                ret = cap.grab()
                if not ret:
                    continue
                
                # Retrieve the frame
                ret, frame = cap.retrieve()
                if not ret or frame is None:
                    continue
                
                info = webcam_manager.camera_info.get(camera_id, {})
                mode = info.get("mode", "parking")
                target_id = info.get("target_id", "")
                target_name = info.get("target_name", "Unknown")
                total_slots = info.get("total_slots", 20)
                
                # AI Detection
                detections = parking_ai.detect_vehicles(frame)
                
                # Calculate stats
                occupied_slots = 0
                vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                
                for det in detections:
                    v_type = det.get("type", "car")
                    slot_size = det.get("slot_size", 1)
                    occupied_slots += slot_size
                    if v_type in vehicle_counts:
                        vehicle_counts[v_type] += 1
                
                raw_occupied = int(min(total_slots, round(occupied_slots)))
                
                # Use smoothed count for stable display (reduces flickering)
                occupied = parking_ai.get_smoothed_count(camera_id, raw_occupied)
                occupied = min(occupied, total_slots)  # Ensure it doesn't exceed total
                available = max(0, total_slots - occupied)
                
                # Draw overlay
                overlay_info = {
                    "mode": mode.upper(),
                    "name": target_name,
                    "total_slots": total_slots,
                    "occupied": occupied,
                    "available": available
                }
                
                processed_frame = parking_ai.draw_overlay(frame, detections, overlay_info)
                
                # Encode frame with optimized quality (70 for speed, 85 for quality)
                _, buffer = cv2.imencode('.jpg', processed_frame, [
                    cv2.IMWRITE_JPEG_QUALITY, 75,
                    cv2.IMWRITE_JPEG_OPTIMIZE, 1
                ])
                frame_bytes = buffer.tobytes()
                
                # Store for MJPEG stream
                if mode == "parking":
                    latest_frames[camera_id] = frame_bytes
                else:
                    latest_traffic_frames[camera_id] = frame_bytes
                
                # Broadcast to dashboards
                update_data = {
                    "type": "detection_update",
                    "camera_id": camera_id,
                    "target_id": target_id,
                    "vehicle_count": len(detections),
                    "occupied": occupied,
                    "available": available,
                    "total_slots": total_slots,
                    "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                    "vehicle_counts": vehicle_counts,
                    "timestamp": datetime.now().isoformat()
                }
                
                for dashboard in list(connected_dashboards):
                    try:
                        await dashboard.send_json(update_data)
                    except:
                        connected_dashboards.discard(dashboard)
                
                # Update Firebase periodically
                if mode == "parking" and parking_ai.frame_count % 10 == 0:
                    await update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                
            except Exception as e:
                print(f"Frame processing error: {e}")
        
        await asyncio.sleep(0.033)  # ~30 FPS


# ==================== MJPEG STREAMS ====================

@app.get("/stream/{camera_id}")
async def video_stream(camera_id: str):
    """MJPEG stream for parking cameras"""
    async def generate():
        while True:
            if camera_id in latest_frames:
                frame = latest_frames[camera_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            await asyncio.sleep(0.033)
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


@app.get("/traffic-stream/{camera_id}")
async def traffic_video_stream(camera_id: str):
    """MJPEG stream for traffic cameras"""
    async def generate():
        while True:
            if camera_id in latest_traffic_frames:
                frame = latest_traffic_frames[camera_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            await asyncio.sleep(0.033)
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


# ==================== STARTUP ====================

@app.on_event("startup")
async def startup_event():
    """Start background tasks"""
    asyncio.create_task(process_webcam_frames())
    print("🎥 Webcam frame processor started")


# ==================== UTILITIES ====================

def get_local_ip() -> str:
    """Get local IP address"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "localhost"


# ==================== MAIN ====================

if __name__ == "__main__":
    import ipaddress
    
    ip = get_local_ip()
    
    print("\n" + "="*60)
    print("🎥 CityFlux USB Webcam Detection Server v1.0")
    print("="*60)
    print(f"🤖 AI Engine: {'YOLOv8' if parking_ai.use_yolo else 'OpenCV Fallback'}")
    print(f"🌐 Local IP: {ip}")
    print("="*60)
    
    # Enumerate webcams at startup
    print("\n📷 Scanning for USB webcams...")
    devices = webcam_manager.enumerate_devices()
    
    print(f"\n🖥️  WEBCAM CONTROL PANEL:")
    print(f"   http://{ip}:8001/webcam")
    print(f"\n📚 API DOCS:")
    print(f"   http://localhost:8001/docs")
    print("\n" + "="*60)
    print("⚡ Press Ctrl+C to stop the server")
    print("="*60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
