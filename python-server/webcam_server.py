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
- 🚗 ANPR (Automatic Number Plate Recognition) for traffic mode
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

# ==================== ANPR ENGINE IMPORT ====================

ANPR_AVAILABLE = False
anpr_pipeline = None

try:
    from anpr_engine import ANPRPipeline, ANPRConfig
    ANPR_AVAILABLE = True
    print("✅ ANPR Engine loaded successfully!")
except ImportError as e:
    print(f"⚠️ ANPR Engine not available: {e}")
    print("   Number plate recognition disabled. Run: pip install paddlepaddle paddleocr")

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
        self.history_size = 3  # Minimal smoothing for real-time response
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
    """Manages USB webcam devices and streaming - REAL-TIME optimized"""
    
    def __init__(self):
        self.active_cameras: Dict[str, cv2.VideoCapture] = {}
        self.camera_threads: Dict[str, threading.Thread] = {}
        self.camera_running: Dict[str, bool] = {}
        self.latest_frames: Dict[str, bytes] = {}
        self.camera_info: Dict[str, dict] = {}
        # ⚡ REAL-TIME: Store latest raw frames for instant access
        self.raw_frames: Dict[str, np.ndarray] = {}
        self.frame_locks: Dict[str, threading.Lock] = {}
    
    def _frame_grabber_thread(self, camera_id: str, cap: cv2.VideoCapture):
        """⚡ REAL-TIME: Dedicated thread to continuously grab latest frames (no buffering)"""        
        while self.camera_running.get(camera_id, False):
            try:
                # Continuously flush buffer to get most recent frame
                ret, frame = cap.read()
                if ret and frame is not None:
                    # Store raw frame with lock for thread safety
                    with self.frame_locks.get(camera_id, threading.Lock()):
                        self.raw_frames[camera_id] = frame.copy()
                        
            except Exception as e:
                pass
            # Minimal sleep - just to prevent 100% CPU usage
            time.sleep(0.001)
    
    def get_latest_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """⚡ REAL-TIME: Get the latest frame captured by the grabber thread"""
        if camera_id not in self.raw_frames:
            return None
        with self.frame_locks.get(camera_id, threading.Lock()):
            frame = self.raw_frames.get(camera_id)
            return frame.copy() if frame is not None else None
    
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
        
        # Set camera properties for REAL-TIME with minimal latency
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)
        
        # ⚡ CRITICAL: Minimize buffer for real-time (no frame delay)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        # ⚡ FOURCC codec for faster capture
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'))
        
        # Auto-focus and auto-exposure for varying distances
        cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
        
        # ⚡ Flush any stale frames in buffer
        for _ in range(5):
            cap.grab()
        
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
        
        # ⚡ REAL-TIME: Start dedicated frame grabber thread for minimal latency
        self.frame_locks[camera_id] = threading.Lock()
        grabber_thread = threading.Thread(
            target=self._frame_grabber_thread,
            args=(camera_id, cap),
            daemon=True
        )
        grabber_thread.start()
        self.camera_threads[camera_id] = grabber_thread
        
        print(f"✅ Camera {camera_id} started with REAL-TIME grabber (Device {device_index}, Mode: {mode.value})")
        return True
    
    def stop_camera(self, camera_id: str) -> bool:
        """Stop a webcam stream"""
        if camera_id not in self.active_cameras:
            return False
        
        self.camera_running[camera_id] = False
        
        # Wait for grabber thread to finish
        if camera_id in self.camera_threads:
            self.camera_threads[camera_id].join(timeout=1.0)
            del self.camera_threads[camera_id]
        
        cap = self.active_cameras.pop(camera_id, None)
        if cap:
            cap.release()
        
        self.camera_info.pop(camera_id, None)
        self.latest_frames.pop(camera_id, None)
        self.raw_frames.pop(camera_id, None)
        self.frame_locks.pop(camera_id, None)
        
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
    description="USB Webcam support for Traffic & Parking AI Detection with ANPR",
    version="2.0.0"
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

# Initialize ANPR Pipeline for traffic mode
if ANPR_AVAILABLE:
    try:
        anpr_config = ANPRConfig(
            vehicle_confidence=0.25,
            plate_confidence=0.3,
            use_paddle_ocr=True,
            use_easyocr=True,
            enable_tracking=True,
        )
        anpr_pipeline = ANPRPipeline(anpr_config)
        print("✅ ANPR Pipeline initialized for traffic mode")
    except Exception as e:
        print(f"⚠️ ANPR Pipeline init error: {e}")
        anpr_pipeline = None

# WebSocket connections
connected_dashboards: Set[WebSocket] = set()
connected_traffic_dashboards: Set[WebSocket] = set()

# Frame storage
latest_frames: Dict[str, bytes] = {}
latest_traffic_frames: Dict[str, bytes] = {}

# Parking data
parking_data: Dict[str, dict] = {}

# ANPR detected plates storage (for dashboard)
detected_plates: Dict[str, List[dict]] = {}  # camera_id -> list of recent plates
traffic_data: Dict[str, dict] = {}

# ==================== VIOLATION TRACKING ====================

# Track parking violations: parking_id -> {first_over_time, warning_sent, violation_saved}
violation_tracker: Dict[str, dict] = {}

# Grace period before capturing violation (10 seconds)
VIOLATION_GRACE_PERIOD = 10

# Stable count tracker - needs 3 consecutive over-capacity readings
stable_count_tracker: Dict[str, List[int]] = {}
STABLE_COUNT_THRESHOLD = 3  # Keep at 3 for good balance

# Minimum time between captures (2 minutes = 120 seconds)
MIN_CAPTURE_INTERVAL = 120

async def check_and_handle_violation(
    camera_id: str, 
    target_id: str, 
    target_name: str,
    vehicle_count: int, 
    total_slots: int, 
    frame: np.ndarray,
    detections: List[dict],
    recent_plates: List[dict]
):
    """
    Check if parking is over capacity and handle violations.
    - If vehicles > total_slots: Start 10-second timer
    - After 10 seconds: Capture evidence and save to Firebase
    - Minimum 2 minutes between successive captures
    """
    global violation_tracker, stable_count_tracker
    
    current_time = time.time()
    over_count = vehicle_count - total_slots
    
    # Initialize stable count tracker
    if target_id not in stable_count_tracker:
        stable_count_tracker[target_id] = []
    
    # Track over_count history for stability
    stable_count_tracker[target_id].append(over_count)
    if len(stable_count_tracker[target_id]) > STABLE_COUNT_THRESHOLD:
        stable_count_tracker[target_id].pop(0)
    
    # ✅ FIX: Check if MAJORITY of recent readings are over capacity
    # (Not all readings need exact same count, just need to be positive)
    # Initialize tracker for this parking FIRST
    if target_id not in violation_tracker:
        violation_tracker[target_id] = {
            "first_over_time": None,
            "warning_sent": False,
            "last_violation_time": 0,
            "violation_count": 0,
            "last_warning_broadcast": 0  # Track last time we sent warning to dashboard
        }
    
    tracker = violation_tracker[target_id]
    
    is_stable_over = False
    if len(stable_count_tracker[target_id]) >= STABLE_COUNT_THRESHOLD:
        over_readings = sum(1 for x in stable_count_tracker[target_id] if x > 0)
        # If 2 out of 3 readings are over, consider it stable
        is_stable_over = over_readings >= 2
        
        # DEBUG: Show detection stability
        if tracker.get("first_over_time") is None and is_stable_over:
            print(f"📊 Detection history: {stable_count_tracker[target_id]} → Stable over: {is_stable_over}")
        
    # Calculate average over_count for more stable value
    if is_stable_over:
        avg_over = sum(x for x in stable_count_tracker[target_id] if x > 0) / max(1, sum(1 for x in stable_count_tracker[target_id] if x > 0))
        over_count = int(avg_over)  # Use average for reporting
    
    if is_stable_over and over_count > 0:
        # VIOLATION: More vehicles than slots
        
        if tracker["first_over_time"] is None:
            # First detection of overcapacity - START TIMER
            tracker["first_over_time"] = current_time
            tracker["warning_sent"] = False
            tracker["last_warning_broadcast"] = current_time
            print(f"\n🚨 [{target_name}] VIOLATION STARTED! Over by {over_count} vehicles")
            print(f"   Grace period: 10 seconds | Next capture allowed in: {int(MIN_CAPTURE_INTERVAL - (current_time - tracker['last_violation_time']))}s\n")
            
            # Send warning via WebSocket (ONLY ONCE when violation starts)
            warning_data = {
                "type": "violation_warning",
                "target_id": target_id,
                "target_name": target_name,
                "vehicle_count": vehicle_count,
                "total_slots": total_slots,
                "over_count": over_count,
                "grace_remaining": VIOLATION_GRACE_PERIOD,
                "message": f"Parking over capacity by {over_count}! 10 seconds to remove vehicles.",
                "timestamp": datetime.now().isoformat()
            }
            
            for dashboard in list(connected_dashboards):
                try:
                    await dashboard.send_json(warning_data)
                except:
                    pass
        
        else:
            # Already tracking overcapacity
            elapsed = current_time - tracker["first_over_time"]
            grace_remaining = max(0, VIOLATION_GRACE_PERIOD - elapsed)
            
            if elapsed >= VIOLATION_GRACE_PERIOD:
                # Grace period expired - CHECK IF WE CAN CAPTURE
                
                time_since_last = current_time - tracker["last_violation_time"]
                
                # MAJOR FIX: Minimum 2 minutes (120s) between captures
                if time_since_last >= MIN_CAPTURE_INTERVAL:
                    print(f"\n📸 [{target_name}] CAPTURING VIOLATION! Over by {over_count} vehicles")
                    
                    # Capture evidence
                    success = await save_violation_to_firebase(
                        camera_id=camera_id,
                        target_id=target_id,
                        target_name=target_name,
                        vehicle_count=vehicle_count,
                        total_slots=total_slots,
                        over_count=over_count,
                        frame=frame,
                        detections=detections,
                        plates=recent_plates
                    )
                    
                    if success:
                        tracker["last_violation_time"] = current_time
                        tracker["violation_count"] += 1
                        
                        # DON'T reset timer - let it stay in violation state
                        # Only reset when actually back to normal capacity
                        
                        print(f"✅ Violation #{tracker['violation_count']} saved!")
                        print(f"   Next capture allowed in: {MIN_CAPTURE_INTERVAL} seconds\n")
                        
                        # Send violation alert to dashboard (ONLY ONCE when captured)
                        violation_alert = {
                            "type": "violation_captured",
                            "target_id": target_id,
                            "target_name": target_name,
                            "vehicle_count": vehicle_count,
                            "total_slots": total_slots,
                            "over_count": over_count,
                            "violation_number": tracker["violation_count"],
                            "message": f"🚨 VIOLATION: {over_count} extra vehicles captured!",
                            "timestamp": datetime.now().isoformat()
                        }
                        
                        for dashboard in list(connected_dashboards):
                            try:
                                await dashboard.send_json(violation_alert)
                            except:
                                pass
                else:
                    # Too soon to capture again - just log silently (only once per minute)
                    if int(time_since_last) % 60 == 0 and int(time_since_last) > 0:
                        wait_time = int(MIN_CAPTURE_INTERVAL - time_since_last)
                        print(f"⏳ [{target_name}] Still over capacity. Next capture in {wait_time}s")
            
            elif not tracker["warning_sent"] and elapsed >= 5:
                # 5 second warning (halfway point) - SEND ONLY ONCE
                tracker["warning_sent"] = True
                print(f"⏰ [{target_name}] 5 seconds remaining!")
                
                warning_data = {
                    "type": "violation_warning",
                    "target_id": target_id,
                    "target_name": target_name,
                    "over_count": over_count,
                    "grace_remaining": int(grace_remaining),
                    "message": f"⏰ 5 seconds remaining! {over_count} vehicles must leave.",
                    "timestamp": datetime.now().isoformat()
                }
                
                for dashboard in list(connected_dashboards):
                    try:
                        await dashboard.send_json(warning_data)
                    except:
                        pass
    
    else:
        # Within capacity OR not stable - reset tracker
        # ✅ FIX: Check if MAJORITY of readings are under/at capacity
        is_stable_under = False
        if len(stable_count_tracker[target_id]) >= STABLE_COUNT_THRESHOLD:
            under_readings = sum(1 for x in stable_count_tracker[target_id] if x <= 0)
            # If 2 out of 3 readings are under/at capacity, consider it cleared
            is_stable_under = under_readings >= 2
        
        if is_stable_under and tracker["first_over_time"] is not None:
            print(f"\n✅ [{target_name}] VIOLATION CLEARED - Back within capacity!\n")
            tracker["first_over_time"] = None
            tracker["warning_sent"] = False
            
            # Send cleared message (ONLY ONCE when state changes)
            cleared_data = {
                "type": "violation_cleared",
                "target_id": target_id,
                "target_name": target_name,
                "vehicle_count": vehicle_count,
                "total_slots": total_slots,
                "message": "✅ Parking within capacity",
                "timestamp": datetime.now().isoformat()
            }
            
            for dashboard in list(connected_dashboards):
                try:
                    await dashboard.send_json(cleared_data)
                except:
                    pass


async def save_violation_to_firebase(
    camera_id: str,
    target_id: str,
    target_name: str,
    vehicle_count: int,
    total_slots: int,
    over_count: int,
    frame: np.ndarray,
    detections: List[dict],
    plates: List[dict]
):
    """Save parking violation with evidence to Firebase"""
    try:
        # ✅ DRAW RED MARKERS ON DETECTED VEHICLES
        evidence_frame = frame.copy()
        
        # Draw red bounding boxes on all detected vehicles
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            confidence = det['confidence']
            vehicle_class = det['class']
            
            # Red box for vehicles
            cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
            
            # Red label with vehicle info
            label = f"{vehicle_class.upper()} {confidence:.0%}"
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            
            # Red background for label
            cv2.rectangle(
                evidence_frame,
                (x1, y1 - label_size[1] - 10),
                (x1 + label_size[0] + 10, y1),
                (0, 0, 255),
                -1
            )
            
            # White text
            cv2.putText(
                evidence_frame,
                label,
                (x1 + 5, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )
            
            # Add red marker dot on center of vehicle
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            cv2.circle(evidence_frame, (center_x, center_y), 8, (0, 0, 255), -1)
            cv2.circle(evidence_frame, (center_x, center_y), 12, (255, 255, 255), 2)
        
        # Add violation header overlay
        overlay = evidence_frame.copy()
        cv2.rectangle(overlay, (0, 0), (evidence_frame.shape[1], 80), (0, 0, 0), -1)
        evidence_frame = cv2.addWeighted(evidence_frame, 0.7, overlay, 0.3, 0)
        
        # Violation text
        violation_text = f"PARKING VIOLATION - {over_count} OVER CAPACITY"
        cv2.putText(
            evidence_frame,
            violation_text,
            (20, 40),
            cv2.FONT_HERSHEY_BOLD,
            1.2,
            (0, 0, 255),
            3
        )
        
        # Timestamp
        timestamp_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(
            evidence_frame,
            timestamp_text,
            (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )
        
        # Encode marked frame as base64 for storage
        _, buffer = cv2.imencode('.jpg', evidence_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        frame_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # Build violation document
        violation_data = {
            "fields": {
                "type": {"stringValue": "parking_violation"},
                "camera_id": {"stringValue": camera_id},
                "parking_id": {"stringValue": target_id},
                "parking_name": {"stringValue": target_name},
                "vehicle_count": {"integerValue": str(vehicle_count)},
                "total_slots": {"integerValue": str(total_slots)},
                "over_count": {"integerValue": str(over_count)},
                "timestamp": {"stringValue": datetime.now().isoformat()},
                "date": {"stringValue": datetime.now().strftime("%Y-%m-%d")},
                "time": {"stringValue": datetime.now().strftime("%H:%M:%S")},
                "status": {"stringValue": "pending"},  # pending, reviewed, resolved
                "evidence_image": {"stringValue": f"data:image/jpeg;base64,{frame_base64}"},
                "vehicle_details": {"stringValue": json.dumps([{
                    "type": d.get("type", "car"),
                    "confidence": round(d.get("confidence", 0) * 100, 1)
                } for d in detections[:10]])},  # First 10 vehicles
                "detected_plates": {"stringValue": json.dumps([{
                    "plate_number": p.get("plate_number", ""),
                    "confidence": round(p.get("confidence", 0) * 100, 1),
                    "vehicle_type": p.get("vehicle_type", "car")
                } for p in plates[:10]])},  # First 10 plates
            }
        }
        
        # Save to Firestore
        url = f"{FIRESTORE_URL}/parking-camera-violation?key={FIREBASE_CONFIG['apiKey']}"
        print(f"📤 Saving violation to Firebase...")
        print(f"   URL: {url}")
        print(f"   Data: vehicle_count={vehicle_count}, over_count={over_count}")
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=violation_data)
            
            if response.status_code in [200, 201]:
                print(f"✅ VIOLATION SAVED TO FIREBASE! {target_name} ({over_count} over)")
                print(f"   Response: {response.status_code}")
                return True
            else:
                print(f"❌ Failed to save violation: {response.status_code}")
                print(f"   Error: {response.text[:500]}")
                return False
                
    except Exception as e:
        print(f"❌ Error saving violation: {e}")
        import traceback
        traceback.print_exc()
        return False


# ==================== FIREBASE HELPERS ====================

async def fetch_parking_areas():
    """Fetch parking areas from Firebase"""
    try:
        url = f"{FIRESTORE_URL}/parking?key={FIREBASE_CONFIG['apiKey']}"
        print(f"🔥 Fetching from: {url}")
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            print(f"🔥 Response status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                areas = []
                documents = data.get("documents", [])
                print(f"🔥 Found {len(documents)} documents")
                
                for doc in documents:
                    doc_id = doc["name"].split("/")[-1]
                    fields = doc.get("fields", {})
                    
                    def get_val(f):
                        if not f:
                            return None
                        return f.get("stringValue") or f.get("integerValue") or f.get("booleanValue")
                    
                    area = {
                        "id": doc_id,
                        "name": get_val(fields.get("name")) or get_val(fields.get("address")) or doc_id,
                        "totalSlots": int(get_val(fields.get("totalSlots")) or 20),
                        "address": get_val(fields.get("address")) or ""
                    }
                    areas.append(area)
                    print(f"  ✓ {area['name']} ({area['totalSlots']} slots)")
                
                return areas
            else:
                print(f"❌ Firebase returned status {response.status_code}")
                print(f"Response: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Firebase fetch error: {e}")
        import traceback
        traceback.print_exc()
    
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


async def save_plate_detection_to_firebase(camera_id: str, plate_text: str, confidence: float, 
                                           vehicle_type: str, image_data: Optional[str] = None,
                                           location: str = "", mode: str = "traffic"):
    """Save detected number plate to Firebase for violation/traffic/parking records"""
    try:
        # Create a unique document ID
        doc_id = f"{plate_text}_{int(time.time())}"
        url = f"{FIRESTORE_URL}/plate-detections/{doc_id}?key={FIREBASE_CONFIG['apiKey']}"
        
        # Get camera info for location
        cam_info = webcam_manager.camera_info.get(camera_id, {})
        location = location or cam_info.get("target_name", "Unknown")
        mode = mode or cam_info.get("mode", "traffic")
        
        payload = {
            "fields": {
                "plateNumber": {"stringValue": plate_text},
                "confidence": {"doubleValue": confidence},
                "vehicleType": {"stringValue": vehicle_type},
                "cameraId": {"stringValue": camera_id},
                "location": {"stringValue": location},
                "mode": {"stringValue": mode},  # parking or traffic
                "detectedAt": {"stringValue": datetime.now().isoformat()},
                "source": {"stringValue": "ANPR_WEBCAM"}
            }
        }
        
        # Add image if provided (base64)
        if image_data:
            payload["fields"]["image"] = {"stringValue": image_data[:50000]}  # Limit size
        
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.patch(url, json=payload)
            if response.status_code in [200, 201]:
                print(f"🚗 Plate saved ({mode}): {plate_text} @ {location}")
    except Exception as e:
        print(f"Firebase plate save error: {e}")


# ==================== API ENDPOINTS ====================

@app.get("/")
async def root():
    return {"message": "CityFlux Webcam Detection Server with ANPR", "version": "2.0.0"}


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
    try:
        print("📍 Fetching parking areas...")
        areas = await fetch_parking_areas()
        print(f"📍 Found {len(areas)} parking areas")
        return {"parking_areas": areas, "count": len(areas)}
    except Exception as e:
        print(f"❌ Error in get_parking_areas: {e}")
        import traceback
        traceback.print_exc()
        return {"parking_areas": [], "count": 0, "error": str(e)}


@app.get("/api/traffic-cameras")
async def get_traffic_cameras():
    """Get traffic cameras from Firebase"""
    try:
        print("🚦 Fetching traffic cameras...")
        cameras = await fetch_traffic_cameras()
        print(f"🚦 Found {len(cameras)} traffic cameras")
        return {"cameras": cameras, "count": len(cameras)}
    except Exception as e:
        print(f"❌ Error in get_traffic_cameras: {e}")
        return {"cameras": [], "count": 0, "error": str(e)}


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
        "anpr_engine": "ANPR Active" if (ANPR_AVAILABLE and anpr_pipeline) else "ANPR Disabled",
        "active_cameras": len(webcam_manager.active_cameras),
        "connected_dashboards": len(connected_dashboards),
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/detected-plates")
async def get_detected_plates(camera_id: str = Query(None), limit: int = Query(50)):
    """Get recently detected number plates"""
    if camera_id:
        plates = detected_plates.get(camera_id, [])[-limit:]
    else:
        # Get all plates from all cameras
        all_plates = []
        for cam_id, plates_list in detected_plates.items():
            for plate in plates_list[-limit:]:
                plate_with_camera = {**plate, "camera_id": cam_id}
                all_plates.append(plate_with_camera)
        # Sort by timestamp (newest first)
        all_plates.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        plates = all_plates[:limit]
    
    return {
        "plates": plates,
        "count": len(plates),
        "anpr_status": "active" if (ANPR_AVAILABLE and anpr_pipeline) else "disabled"
    }


@app.get("/api/anpr-stats")
async def get_anpr_stats():
    """Get ANPR pipeline statistics"""
    if not ANPR_AVAILABLE or not anpr_pipeline:
        return {
            "status": "disabled",
            "message": "ANPR not available. Install: pip install paddlepaddle paddleocr"
        }
    
    return {
        "status": "active",
        "stats": anpr_pipeline.stats,
        "total_plates_detected": sum(len(p) for p in detected_plates.values())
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
            gap: 15px;
            margin-top: 20px;
            padding: 15px;
            background: linear-gradient(135deg, rgba(0,255,136,0.1) 0%, rgba(0,212,255,0.1) 100%);
            border-radius: 12px;
            border: 2px solid rgba(0,255,136,0.2);
        }
        
        .stat-item {
            text-align: center;
            padding: 15px;
            background: rgba(0,0,0,0.4);
            border-radius: 10px;
            border: 1px solid rgba(255,255,255,0.1);
            transition: all 0.3s;
        }
        
        .stat-item:hover {
            transform: translateY(-3px);
            border-color: rgba(0,255,136,0.5);
        }
        
        .stat-value {
            font-size: 2.5em;
            font-weight: bold;
            color: #00ff88;
            text-shadow: 0 0 10px rgba(0,255,136,0.5);
            transition: all 0.3s;
        }
        
        .stat-value.updating {
            animation: pulse 0.5s;
        }
        
        @keyframes pulse {
            0%, 100% { transform: scale(1); }
            50% { transform: scale(1.1); color: #00d4ff; }
        }
        
        .stat-label {
            font-size: 0.85em;
            color: #aaa;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-top: 8px;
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
                log('Loading parking areas...', 'info');
                const response = await fetch('/api/parking-areas');
                
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                }
                
                const data = await response.json();
                console.log('Parking areas data:', data);
                
                if (data.error) {
                    throw new Error(data.error);
                }
                
                parkingAreas = data.parking_areas || [];
                
                const select = document.getElementById('parkingArea');
                
                if (parkingAreas.length === 0) {
                    select.innerHTML = '<option value="">No parking areas found - Add parking areas in the dashboard</option>';
                    log('No parking areas configured', 'warning');
                    return;
                }
                
                select.innerHTML = '<option value="">-- Select Parking Area --</option>' +
                    parkingAreas.map(p => 
                        `<option value="${p.id}" data-name="${p.name}" data-slots="${p.totalSlots}">${p.name} (${p.totalSlots} slots)</option>`
                    ).join('');
                
                log(`Loaded ${parkingAreas.length} parking areas`, 'success');
            } catch (e) {
                console.error('Failed to load parking areas:', e);
                log('Failed to load parking areas: ' + e.message, 'error');
                const select = document.getElementById('parkingArea');
                select.innerHTML = '<option value="">Error loading parking areas</option>';
            }
        }
        
        async function loadTrafficCameras() {
            try {
                log('Loading traffic cameras...', 'info');
                const response = await fetch('/api/traffic-cameras');
                
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                }
                
                const data = await response.json();
                console.log('Traffic cameras data:', data);
                
                if (data.error) {
                    throw new Error(data.error);
                }
                
                trafficCameras = data.cameras || [];
                
                const select = document.getElementById('trafficCamera');
                
                if (trafficCameras.length === 0) {
                    select.innerHTML = '<option value="">No traffic cameras found - Add cameras in the dashboard</option>';
                    log('No traffic cameras configured', 'warning');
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
                console.log('WebSocket message:', data);
                
                // Handle detection updates (both parking_update and detection_update)
                if (data.type === 'detection_update' || data.type === 'parking_update') {
                    // Update vehicle count with animation
                    const vehicleCountEl = document.getElementById('vehicleCount');
                    vehicleCountEl.textContent = data.vehicle_count || 0;
                    vehicleCountEl.classList.add('updating');
                    setTimeout(() => vehicleCountEl.classList.remove('updating'), 500);
                    
                    // Update available slots (parking mode only)
                    const availableEl = document.getElementById('availableSlots');
                    if (data.available !== undefined) {
                        availableEl.textContent = data.available;
                        availableEl.classList.add('updating');
                        setTimeout(() => availableEl.classList.remove('updating'), 500);
                    } else {
                        availableEl.textContent = '-';
                    }
                    
                    // Update occupancy percentage
                    const occupancy = data.occupancy_rate || 0;
                    const occupancyEl = document.getElementById('occupancy');
                    occupancyEl.textContent = occupancy + '%';
                    occupancyEl.classList.add('updating');
                    setTimeout(() => occupancyEl.classList.remove('updating'), 500);
                    
                    // Color code based on occupancy
                    if (occupancy > 90) {
                        occupancyEl.style.color = '#ff4444';
                    } else if (occupancy > 70) {
                        occupancyEl.style.color = '#ffaa00';
                    } else {
                        occupancyEl.style.color = '#00ff88';
                    }
                    
                    // Show violation warning if over capacity
                    if (data.is_violation) {
                        log(`⚠️ VIOLATION: ${data.over_count} vehicles over capacity!`, 'error');
                    }
                }
                
                // Handle violation warnings
                else if (data.type === 'violation_warning') {
                    log(`⚠️ ${data.message} (${data.grace_remaining}s remaining)`, 'error');
                }
                
                // Handle violation captured
                else if (data.type === 'violation_captured') {
                    log(`🚨 ${data.message}`, 'error');
                }
                
                // Handle violation cleared
                else if (data.type === 'violation_cleared') {
                    log(`✅ ${data.message}`, 'success');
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
    """Background task to process webcam frames with ANPR for both modes - OPTIMIZED"""
    global detected_plates
    
    while True:
        for camera_id in list(webcam_manager.active_cameras.keys()):
            if not webcam_manager.camera_running.get(camera_id, False):
                continue
            
            try:
                # ⚡ Get latest frame from grabber thread (always fresh)
                frame = webcam_manager.get_latest_frame(camera_id)
                if frame is None:
                    continue
                
                info = webcam_manager.camera_info.get(camera_id, {})
                mode = info.get("mode", "parking")
                target_id = info.get("target_id", "")
                target_name = info.get("target_name", "Unknown")
                total_slots = info.get("total_slots", 20)
                
                # ==================== ANPR ENABLED FOR BOTH MODES ====================
                if ANPR_AVAILABLE and anpr_pipeline:
                    # Use ANPR pipeline for vehicle + plate detection
                    anpr_result = anpr_pipeline.process_frame(frame)
                    
                    # Extract vehicle and plate data
                    detections = []
                    new_plates = []
                    vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                    occupied_slots = 0
                    
                    for vehicle in anpr_result['vehicles']:
                        v_type = vehicle.get('type', 'car')
                        if v_type in vehicle_counts:
                            vehicle_counts[v_type] += 1
                        
                        # Calculate slot size for parking
                        slot_size = 1
                        if v_type in ['motorcycle', 'bicycle']:
                            slot_size = 0.5
                        elif v_type in ['bus', 'truck']:
                            slot_size = 2
                        occupied_slots += slot_size
                        
                        det = {
                            "type": v_type,
                            "bbox": vehicle['bbox'],
                            "confidence": vehicle['confidence'],
                            "color": "#00FF00" if v_type == "car" else "#FFFF00" if v_type == "motorcycle" else "#FF8800",
                            "emoji": "🚗" if v_type == "car" else "🏍️" if v_type == "motorcycle" else "🚛",
                            "slot_size": slot_size
                        }
                        detections.append(det)
                        
                        # If plate detected, add to new plates
                        if vehicle.get('plate') and vehicle['plate'].get('text'):
                            plate_info = {
                                "plate_number": vehicle['plate']['text'],
                                "confidence": vehicle['plate']['confidence'],
                                "valid": vehicle['plate'].get('valid', False),
                                "vehicle_type": v_type,
                                "mode": mode,
                                "location": target_name,
                                "timestamp": datetime.now().isoformat()
                            }
                            new_plates.append(plate_info)
                            
                            # Save valid plates to Firebase
                            if vehicle['plate'].get('valid') and vehicle['plate']['confidence'] > 0.7:
                                if parking_ai.frame_count % 150 == 0:  # ~every 5 sec at 30fps
                                    await save_plate_detection_to_firebase(
                                        camera_id=camera_id,
                                        plate_text=vehicle['plate']['text'],
                                        confidence=vehicle['plate']['confidence'],
                                        vehicle_type=v_type
                                    )
                    
                    # Store detected plates
                    if camera_id not in detected_plates:
                        detected_plates[camera_id] = []
                    detected_plates[camera_id].extend(new_plates)
                    detected_plates[camera_id] = detected_plates[camera_id][-100:]  # Keep last 100
                    
                    # Calculate parking stats
                    raw_occupied = int(min(total_slots, round(occupied_slots)))
                    occupied = parking_ai.get_smoothed_count(camera_id, raw_occupied)
                    
                    # For violation check, use ACTUAL vehicle count (not capped)
                    actual_vehicle_count = len(detections)
                    
                    # ====== VIOLATION CHECK FOR PARKING MODE ======
                    if mode == "parking" and actual_vehicle_count > total_slots:
                        await check_and_handle_violation(
                            camera_id=camera_id,
                            target_id=target_id,
                            target_name=target_name,
                            vehicle_count=actual_vehicle_count,
                            total_slots=total_slots,
                            frame=frame.copy(),
                            detections=detections,
                            recent_plates=new_plates
                        )
                    elif mode == "parking":
                        # Clear violation if within capacity
                        await check_and_handle_violation(
                            camera_id=camera_id,
                            target_id=target_id,
                            target_name=target_name,
                            vehicle_count=actual_vehicle_count,
                            total_slots=total_slots,
                            frame=frame,
                            detections=detections,
                            recent_plates=new_plates
                        )
                    
                    # Cap occupied for display
                    occupied = min(occupied, total_slots)
                    available = max(0, total_slots - occupied)
                    
                    # Get ANPR annotated frame and add parking overlay if in parking mode
                    if mode == "parking":
                        processed_frame = anpr_result['annotated_frame']
                        # Add parking stats to the ANPR frame
                        h, w = processed_frame.shape[:2]
                        
                        # Bottom parking stats bar
                        overlay = processed_frame.copy()
                        cv2.rectangle(overlay, (0, h - 60), (w, h), (20, 20, 30), -1)
                        cv2.addWeighted(overlay, 0.85, processed_frame, 0.15, 0, processed_frame)
                        
                        # Parking stats
                        cv2.putText(processed_frame, f"PARKING: {target_name}", (15, h - 40),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                        
                        # Available (Green)
                        cv2.rectangle(processed_frame, (15, h - 30), (30, h - 15), (0, 255, 0), -1)
                        cv2.putText(processed_frame, f"Available: {available}/{total_slots}", (35, h - 18),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                        
                        # VIOLATION WARNING if over capacity
                        if actual_vehicle_count > total_slots:
                            over_count = actual_vehicle_count - total_slots
                            cv2.rectangle(overlay, (0, 0), (w, 40), (0, 0, 200), -1)
                            cv2.addWeighted(overlay, 0.8, processed_frame, 0.2, 0, processed_frame)
                            cv2.putText(processed_frame, f"⚠️ VIOLATION: {over_count} EXTRA VEHICLES!", (15, 28),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                        
                        # Occupancy percentage
                        occupancy_pct = round((actual_vehicle_count / total_slots) * 100) if total_slots > 0 else 0
                        pct_color = (0, 255, 0) if occupancy_pct < 70 else (0, 255, 255) if occupancy_pct < 90 else (0, 0, 255)
                        cv2.putText(processed_frame, f"{occupancy_pct}% FULL", (w - 120, h - 18),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, pct_color, 2)
                        
                        # Plates detected indicator
                        if new_plates:
                            cv2.putText(processed_frame, f"🚗 Plates: {len(new_plates)}", (w - 250, h - 18),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
                    else:
                        processed_frame = anpr_result['annotated_frame']
                    
                    # Check violation status
                    is_violation = actual_vehicle_count > total_slots
                    over_count = max(0, actual_vehicle_count - total_slots)
                    
                    # Build update data
                    update_data = {
                        "type": "parking_update" if mode == "parking" else "traffic_update",
                        "camera_id": camera_id,
                        "target_id": target_id,
                        "mode": mode,
                        "vehicle_count": actual_vehicle_count,
                        "vehicle_counts": vehicle_counts,
                        "occupied": occupied,
                        "available": available,
                        "total_slots": total_slots,
                        "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                        "plates_detected": len(new_plates),
                        "recent_plates": new_plates[-5:],  # Last 5 plates
                        "anpr_active": True,
                        "is_violation": is_violation,
                        "over_count": over_count,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    # Update Firebase for parking (reduced frequency to save resources)
                    if mode == "parking" and parking_ai.frame_count % 10 == 0:
                        await update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                    
                else:
                    # ==================== FALLBACK: NO ANPR (Original parking detection) ====================
                    detections = parking_ai.detect_vehicles(frame)
                    
                    occupied_slots = 0
                    vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                    
                    for det in detections:
                        v_type = det.get("type", "car")
                        slot_size = det.get("slot_size", 1)
                        occupied_slots += slot_size
                        if v_type in vehicle_counts:
                            vehicle_counts[v_type] += 1
                    
                    # Actual vehicle count (for violation checking)
                    actual_vehicle_count = len(detections)
                    
                    raw_occupied = int(min(total_slots, round(occupied_slots)))
                    occupied = parking_ai.get_smoothed_count(camera_id, raw_occupied)
                    
                    # ====== VIOLATION CHECK FOR PARKING MODE (fallback) ======
                    if mode == "parking":
                        await check_and_handle_violation(
                            camera_id=camera_id,
                            target_id=target_id,
                            target_name=target_name,
                            vehicle_count=actual_vehicle_count,
                            total_slots=total_slots,
                            frame=frame.copy(),
                            detections=detections,
                            recent_plates=[]  # No plates in fallback mode
                        )
                    
                    occupied = min(occupied, total_slots)
                    available = max(0, total_slots - occupied)
                    
                    # Check violation status
                    is_violation = actual_vehicle_count > total_slots
                    over_count = max(0, actual_vehicle_count - total_slots)
                    
                    overlay_info = {
                        "mode": mode.upper(),
                        "name": target_name,
                        "total_slots": total_slots,
                        "occupied": occupied,
                        "available": available,
                        "is_violation": is_violation,
                        "over_count": over_count
                    }
                    
                    processed_frame = parking_ai.draw_overlay(frame, detections, overlay_info)
                    
                    # Draw violation warning if over capacity
                    if is_violation:
                        h, w = processed_frame.shape[:2]
                        overlay = processed_frame.copy()
                        cv2.rectangle(overlay, (0, 0), (w, 40), (0, 0, 200), -1)
                        cv2.addWeighted(overlay, 0.8, processed_frame, 0.2, 0, processed_frame)
                        cv2.putText(processed_frame, f"⚠️ VIOLATION: {over_count} EXTRA VEHICLES!", (15, 28),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    
                    update_data = {
                        "type": "detection_update",
                        "camera_id": camera_id,
                        "target_id": target_id,
                        "mode": mode,
                        "vehicle_count": actual_vehicle_count,
                        "occupied": occupied,
                        "available": available,
                        "total_slots": total_slots,
                        "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                        "vehicle_counts": vehicle_counts,
                        "plates_detected": 0,
                        "recent_plates": [],
                        "anpr_active": False,
                        "is_violation": is_violation,
                        "over_count": over_count,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    if mode == "parking" and parking_ai.frame_count % 10 == 0:
                        await update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                
                # ⚡ REAL-TIME: Encode and store processed frame with all original features
                _, buffer = cv2.imencode('.jpg', processed_frame, [
                    cv2.IMWRITE_JPEG_QUALITY, 85,  # Good quality for clear detection boxes
                    cv2.IMWRITE_JPEG_OPTIMIZE, 0   # Fast encoding
                ])
                frame_bytes = buffer.tobytes()
                
                # Store for MJPEG streaming 
                if mode == "parking":
                    latest_frames[target_id] = frame_bytes
                    latest_frames[camera_id] = frame_bytes
                    if parking_ai.frame_count % 30 == 0:
                        print(f"📹 Parking stream: {target_name} ({target_id}), Vehicles: {actual_vehicle_count}")
                else:
                    latest_traffic_frames[target_id] = frame_bytes
                    latest_traffic_frames[camera_id] = frame_bytes
                    if parking_ai.frame_count % 30 == 0:
                        print(f"🚦 Traffic stream: {target_name} ({target_id}), Vehicles: {actual_vehicle_count}")
                
                # Broadcast to dashboards
                for dashboard in list(connected_dashboards):
                    try:
                        await dashboard.send_json(update_data)
                    except:
                        connected_dashboards.discard(dashboard)
                
            except Exception as e:
                print(f"Frame processing error: {e}")
        
        # ⚡ OPTIMIZED: Faster processing loop for real-time response
        await asyncio.sleep(0.02)  # 50 FPS processing


# ==================== MJPEG STREAMS ====================

@app.get("/stream/{camera_id}")
async def video_stream(camera_id: str):
    """MJPEG stream for parking cameras - OPTIMIZED FOR SPEED"""
    print(f"📺 Stream requested for parking camera: {camera_id}")
    
    async def generate():
        frame_count = 0
        while True:
            if camera_id in latest_frames:
                frame = latest_frames[camera_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
                frame_count += 1
                if frame_count == 1:
                    print(f"✅ Streaming parking camera {camera_id}")
            else:
                if frame_count == 0:
                    print(f"⏳ Waiting for frames from camera {camera_id}...")
                    frame_count = -1
            # ⚡ FAST polling for smooth video
            await asyncio.sleep(0.01)  # 100 FPS max
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


@app.get("/traffic-stream/{camera_id}")
async def traffic_video_stream(camera_id: str):
    """MJPEG stream for traffic cameras - OPTIMIZED FOR SPEED"""
    print(f"📺 Stream requested for traffic camera: {camera_id}")
    
    async def generate():
        frame_count = 0
        while True:
            if camera_id in latest_traffic_frames:
                frame = latest_traffic_frames[camera_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
                frame_count += 1
                if frame_count == 1:
                    print(f"✅ Streaming traffic camera {camera_id}")
            else:
                if frame_count == 0:
                    print(f"⏳ Waiting for frames from traffic camera {camera_id}...")
                    frame_count = -1
            # ⚡ FAST polling
            await asyncio.sleep(0.01)  # 100 FPS max
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


# ==================== API STATUS ====================

@app.get("/api/status")
async def api_status():
    """Return server status for frontend health checks"""
    active_parking = len([k for k in latest_frames.keys()])
    active_traffic = len([k for k in latest_traffic_frames.keys()])
    
    return {
        "status": "running",
        "server": "webcam_server",
        "port": 8001,
        "active_cameras": active_parking + active_traffic,
        "parking_cameras": active_parking,
        "traffic_cameras": active_traffic,
        "anpr_engine": "ANPR Active" if anpr_pipeline else "ANPR Not Available",
        "websocket": "/ws/webcam-dashboard",
        "violations_tracking": len(violation_tracker),
        "endpoints": {
            "parking_stream": "/stream/{camera_id}",
            "traffic_stream": "/traffic-stream/{camera_id}",
            "detected_plates": "/api/detected-plates",
            "violations": "/api/violations",
            "anpr_stats": "/api/anpr-stats"
        }
    }


@app.get("/api/violations")
async def get_violations(parking_id: str = None, limit: int = 50):
    """Fetch parking violations from Firebase"""
    try:
        url = f"{FIRESTORE_URL}/parking-camera-violation?key={FIREBASE_CONFIG['apiKey']}&orderBy=timestamp&pageSize={limit}"
        
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                violations = []
                
                for doc in data.get("documents", []):
                    doc_id = doc["name"].split("/")[-1]
                    fields = doc.get("fields", {})
                    
                    def get_val(f):
                        if not f:
                            return None
                        return f.get("stringValue") or f.get("integerValue") or f.get("booleanValue")
                    
                    violation = {
                        "id": doc_id,
                        "parking_id": get_val(fields.get("parking_id")),
                        "parking_name": get_val(fields.get("parking_name")),
                        "vehicle_count": int(get_val(fields.get("vehicle_count")) or 0),
                        "total_slots": int(get_val(fields.get("total_slots")) or 0),
                        "over_count": int(get_val(fields.get("over_count")) or 0),
                        "timestamp": get_val(fields.get("timestamp")),
                        "date": get_val(fields.get("date")),
                        "time": get_val(fields.get("time")),
                        "status": get_val(fields.get("status")),
                        "evidence_image": get_val(fields.get("evidence_image")),
                        "detected_plates": json.loads(get_val(fields.get("detected_plates")) or "[]"),
                        "vehicle_details": json.loads(get_val(fields.get("vehicle_details")) or "[]")
                    }
                    
                    # Filter by parking_id if specified
                    if parking_id is None or violation["parking_id"] == parking_id:
                        violations.append(violation)
                
                return {"violations": violations, "count": len(violations)}
            else:
                return {"violations": [], "count": 0, "error": "Failed to fetch"}
                
    except Exception as e:
        print(f"Error fetching violations: {e}")
        return {"violations": [], "count": 0, "error": str(e)}


@app.get("/api/violation-status")
async def get_violation_status():
    """Get current violation tracking status for all parking areas"""
    status = {}
    current_time = time.time()
    
    for parking_id, tracker in violation_tracker.items():
        if tracker["first_over_time"] is not None:
            elapsed = current_time - tracker["first_over_time"]
            grace_remaining = max(0, VIOLATION_GRACE_PERIOD - elapsed)
            
            status[parking_id] = {
                "is_over_capacity": True,
                "seconds_over": round(elapsed),
                "grace_remaining": round(grace_remaining),
                "violation_count": tracker["violation_count"],
                "last_violation": tracker["last_violation_time"]
            }
        else:
            status[parking_id] = {
                "is_over_capacity": False,
                "violation_count": tracker["violation_count"]
            }
    
    return {"tracking": status}


@app.get("/api/test-violation-save")
async def test_violation_save():
    """TEST: Save a dummy violation to Firebase to verify connection"""
    try:
        print("🧪 TESTING: Saving test violation to Firebase...")
        
        # Create a simple test image (red rectangle)
        test_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.rectangle(test_frame, (100, 100), (540, 380), (0, 0, 255), 3)
        cv2.putText(test_frame, "TEST VIOLATION", (180, 250), 
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
        
        # Save test violation
        result = await save_violation_to_firebase(
            camera_id="test-camera",
            target_id="test-parking",
            target_name="Test Parking Area",
            vehicle_count=10,
            total_slots=5,
            over_count=5,
            frame=test_frame,
            detections=[
                {"bbox": [100, 100, 200, 200], "confidence": 0.95, "class": "car"},
                {"bbox": [300, 100, 400, 200], "confidence": 0.90, "class": "car"}
            ],
            plates=[
                {"plate_number": "MH12TEST001", "confidence": 0.92, "vehicle_type": "car"}
            ]
        )
        
        if result:
            return {
                "success": True,
                "message": "✅ Test violation saved to Firebase successfully!",
                "collection": "parking-camera-violation"
            }
        else:
            return {
                "success": False,
                "message": "❌ Failed to save test violation to Firebase"
            }
            
    except Exception as e:
        return {
            "success": False,
            "message": f"❌ Error: {str(e)}"
        }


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
    print("🎥 CityFlux USB Webcam Detection Server v2.0")
    print("   with ANPR (Automatic Number Plate Recognition)")
    print("="*60)
    print(f"🤖 Vehicle Detection: {'YOLOv8' if parking_ai.use_yolo else 'OpenCV Fallback'}")
    print(f"🚗 ANPR Engine: {'Active (PaddleOCR + EasyOCR)' if (ANPR_AVAILABLE and anpr_pipeline) else '❌ Disabled'}")
    if not ANPR_AVAILABLE:
        print("   └─ Install: pip install paddlepaddle paddleocr")
    print(f"🌐 Local IP: {ip}")
    print("="*60)
    
    # Enumerate webcams at startup
    print("\n📷 Scanning for USB webcams...")
    devices = webcam_manager.enumerate_devices()
    
    print(f"\n🖥️  WEBCAM CONTROL PANEL:")
    print(f"   http://{ip}:8001/webcam")
    print(f"\n🚗 ANPR API ENDPOINTS:")
    print(f"   GET /api/detected-plates - Recent plate detections")
    print(f"   GET /api/anpr-stats      - ANPR statistics")
    print(f"\n📚 API DOCS:")
    print(f"   http://localhost:8001/docs")
    print("\n" + "="*60)
    print("⚡ Press Ctrl+C to stop the server")
    print("="*60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
