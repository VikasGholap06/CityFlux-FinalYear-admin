"""
🚀 CityFlux AI Parking Surveillance System v3.0
================================================
Next-Level Real-Time Vehicle Detection with YOLOv8
Mobile Camera → AI Processing → Live Dashboard → Firebase Update

Features:
- Select parking area from dropdown (fetched from Firebase)
- YOLOv8 vehicle detection (cars, bikes, trucks, buses)
- Real-time slot occupancy tracking
- Updates parking area in Firebase automatically
- Professional HUD overlay
- WebSocket live streaming to dashboard

Run: python server.py
"""

import asyncio
import base64
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Optional
from dataclasses import dataclass
from enum import Enum

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import httpx  # For Firebase REST API


# ==================== USB WEBCAM SUPPORT ====================

class CameraMode(Enum):
    PARKING = "parking"
    TRAFFIC = "traffic"

@dataclass
class WebcamDevice:
    index: int
    name: str
    available: bool

class WebcamManager:
    """Manages USB webcam devices for direct detection"""
    
    def __init__(self):
        self.active_cameras: Dict[str, cv2.VideoCapture] = {}
        self.camera_running: Dict[str, bool] = {}
        self.camera_info: Dict[str, dict] = {}
    
    def enumerate_devices(self) -> List[WebcamDevice]:
        """Find all available webcam devices"""
        devices = []
        
        for i in range(6):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            
            if cap.isOpened():
                try:
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    name = f"USB Camera {i} ({width}x{height})"
                except:
                    name = f"Camera {i}"
                
                devices.append(WebcamDevice(index=i, name=name, available=True))
                cap.release()
            else:
                cap.release()
        
        return devices
    
    def start_camera(self, camera_id: str, device_index: int, mode: CameraMode,
                     target_id: str, target_name: str, total_slots: int = 20) -> bool:
        """Start streaming from a webcam"""
        if camera_id in self.active_cameras:
            print(f"⚠️ Camera {camera_id} already active")
            return False
        
        # Check if this device is already in use by another camera_id
        for cid, info in self.camera_info.items():
            if info.get("device_index") == device_index:
                print(f"⚠️ Device {device_index} already in use by {cid}")
                # Allow same device for different modes
                # return False
        
        cap = cv2.VideoCapture(device_index, cv2.CAP_DSHOW)
        
        if not cap.isOpened():
            print(f"❌ Failed to open camera device {device_index}")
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
        
        print(f"✅ USB Webcam started: {camera_id} (Device {device_index}, Mode: {mode.value})")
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
        print(f"⏹️ USB Webcam stopped: {camera_id}")
        return True
    
    def read_frame(self, camera_id: str) -> Optional[np.ndarray]:
        """Read a single frame"""
        if camera_id not in self.active_cameras:
            return None
        
        ret, frame = self.active_cameras[camera_id].read()
        return frame if ret else None
    
    def get_active_cameras(self) -> List[dict]:
        """Get list of active camera streams"""
        return [{"camera_id": cid, **info} for cid, info in self.camera_info.items()]

# Global webcam manager
webcam_manager = WebcamManager()

# ==================== FIREBASE CONFIG ====================

# Firebase project config (same as frontend)
FIREBASE_CONFIG = {
    "apiKey": "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
    "projectId": "cityflux-1adab",
    "databaseURL": "https://cityflux-1adab-default-rtdb.firebaseio.com"
}

FIRESTORE_URL = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_CONFIG['projectId']}/databases/(default)/documents"

async def fetch_traffic_cameras_from_firebase():
    """Fetch traffic cameras from Firebase using REST API"""
    try:
        # Add API key to request
        url = f"{FIRESTORE_URL}/traffic-cameras?key={FIREBASE_CONFIG['apiKey']}"
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            
            print(f"🔍 Firebase traffic cameras response status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                cameras = []
                
                print(f"📦 Raw Firebase traffic camera data: {data}")
                
                for doc in data.get("documents", []):
                    try:
                        doc_id = doc["name"].split("/")[-1]
                        fields = doc.get("fields", {})
                        
                        # Helper function to extract Firestore values
                        def get_value(field_data):
                            if not field_data:
                                return None
                            if "stringValue" in field_data:
                                return field_data["stringValue"]
                            if "integerValue" in field_data:
                                return int(field_data["integerValue"])
                            if "booleanValue" in field_data:
                                return field_data["booleanValue"]
                            if "geoPointValue" in field_data:
                                geo_point = field_data["geoPointValue"]
                                return {
                                    "lat": float(geo_point.get("latitude", 0)),
                                    "lng": float(geo_point.get("longitude", 0)),
                                }
                            return None
                        
                        name = get_value(fields.get("name")) or "Unnamed Camera"
                        location = get_value(fields.get("location")) or ""
                        coordinates = get_value(fields.get("coordinates"))
                        
                        camera = {
                            "id": doc_id,
                            "name": name,
                            "location": location,
                            "description": get_value(fields.get("description")) or "",
                            "coordinates": coordinates
                        }
                        cameras.append(camera)
                        print(f"✅ Parsed traffic camera: {name} at {location}")
                    except Exception as e:
                        print(f"⚠️ Error parsing traffic camera doc: {e}")
                        continue
                
                return cameras
            else:
                print(f"❌ Firebase returned status {response.status_code}")
                return []
    except Exception as e:
        print(f"❌ Firebase traffic camera fetch error: {e}")
        return []

async def fetch_parking_from_firebase():
    """Fetch parking areas from Firebase using REST API"""
    try:
        # Add API key to request
        url = f"{FIRESTORE_URL}/parking?key={FIREBASE_CONFIG['apiKey']}"
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            
            print(f"🔍 Firebase response status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                areas = []
                
                print(f"📦 Raw Firebase data: {data}")
                
                for doc in data.get("documents", []):
                    try:
                        doc_id = doc["name"].split("/")[-1]
                        fields = doc.get("fields", {})
                        
                        # Helper function to extract Firestore values
                        def get_value(field_data):
                            if not field_data:
                                return None
                            if "stringValue" in field_data:
                                return field_data["stringValue"]
                            if "integerValue" in field_data:
                                return int(field_data["integerValue"])
                            if "booleanValue" in field_data:
                                return field_data["booleanValue"]
                            return None
                        
                        name = get_value(fields.get("name")) or get_value(fields.get("address")) or "Unnamed"
                        total = get_value(fields.get("totalSlots")) or 20
                        available = get_value(fields.get("availableSlots"))
                        if available is None:
                            available = total
                        
                        area = {
                            "id": doc_id,
                            "name": name,
                            "address": get_value(fields.get("address")) or "",
                            "totalSlots": total,
                            "availableSlots": available,
                            "parkingType": get_value(fields.get("parkingType")) or "paid",
                            "isLegal": get_value(fields.get("isLegal")) if get_value(fields.get("isLegal")) is not None else True
                        }
                        areas.append(area)
                        print(f"✅ Parsed parking: {name} ({total} slots)")
                    except Exception as e:
                        print(f"⚠️ Error parsing document {doc.get('name', 'unknown')}: {e}")
                        continue
                
                print(f"✅ Successfully loaded {len(areas)} parking areas from Firebase")
                return areas
            else:
                print(f"❌ Firebase returned status {response.status_code}")
                print(f"Response: {response.text[:200]}")
    except Exception as e:
        print(f"⚠️ Firebase fetch error: {e}")
        import traceback
        traceback.print_exc()
    
    return []


async def update_parking_in_firebase(parking_id: str, available: int, occupied: int, vehicle_counts: dict):
    """Update parking area in Firebase using REST API"""
    try:
        # Update only availableSlots and lastUpdated
        update_data = {
            "fields": {
                "availableSlots": {"integerValue": str(available)},
                "cameraConnected": {"booleanValue": True},
                "lastCameraUpdate": {"stringValue": datetime.now().isoformat()}
            }
        }
        
        url = f"{FIRESTORE_URL}/parking/{parking_id}?updateMask.fieldPaths=availableSlots&updateMask.fieldPaths=cameraConnected&updateMask.fieldPaths=lastCameraUpdate&key={FIREBASE_CONFIG['apiKey']}"
        
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.patch(url, json=update_data)
            
            if response.status_code == 200:
                print(f"✅ Firebase updated: {parking_id} - Available: {available}")
                return True
            else:
                print(f"⚠️ Firebase update failed: {response.status_code} - {response.text[:100]}")
    except Exception as e:
        print(f"⚠️ Firebase update error: {e}")
    return False

# Legacy Firebase Admin SDK support (optional)
firebase_initialized = False
firestore_db = None

# ==================== YOLO SETUP ====================

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
    print("✅ YOLOv8 loaded successfully!")
except ImportError:
    YOLO_AVAILABLE = False
    print("⚠️ YOLOv8 not available. Installing...")
    subprocess.run([sys.executable, "-m", "pip", "install", "ultralytics", "-q"])
    try:
        from ultralytics import YOLO
        YOLO_AVAILABLE = True
        print("✅ YOLOv8 installed and loaded!")
    except:
        print("❌ YOLOv8 could not be installed. Using fallback detection.")

# ==================== AI VEHICLE DETECTOR ====================

class ParkingAI:
    """Next-Level AI Vehicle Detection System"""
    
    # COCO class IDs for vehicles (expanded)
    VEHICLE_CLASSES = {
        2: ("car", "#00FF00", "🚗"),         # Green - ALL VEHICLES
        3: ("motorcycle", "#00FF00", "🏍️"),  # Green - ALL VEHICLES
        5: ("bus", "#00FF00", "🚌"),          # Green - ALL VEHICLES
        7: ("truck", "#00FF00", "🚛"),        # Green - ALL VEHICLES
        1: ("bicycle", "#00FF00", "🚲"),      # Green - ALL VEHICLES
        0: ("person", "#FF00FF", "🚶"),       # Magenta - Person (for reference)
    }
    
    # Slot sizes for different vehicle types
    SLOT_SIZES = {
        "car": 1,
        "motorcycle": 0.5,  # 2 bikes = 1 slot
        "bicycle": 0.25,    # 4 bicycles = 1 slot
        "bus": 2,           # Bus takes 2 slots
        "truck": 2,         # Truck takes 2 slots
        "auto": 0.75,       # Auto-rickshaw
    }
    
    def __init__(self):
        self.model = None
        self.use_yolo = False
        self.frame_count = 0
        self.detection_history = []
        self.slot_config = None
        # Detection smoothing - keeps last N detections to reduce flickering
        self.count_history: Dict[str, List[int]] = {}
        self.history_size = 5  # Average over last 5 frames
        
        # Detection cache for frame skipping (FAST real-time)
        self._detection_cache: List[dict] = []
        
        # Plate cache - remember plates between frames
        self.plate_cache: Dict[str, str] = {}  # bbox_key -> plate
        self.plate_cache_time: Dict[str, float] = {}  # bbox_key -> timestamp
        
        # Initialize OCR reader for number plate detection
        self.ocr_reader = None
        self.paddle_ocr = None
        
        # Try PaddleOCR first (more accurate)
        try:
            from paddleocr import PaddleOCR
            print("🔄 Loading PaddleOCR for number plate detection...")
            self.paddle_ocr = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
            print("✅ PaddleOCR ready! (Most accurate)")
        except Exception as e:
            print(f"⚠️ PaddleOCR not available: {e}")
            print("   Install: pip install paddlepaddle paddleocr")
        
        # Fallback to EasyOCR
        try:
            import easyocr
            print("🔄 Loading EasyOCR for number plate detection...")
            self.ocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
            print("✅ EasyOCR ready for number plate detection!")
        except Exception as e:
            print(f"⚠️ EasyOCR not available: {e}")
        
        # Initialize YOLO
        if YOLO_AVAILABLE:
            try:
                print("🔄 Loading YOLOv8 model...")
                self.model = YOLO('yolov8n.pt')  # Nano model for speed
                self.use_yolo = True
                print("✅ YOLOv8 ready for detection!")
            except Exception as e:
                print(f"⚠️ YOLO init error: {e}")
                self.use_yolo = False
        
        # Fallback: Background subtractor
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=50, detectShadows=True
        )
    
    def get_smoothed_count(self, camera_id: str, current_count: int) -> int:
        """Get smoothed vehicle count to reduce flickering"""
        if camera_id not in self.count_history:
            self.count_history[camera_id] = []
        
        history = self.count_history[camera_id]
        history.append(current_count)
        
        # Keep only last N frames
        if len(history) > self.history_size:
            history.pop(0)
        
        # Return rounded average (biased towards detecting more vehicles)
        if history:
            avg = sum(history) / len(history)
            return int(round(avg + 0.2))
        return current_count
    
    def _multi_scale_detect(self, frame: np.ndarray) -> List[dict]:
        """
        Multi-scale detection for robust vehicle detection at any distance/angle.
        Used for PARKING mode (background processing only).
        Runs YOLO at 2 scales for good accuracy without being too slow.
        """
        all_detections = []
        h, w = frame.shape[:2]
        
        # Scale configurations: (imgsz, conf_threshold) - Balanced for accuracy
        scales = [
            (640, 0.10),   # Standard detection
            (960, 0.08),   # Higher res for better accuracy
        ]
        
        for imgsz, conf in scales:
            try:
                results = self.model(
                    frame,
                    conf=conf,
                    iou=0.3,
                    imgsz=imgsz,
                    verbose=False
                )
                
                for result in results:
                    boxes = result.boxes
                    for box in boxes:
                        cls_id = int(box.cls[0])
                        if cls_id in self.VEHICLE_CLASSES:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            box_conf = float(box.conf[0])
                            
                            all_detections.append({
                                "bbox": [x1, y1, x2, y2],
                                "cls_id": cls_id,
                                "conf": box_conf,
                                "scale": imgsz
                            })
            except:
                continue
        
        return all_detections
    
    def _merge_detections(self, detections: List[dict], iou_threshold: float = 0.5) -> List[dict]:
        """
        Merge overlapping detections from multi-scale detection.
        Keeps the highest confidence detection for each vehicle.
        """
        if not detections:
            return []
        
        # Sort by confidence (highest first)
        detections = sorted(detections, key=lambda x: x["conf"], reverse=True)
        
        merged = []
        used = set()
        
        for i, det in enumerate(detections):
            if i in used:
                continue
            
            # Find all overlapping detections
            overlapping = [det]
            x1, y1, x2, y2 = det["bbox"]
            
            for j, other in enumerate(detections):
                if j <= i or j in used:
                    continue
                
                ox1, oy1, ox2, oy2 = other["bbox"]
                
                # Calculate IoU
                inter_x1 = max(x1, ox1)
                inter_y1 = max(y1, oy1)
                inter_x2 = min(x2, ox2)
                inter_y2 = min(y2, oy2)
                
                if inter_x2 > inter_x1 and inter_y2 > inter_y1:
                    inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
                    area1 = (x2 - x1) * (y2 - y1)
                    area2 = (ox2 - ox1) * (oy2 - oy1)
                    union_area = area1 + area2 - inter_area
                    iou = inter_area / union_area if union_area > 0 else 0
                    
                    if iou > iou_threshold:
                        overlapping.append(other)
                        used.add(j)
            
            # Keep the best detection (highest confidence)
            best = max(overlapping, key=lambda x: x["conf"])
            merged.append(best)
            used.add(i)
        
        return merged
    
    def detect_vehicles_fast(self, frame: np.ndarray) -> List[dict]:
        """
        REAL-TIME detection - every frame, no caching delay.
        Optimized for speed with low threshold to catch all vehicles.
        """
        import time
        current_time = time.time()
        
        detections = []
        
        if self.use_yolo and self.model:
            try:
                h, w = frame.shape[:2]
                
                # REAL-TIME YOLO: every frame, low threshold
                results = self.model(
                    frame, 
                    conf=0.03,      # VERY LOW - catch everything
                    iou=0.25,       # Lower to separate close vehicles
                    imgsz=480,      # Good balance of speed/accuracy
                    verbose=False
                )
                
                # Only do OCR every 10 frames for speed
                do_ocr = (self.frame_count % 10 == 0)
                
                for result in results:
                    boxes = result.boxes
                    for box in boxes:
                        cls_id = int(box.cls[0])
                        if cls_id in self.VEHICLE_CLASSES:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            conf = float(box.conf[0])
                            
                            vehicle_type, color, emoji = self.VEHICLE_CLASSES[cls_id]
                            if vehicle_type == "person":
                                continue
                            
                            area = (x2 - x1) * (y2 - y1)
                            is_partial = (x1 <= 5 or y1 <= 5 or x2 >= w - 5 or y2 >= h - 5)
                            
                            # Create cache key based on approximate position
                            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                            cache_key = f"{cx//50}_{cy//50}"  # Grid-based key
                            
                            # Check plate cache first
                            plate_text = ""
                            if cache_key in self.plate_cache:
                                cache_age = current_time - self.plate_cache_time.get(cache_key, 0)
                                if cache_age < 5.0:  # Cache valid for 5 seconds
                                    plate_text = self.plate_cache[cache_key]
                            
                            # Do OCR if no cached plate and it's OCR frame
                            if not plate_text and do_ocr:
                                plate_text = self._quick_plate_detect(frame, x1, y1, x2, y2)
                                if plate_text:
                                    self.plate_cache[cache_key] = plate_text
                                    self.plate_cache_time[cache_key] = current_time
                            
                            detections.append({
                                "bbox": [x1, y1, x2, y2],
                                "type": vehicle_type,
                                "confidence": round(conf * 100, 1),
                                "color": "#00FF00",
                                "emoji": emoji,
                                "center": (cx, cy),
                                "area": area,
                                "slot_size": self.SLOT_SIZES.get(vehicle_type, 1),
                                "is_partial": is_partial,
                                "plate": plate_text
                            })
                
                # Cache detections for next 2 frames
                self._detection_cache = detections
                self.frame_count += 1
                
                # Clean old plate cache entries every 100 frames
                if self.frame_count % 100 == 0:
                    old_keys = [k for k, t in self.plate_cache_time.items() if current_time - t > 10]
                    for k in old_keys:
                        self.plate_cache.pop(k, None)
                        self.plate_cache_time.pop(k, None)
                            
            except Exception as e:
                print(f"Fast detection error: {e}")
        
        return detections
    
    def _quick_plate_detect(self, frame: np.ndarray, x1: int, y1: int, x2: int, y2: int) -> str:
        """Quick plate detection - simplified for speed"""
        try:
            # Focus on bottom half of vehicle (where plate usually is)
            vh = y2 - y1
            plate_y1 = y1 + int(vh * 0.5)
            vehicle_roi = frame[plate_y1:y2, x1:x2]
            
            if vehicle_roi.size == 0:
                return ""
            
            # Single OCR pass
            if self.ocr_reader is not None:
                gray = cv2.cvtColor(vehicle_roi, cv2.COLOR_BGR2GRAY)
                results = self.ocr_reader.readtext(
                    gray, 
                    detail=1,
                    paragraph=False,
                    allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                )
                
                for (bbox, text, conf) in results:
                    cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
                    if len(cleaned) >= 6 and conf > 0.3:
                        corrected = self._correct_ocr_result(cleaned)
                        is_valid, _ = self._validate_indian_plate(corrected)
                        if is_valid:
                            return corrected
            return ""
        except:
            return ""
        
    def detect_vehicles(self, frame: np.ndarray) -> List[dict]:
        """
        ROBUST vehicle detection for PARKING MODE (background processing).
        Uses multi-scale detection for accuracy (runs every 5 seconds, not real-time).
        """
        detections = []
        
        if self.use_yolo and self.model:
            try:
                h, w = frame.shape[:2]
                
                # Multi-scale detection for maximum coverage (ok since background)
                raw_detections = self._multi_scale_detect(frame)
                
                # Merge overlapping detections
                merged = self._merge_detections(raw_detections, iou_threshold=0.4)
                
                # Process merged detections
                for det in merged:
                    cls_id = det["cls_id"]
                    x1, y1, x2, y2 = det["bbox"]
                    conf = det["conf"]
                    
                    vehicle_type, color, emoji = self.VEHICLE_CLASSES[cls_id]
                    
                    # Skip persons
                    if vehicle_type == "person":
                        continue
                    
                    # Check if partial vehicle (at frame edges)
                    is_partial = (x1 <= 5 or y1 <= 5 or x2 >= w - 5 or y2 >= h - 5)
                    
                    # Boost confidence for edge detections
                    if is_partial and conf >= 0.05:
                        conf = min(conf + 0.2, 0.95)
                    
                    # Calculate area
                    area = (x2 - x1) * (y2 - y1)
                    frame_area = w * h
                    area_ratio = area / frame_area
                    
                    # Filter very small noise (but keep small vehicles)
                    if area_ratio < 0.001:  # Less than 0.1% of frame
                        continue
                    
                    # Detect number plate (full OCR for parking mode)
                    plate_text = self._detect_plate_for_vehicle(frame, x1, y1, x2, y2)
                    
                    detections.append({
                        "bbox": [x1, y1, x2, y2],
                        "type": vehicle_type,
                        "confidence": round(conf * 100, 1),
                        "color": "#00FF00",
                        "emoji": emoji,
                        "center": ((x1 + x2) // 2, (y1 + y2) // 2),
                        "area": area,
                        "slot_size": self.SLOT_SIZES.get(vehicle_type, 1),
                        "is_partial": is_partial,
                        "plate": plate_text
                    })
                
                # If YOLO found nothing, use fallback
                if not detections:
                    detections = self._fallback_detection(frame)
                    
            except Exception as e:
                print(f"YOLO error: {e}")
                detections = self._fallback_detection(frame)
        else:
            detections = self._fallback_detection(frame)
        
        self.frame_count += 1
        return detections
    
    def _detect_plate_region(self, vehicle_roi: np.ndarray) -> List[np.ndarray]:
        """
        Detect number plate region within vehicle using edge detection and contour analysis.
        Returns list of potential plate regions for OCR.
        """
        plate_regions = []
        
        try:
            gray = cv2.cvtColor(vehicle_roi, cv2.COLOR_BGR2GRAY)
            h, w = gray.shape
            
            # Method 1: Edge detection + Contour finding
            # Apply bilateral filter to reduce noise while keeping edges
            blur = cv2.bilateralFilter(gray, 11, 17, 17)
            
            # Canny edge detection
            edges = cv2.Canny(blur, 30, 200)
            
            # Find contours
            contours, _ = cv2.findContours(edges.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            contours = sorted(contours, key=cv2.contourArea, reverse=True)[:15]
            
            for contour in contours:
                # Approximate the contour
                peri = cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, 0.018 * peri, True)
                
                # If contour has 4 points, it might be a plate
                if len(approx) >= 4 and len(approx) <= 6:
                    x, y, cw, ch = cv2.boundingRect(approx)
                    aspect_ratio = cw / max(ch, 1)
                    
                    # Indian plates have aspect ratio roughly 2:1 to 5:1
                    if 1.5 < aspect_ratio < 6 and cw > 30 and ch > 10:
                        # Extract plate region with padding
                        pad = 5
                        px1 = max(0, x - pad)
                        py1 = max(0, y - pad)
                        px2 = min(w, x + cw + pad)
                        py2 = min(h, y + ch + pad)
                        
                        plate_roi = vehicle_roi[py1:py2, px1:px2]
                        if plate_roi.size > 0:
                            plate_regions.append(plate_roi)
            
            # Method 2: Also try morphological operations to find rectangular regions
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 3))
            morph = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
            
            contours2, _ = cv2.findContours(morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours2:
                x, y, cw, ch = cv2.boundingRect(contour)
                aspect_ratio = cw / max(ch, 1)
                
                if 2 < aspect_ratio < 6 and cw > 40 and ch > 12:
                    pad = 3
                    px1 = max(0, x - pad)
                    py1 = max(0, y - pad)
                    px2 = min(w, x + cw + pad)
                    py2 = min(h, y + ch + pad)
                    
                    plate_roi = vehicle_roi[py1:py2, px1:px2]
                    if plate_roi.size > 0:
                        plate_regions.append(plate_roi)
            
            # If no plate found, return the whole vehicle ROI
            if not plate_regions:
                plate_regions.append(vehicle_roi)
            
        except Exception as e:
            plate_regions.append(vehicle_roi)
        
        return plate_regions[:5]  # Return max 5 candidates
    
    def _preprocess_plate_image(self, plate_img: np.ndarray) -> List[np.ndarray]:
        """
        Apply multiple preprocessing techniques for different lighting conditions.
        Returns list of preprocessed images to try OCR on.
        """
        preprocessed = []
        
        try:
            # Ensure minimum size
            h, w = plate_img.shape[:2]
            if w < 100 or h < 30:
                scale = max(100 / max(w, 1), 30 / max(h, 1))
                plate_img = cv2.resize(plate_img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            
            # Convert to grayscale if color
            if len(plate_img.shape) == 3:
                gray = cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY)
            else:
                gray = plate_img.copy()
            
            # 1. Basic grayscale with CLAHE
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            img1 = clahe.apply(gray)
            preprocessed.append(img1)
            
            # 2. Bilateral filter + CLAHE (reduces noise)
            blur = cv2.bilateralFilter(gray, 11, 17, 17)
            img2 = clahe.apply(blur)
            preprocessed.append(img2)
            
            # 3. Adaptive threshold (good for varying lighting)
            img3 = cv2.adaptiveThreshold(img1, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            preprocessed.append(img3)
            
            # 4. Otsu's threshold
            _, img4 = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            preprocessed.append(img4)
            
            # 5. Inverted threshold (for dark plates)
            img5 = cv2.bitwise_not(img4)
            preprocessed.append(img5)
            
            # 6. Sharpen the image
            kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
            img6 = cv2.filter2D(img1, -1, kernel)
            preprocessed.append(img6)
            
            # 7. Morphological operations to connect characters
            kernel2 = np.ones((2, 2), np.uint8)
            img7 = cv2.morphologyEx(img3, cv2.MORPH_CLOSE, kernel2)
            preprocessed.append(img7)
            
        except Exception as e:
            if len(plate_img.shape) == 3:
                preprocessed.append(cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY))
            else:
                preprocessed.append(plate_img)
        
        return preprocessed
    
    def _correct_ocr_result(self, text: str) -> str:
        """
        Apply character correction for common OCR mistakes in Indian plates.
        Indian format: XX 00 XX 0000 (State + District + Series + Number)
        """
        if not text:
            return ""
        
        # Common OCR mistakes
        corrections = {
            'O': '0', 'Q': '0', 'D': '0',  # O often misread as 0
            'I': '1', 'L': '1', '|': '1',  # I, L often misread as 1
            'Z': '2',                       # Z misread as 2
            'B': '8',                       # B misread as 8  
            'S': '5',                       # S misread as 5
            'G': '6',                       # G misread as 6
        }
        
        # Clean the text first
        cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
        
        if len(cleaned) < 6:
            return ""
        
        # Try to identify the format and correct accordingly
        # Indian plates: First 2 are state code (letters), next 2 are district (digits)
        # then series (1-3 letters), then number (1-4 digits)
        
        result = list(cleaned)
        
        # First 2 characters should be letters (state code)
        for i in range(min(2, len(result))):
            if result[i].isdigit():
                # Convert digit to letter if needed
                digit_to_letter = {'0': 'O', '1': 'I', '8': 'B', '5': 'S', '6': 'G', '2': 'Z'}
                if result[i] in digit_to_letter:
                    result[i] = digit_to_letter[result[i]]
        
        # Characters 3-4 should be digits (district code)
        for i in range(2, min(4, len(result))):
            if result[i].isalpha():
                if result[i] in corrections:
                    result[i] = corrections[result[i]]
        
        # Last 4 characters should be digits (registration number)
        if len(result) >= 6:
            for i in range(len(result) - 4, len(result)):
                if i >= 0 and result[i].isalpha():
                    if result[i] in corrections:
                        result[i] = corrections[result[i]]
        
        return ''.join(result)
    
    def _validate_indian_plate(self, text: str) -> tuple:
        """
        Validate if text matches Indian number plate format.
        Returns (is_valid, confidence_boost)
        """
        if not text or len(text) < 6:
            return False, 0
        
        # Indian plate format: XX 00 XX 0000
        # State codes: MH, DL, KA, TN, UP, RJ, GJ, MP, etc.
        valid_states = ['MH', 'DL', 'KA', 'TN', 'UP', 'RJ', 'GJ', 'MP', 'AP', 'TS', 
                       'WB', 'BR', 'OR', 'PB', 'HR', 'UK', 'CG', 'JH', 'AS', 'KL',
                       'HP', 'JK', 'GA', 'CH', 'DD', 'DN', 'PY', 'AN', 'LD', 'SK',
                       'ML', 'MN', 'MZ', 'NL', 'TR', 'AR']
        
        # Full pattern: 2 letters + 2 digits + 1-3 letters + 1-4 digits
        full_pattern = r'^[A-Z]{2}\d{2}[A-Z]{1,3}\d{1,4}$'
        
        if re.match(full_pattern, text):
            state = text[:2]
            if state in valid_states:
                return True, 0.3  # High confidence boost for valid state
            return True, 0.1  # Valid format but unknown state
        
        # Partial pattern: at least state + district
        partial_pattern = r'^[A-Z]{2}\d{2}'
        if re.match(partial_pattern, text):
            return True, 0.05
        
        return False, 0
    
    def _detect_plate_for_vehicle(self, frame: np.ndarray, x1: int, y1: int, x2: int, y2: int) -> str:
        """
        Advanced number plate detection with multiple techniques for 100% accuracy.
        
        Process:
        1. Detect plate region within vehicle
        2. Apply multiple preprocessing techniques
        3. Run OCR with PaddleOCR (if available) or EasyOCR
        4. Validate and correct results
        5. Return best match
        """
        try:
            if self.ocr_reader is None and self.paddle_ocr is None:
                return ""
            
            h, w = frame.shape[:2]
            
            # Expand vehicle region for better plate visibility
            pad_x = int((x2 - x1) * 0.15)
            pad_y = int((y2 - y1) * 0.15)
            
            vx1 = max(0, x1 - pad_x)
            vy1 = max(0, y1 - pad_y)
            vx2 = min(w, x2 + pad_x)
            vy2 = min(h, y2 + pad_y)
            
            vehicle_roi = frame[vy1:vy2, vx1:vx2]
            
            if vehicle_roi.size == 0:
                return ""
            
            # Step 1: Detect plate regions within vehicle
            plate_regions = self._detect_plate_region(vehicle_roi)
            
            all_candidates = []
            
            # Step 2: Process each plate region
            for plate_roi in plate_regions:
                # Step 3: Apply multiple preprocessing techniques
                preprocessed_images = self._preprocess_plate_image(plate_roi)
                
                # Step 4: Run OCR on each preprocessed image
                for img in preprocessed_images:
                    # Try PaddleOCR first (more accurate)
                    if self.paddle_ocr is not None:
                        try:
                            results = self.paddle_ocr.ocr(img, cls=True)
                            if results and results[0]:
                                for line in results[0]:
                                    if line and len(line) >= 2:
                                        text = line[1][0] if isinstance(line[1], tuple) else str(line[1])
                                        conf = line[1][1] if isinstance(line[1], tuple) and len(line[1]) > 1 else 0.5
                                        
                                        cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
                                        corrected = self._correct_ocr_result(cleaned)
                                        
                                        if corrected and len(corrected) >= 6:
                                            is_valid, boost = self._validate_indian_plate(corrected)
                                            if is_valid:
                                                final_conf = min(conf + boost + 0.1, 1.0)  # Extra boost for PaddleOCR
                                                all_candidates.append((corrected, final_conf))
                        except:
                            pass
                    
                    # Also run EasyOCR
                    if self.ocr_reader is not None:
                        try:
                            results = self.ocr_reader.readtext(
                                img, 
                                detail=1, 
                                paragraph=False,
                                allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                            )
                            
                            for (bbox, text, conf) in results:
                                cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
                                corrected = self._correct_ocr_result(cleaned)
                                
                                if corrected and len(corrected) >= 6:
                                    is_valid, boost = self._validate_indian_plate(corrected)
                                    if is_valid:
                                        final_conf = min(conf + boost, 1.0)
                                        all_candidates.append((corrected, final_conf))
                        except:
                            continue
            
            # Also try on the full vehicle ROI with enhanced preprocessing
            full_preprocessed = self._preprocess_plate_image(vehicle_roi)
            for img in full_preprocessed[:3]:  # Only first 3 for full ROI
                # PaddleOCR on full ROI
                if self.paddle_ocr is not None:
                    try:
                        results = self.paddle_ocr.ocr(img, cls=True)
                        if results and results[0]:
                            for line in results[0]:
                                if line and len(line) >= 2:
                                    text = line[1][0] if isinstance(line[1], tuple) else str(line[1])
                                    conf = line[1][1] if isinstance(line[1], tuple) and len(line[1]) > 1 else 0.5
                                    
                                    cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
                                    corrected = self._correct_ocr_result(cleaned)
                                    
                                    if corrected and len(corrected) >= 6:
                                        is_valid, boost = self._validate_indian_plate(corrected)
                                        if is_valid:
                                            final_conf = min(conf + boost + 0.1, 1.0)
                                            all_candidates.append((corrected, final_conf))
                    except:
                        pass
                
                # EasyOCR on full ROI
                if self.ocr_reader is not None:
                    try:
                        results = self.ocr_reader.readtext(
                            img, 
                            detail=1, 
                            paragraph=False,
                            allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                        )
                        
                        for (bbox, text, conf) in results:
                            cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())
                            corrected = self._correct_ocr_result(cleaned)
                            
                            if corrected and len(corrected) >= 6:
                                is_valid, boost = self._validate_indian_plate(corrected)
                                if is_valid:
                                    final_conf = min(conf + boost, 1.0)
                                    all_candidates.append((corrected, final_conf))
                    except:
                        continue
            
            # Step 5: Select best candidate
            if all_candidates:
                # Sort by confidence and pick the best valid plate
                all_candidates.sort(key=lambda x: x[1], reverse=True)
                
                # Prefer full format plates (10 chars like MH13SA2005)
                for plate, conf in all_candidates:
                    if len(plate) >= 9 and re.match(r'^[A-Z]{2}\d{2}[A-Z]{1,3}\d{4}$', plate):
                        return plate
                
                # Return highest confidence plate
                return all_candidates[0][0]
            
            return ""
            
        except Exception as e:
            print(f"⚠️ Plate detection error: {e}")
            return ""
    
    def _fallback_detection(self, frame: np.ndarray) -> List[dict]:
        """
        Robust fallback detection using multiple OpenCV techniques.
        Used when YOLO fails or as supplementary detection.
        """
        detections = []
        h, w = frame.shape[:2]
        
        # Method 1: Background subtraction (for moving vehicles)
        fg_mask = self.bg_subtractor.apply(frame)
        _, thresh1 = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
        kernel = np.ones((5, 5), np.uint8)
        thresh1 = cv2.morphologyEx(thresh1, cv2.MORPH_CLOSE, kernel)
        thresh1 = cv2.morphologyEx(thresh1, cv2.MORPH_OPEN, kernel)
        
        # Method 2: Color-based detection (for stationary vehicles)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Detect dark objects (most cars are dark colored)
        dark_mask = cv2.inRange(hsv, (0, 0, 0), (180, 255, 80))
        
        # Detect colorful objects (red, blue, green cars)
        color_ranges = [
            ((0, 100, 100), (10, 255, 255)),    # Red
            ((170, 100, 100), (180, 255, 255)), # Red (wrap)
            ((100, 100, 100), (130, 255, 255)), # Blue
            ((35, 100, 100), (85, 255, 255)),   # Green
        ]
        color_mask = np.zeros_like(dark_mask)
        for lower, upper in color_ranges:
            mask = cv2.inRange(hsv, lower, upper)
            color_mask = cv2.bitwise_or(color_mask, mask)
        
        # Combine masks
        combined = cv2.bitwise_or(thresh1, dark_mask)
        combined = cv2.bitwise_or(combined, color_mask)
        
        # Clean up
        kernel_large = np.ones((7, 7), np.uint8)
        combined = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel_large)
        combined = cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel)
        
        # Method 3: Edge-based detection
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        edges_dilated = cv2.dilate(edges, kernel, iterations=2)
        
        # Combine with edges
        final_mask = cv2.bitwise_or(combined, edges_dilated)
        final_mask = cv2.morphologyEx(final_mask, cv2.MORPH_CLOSE, kernel_large)
        
        # Find contours
        contours, _ = cv2.findContours(final_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 2000:  # Minimum area for vehicle
                x, y, cw, ch = cv2.boundingRect(contour)
                
                # Filter by aspect ratio (vehicles are usually wider than tall)
                aspect = cw / max(ch, 1)
                if 0.3 < aspect < 4:  # Reasonable vehicle aspect ratio
                    # Classify by size
                    if area > 25000:
                        v_type, color, emoji = "truck", "#00FF00", "🚛"
                    elif area > 8000:
                        v_type, color, emoji = "car", "#00FF00", "🚗"
                    else:
                        v_type, color, emoji = "motorcycle", "#00FF00", "🏍️"
                    
                    # Detect plate
                    plate_text = self._detect_plate_for_vehicle(frame, x, y, x + cw, y + ch)
                    
                    detections.append({
                        "bbox": [x, y, x + cw, y + ch],
                        "type": v_type,
                        "confidence": 65.0,
                        "color": "#00FF00",
                        "emoji": emoji,
                        "center": (x + cw // 2, y + ch // 2),
                        "area": area,
                        "slot_size": self.SLOT_SIZES.get(v_type, 1),
                        "is_partial": False,
                        "plate": plate_text
                    })
        
        # Remove duplicates based on IoU
        if len(detections) > 1:
            detections = self._remove_duplicate_detections(detections)
        
        return detections
    
    def _remove_duplicate_detections(self, detections: List[dict], iou_threshold: float = 0.5) -> List[dict]:
        """Remove duplicate detections based on IoU."""
        if not detections:
            return []
        
        # Sort by confidence
        detections = sorted(detections, key=lambda x: x.get("confidence", 0), reverse=True)
        
        keep = []
        for det in detections:
            is_duplicate = False
            x1, y1, x2, y2 = det["bbox"]
            
            for kept in keep:
                kx1, ky1, kx2, ky2 = kept["bbox"]
                
                # Calculate IoU
                inter_x1 = max(x1, kx1)
                inter_y1 = max(y1, ky1)
                inter_x2 = min(x2, kx2)
                inter_y2 = min(y2, ky2)
                
                if inter_x2 > inter_x1 and inter_y2 > inter_y1:
                    inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
                    area1 = (x2 - x1) * (y2 - y1)
                    area2 = (kx2 - kx1) * (ky2 - ky1)
                    union_area = area1 + area2 - inter_area
                    iou = inter_area / union_area if union_area > 0 else 0
                    
                    if iou > iou_threshold:
                        is_duplicate = True
                        break
            
            if not is_duplicate:
                keep.append(det)
        
        return keep
    
    def draw_professional_overlay(self, frame: np.ndarray, detections: List[dict], 
                                   parking_info: dict) -> np.ndarray:
        """Draw next-level professional HUD overlay with number plate display"""
        h, w = frame.shape[:2]
        overlay = frame.copy()
        
        # Draw vehicle detections with glow effect
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            color = self._hex_to_bgr(det["color"])
            
            # Glow effect (outer box)
            cv2.rectangle(overlay, (x1-2, y1-2), (x2+2, y2+2), color, 4)
            # Inner box
            cv2.rectangle(overlay, (x1, y1), (x2, y2), (255, 255, 255), 2)
            
            # Get plate text if available
            plate_text = det.get("plate", "")
            if plate_text:
                display_plate = plate_text
            else:
                display_plate = "????"
            
            # Label with plate number and vehicle type
            label = f"{display_plate} {det['type'].upper()} {det['confidence']}%"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            
            # Label background - use different color if plate detected
            bg_color = (0, 200, 0) if plate_text else color  # Brighter green if plate found
            cv2.rectangle(overlay, (x1, y1 - 25), (x1 + label_size[0] + 10, y1), bg_color, -1)
            cv2.putText(overlay, label, (x1 + 5, y1 - 8), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
            # Draw plate text at bottom of vehicle box if detected
            if plate_text:
                plate_label_size = cv2.getTextSize(plate_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
                plate_x = x1 + (x2 - x1 - plate_label_size[0]) // 2
                cv2.rectangle(overlay, (plate_x - 5, y2), (plate_x + plate_label_size[0] + 5, y2 + 25), (0, 100, 0), -1)
                cv2.putText(overlay, plate_text, (plate_x, y2 + 18), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            
            # Draw corner markers
            corner_len = 15
            cv2.line(overlay, (x1, y1), (x1 + corner_len, y1), color, 3)
            cv2.line(overlay, (x1, y1), (x1, y1 + corner_len), color, 3)
            cv2.line(overlay, (x2, y1), (x2 - corner_len, y1), color, 3)
            cv2.line(overlay, (x2, y1), (x2, y1 + corner_len), color, 3)
            cv2.line(overlay, (x1, y2), (x1 + corner_len, y2), color, 3)
            cv2.line(overlay, (x1, y2), (x1, y2 - corner_len), color, 3)
            cv2.line(overlay, (x2, y2), (x2 - corner_len, y2), color, 3)
            cv2.line(overlay, (x2, y2), (x2, y2 - corner_len), color, 3)
        
        # ==================== TOP BAR ====================
        # Dark gradient bar
        top_bar = np.zeros((70, w, 3), dtype=np.uint8)
        for i in range(70):
            alpha = 1 - (i / 70) * 0.5
            top_bar[i] = [int(30 * alpha), int(30 * alpha), int(40 * alpha)]
        overlay[0:70] = cv2.addWeighted(overlay[0:70], 0.3, top_bar, 0.7, 0)
        
        # LIVE indicator with pulse effect
        pulse = int(abs(np.sin(self.frame_count * 0.1)) * 50) + 200
        cv2.circle(overlay, (25, 25), 8, (0, 0, pulse), -1)
        cv2.circle(overlay, (25, 25), 12, (0, 0, 255), 2)
        cv2.putText(overlay, "LIVE", (40, 32), cv2.FONT_HERSHEY_DUPLEX, 0.7, (255, 255, 255), 2)
        
        # AI Status
        ai_text = "YOLOv8" if self.use_yolo else "AI"
        cv2.putText(overlay, f"🤖 {ai_text} ACTIVE", (100, 32), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        
        # Timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(overlay, timestamp, (w - 200, 32), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Location
        cv2.putText(overlay, "📍 Chhatrapati Sambhajinagar", (20, 58), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # ==================== STATS PANEL (Right Side) ====================
        panel_w, panel_h = 200, 180
        panel_x, panel_y = w - panel_w - 15, 80
        
        # Semi-transparent panel
        panel_overlay = overlay.copy()
        cv2.rectangle(panel_overlay, (panel_x, panel_y), 
                     (panel_x + panel_w, panel_y + panel_h), (40, 40, 50), -1)
        cv2.rectangle(panel_overlay, (panel_x, panel_y), 
                     (panel_x + panel_w, panel_y + panel_h), (100, 100, 120), 2)
        overlay = cv2.addWeighted(overlay, 0.3, panel_overlay, 0.7, 0)
        
        # Panel header
        cv2.putText(overlay, "PARKING STATUS", (panel_x + 10, panel_y + 25), 
                   cv2.FONT_HERSHEY_DUPLEX, 0.5, (255, 255, 255), 1)
        cv2.line(overlay, (panel_x + 10, panel_y + 35), (panel_x + panel_w - 10, panel_y + 35), 
                (100, 100, 120), 1)
        
        # Stats - use passed values or calculate
        total = parking_info.get("total_slots", 20)
        occupied = parking_info.get("occupied", len(detections))
        available = parking_info.get("available", max(0, total - occupied))
        occupancy = min(100, int((occupied / max(1, total)) * 100))
        vehicle_counts = parking_info.get("vehicle_counts", {})
        
        # Vehicles detected
        cv2.putText(overlay, f"Vehicles: {len(detections)}", (panel_x + 15, panel_y + 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)
        
        # Available slots (green)
        cv2.rectangle(overlay, (panel_x + 15, panel_y + 75), (panel_x + 25, panel_y + 85), (0, 255, 0), -1)
        cv2.putText(overlay, f"Available: {available}", (panel_x + 35, panel_y + 85), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        
        # Occupied slots (red)
        cv2.rectangle(overlay, (panel_x + 15, panel_y + 95), (panel_x + 25, panel_y + 105), (0, 0, 255), -1)
        cv2.putText(overlay, f"Occupied: {occupied}", (panel_x + 35, panel_y + 105), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        
        # Total slots
        cv2.rectangle(overlay, (panel_x + 15, panel_y + 115), (panel_x + 25, panel_y + 125), (255, 255, 0), -1)
        cv2.putText(overlay, f"Total: {total}", (panel_x + 35, panel_y + 125), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 2)
        
        # Occupancy bar
        cv2.putText(overlay, "Occupancy:", (panel_x + 15, panel_y + 150), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)
        
        bar_x, bar_y = panel_x + 15, panel_y + 158
        bar_w, bar_h = panel_w - 30, 12
        cv2.rectangle(overlay, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (60, 60, 70), -1)
        
        # Colored fill based on occupancy
        fill_w = int(bar_w * (occupancy / 100))
        if occupancy > 80:
            fill_color = (0, 0, 255)  # Red
        elif occupancy > 50:
            fill_color = (0, 165, 255)  # Orange
        else:
            fill_color = (0, 255, 0)  # Green
        cv2.rectangle(overlay, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), fill_color, -1)
        
        # Percentage text
        cv2.putText(overlay, f"{occupancy}%", (bar_x + bar_w + 5, bar_y + 10), 
                   cv2.FONT_HERSHEY_DUPLEX, 0.4, (255, 255, 255), 1)
        
        # ==================== VEHICLE BREAKDOWN (Left Panel) ====================
        if detections:
            vehicle_counts = {}
            detected_plates = []
            for det in detections:
                v_type = det["type"]
                vehicle_counts[v_type] = vehicle_counts.get(v_type, 0) + 1
                # Collect detected plates
                plate = det.get("plate", "")
                if plate:
                    detected_plates.append(plate)
            
            # Calculate panel height based on content
            panel_x2, panel_y2 = 15, 80
            base_height = 30 + len(vehicle_counts) * 25
            plates_height = min(len(detected_plates), 4) * 20 + (20 if detected_plates else 0)  # Max 4 plates shown
            panel_h2 = base_height + plates_height
            
            # Semi-transparent background
            panel_overlay2 = overlay.copy()
            cv2.rectangle(panel_overlay2, (panel_x2, panel_y2), 
                         (panel_x2 + 180, panel_y2 + panel_h2), (40, 40, 50), -1)
            cv2.rectangle(panel_overlay2, (panel_x2, panel_y2), 
                         (panel_x2 + 180, panel_y2 + panel_h2), (100, 100, 120), 2)
            overlay = cv2.addWeighted(overlay, 0.3, panel_overlay2, 0.7, 0)
            
            cv2.putText(overlay, "VEHICLES", (panel_x2 + 10, panel_y2 + 20), 
                       cv2.FONT_HERSHEY_DUPLEX, 0.5, (255, 255, 255), 1)
            
            y_offset = panel_y2 + 45
            for v_type, count in vehicle_counts.items():
                emoji = {"car": "🚗", "motorcycle": "🏍️", "truck": "🚛", "bus": "🚌", "bicycle": "🚲"}.get(v_type, "🚗")
                plate_text = det.get("plate", "????")
                cv2.putText(overlay, f"{plate_text} {v_type.title()}: {count}", 
                           (panel_x2 + 15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
            
            # Show detected plates if any
            if detected_plates:
                y_offset += 5
                cv2.line(overlay, (panel_x2 + 10, y_offset - 5), (panel_x2 + 170, y_offset - 5), (100, 100, 120), 1)
                cv2.putText(overlay, "Plates:", (panel_x2 + 10, y_offset + 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
                y_offset += 20
                for plate in detected_plates[:4]:  # Show max 4 plates
                    cv2.putText(overlay, plate, (panel_x2 + 15, y_offset), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
                    y_offset += 18
        
        # ==================== BOTTOM BAR ====================
        bottom_bar = np.zeros((40, w, 3), dtype=np.uint8)
        for i in range(40):
            alpha = (i / 40) * 0.8
            bottom_bar[i] = [int(30 * alpha), int(30 * alpha), int(40 * alpha)]
        overlay[h-40:h] = cv2.addWeighted(overlay[h-40:h], 0.3, bottom_bar, 0.7, 0)
        
        # Bottom info
        cv2.putText(overlay, "🏛️ Chhatrapati Sambhajinagar Municipal Corporation", (15, h - 15), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(overlay, "CityFlux AI v3.0", (w - 130, h - 15), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        
        return overlay
    
    def _hex_to_bgr(self, hex_color: str) -> tuple:
        """Convert hex color to BGR"""
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        return (rgb[2], rgb[1], rgb[0])


# ==================== FASTAPI APP ====================

app = FastAPI(title="CityFlux AI Parking System", version="3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
parking_ai = ParkingAI()
connected_dashboards: Set[WebSocket] = set()
connected_cameras: Dict[str, WebSocket] = {}
latest_frames: Dict[str, bytes] = {}
parking_data: Dict[str, dict] = {}

# Traffic camera state
connected_traffic_cameras: Dict[str, WebSocket] = {}
latest_traffic_frames: Dict[str, bytes] = {}
connected_traffic_dashboards: Set[WebSocket] = set()

# Illegal parking violation tracking
previous_vehicle_counts: Dict[str, int] = {}  # Track previous vehicle count per parking area
violation_cooldown: Dict[str, float] = {}  # Cooldown to avoid spam violations

# ==================== BACKGROUND PARKING DETECTION ====================
# For parking mode: capture image every 5 seconds and process in background
# This reduces lag by not processing every frame in real-time

import time
from concurrent.futures import ThreadPoolExecutor

# Background processing state for parking
parking_detection_cache: Dict[str, dict] = {}  # Cache of last detection results per camera
parking_last_process_time: Dict[str, float] = {}  # Last time we processed for each camera
PARKING_PROCESS_INTERVAL = 5.0  # Process every 5 seconds

# Thread pool for background processing
background_executor = ThreadPoolExecutor(max_workers=2)

def process_parking_frame_background(frame: np.ndarray, camera_id: str, total_slots: int, parking_name: str) -> dict:
    """
    Process a parking frame in background thread.
    This does the heavy lifting: YOLO detection + OCR for number plates.
    """
    try:
        # Run vehicle detection (this is the slow part)
        detections = parking_ai.detect_vehicles(frame)
        
        # Calculate stats
        vehicle_counts = {"car": 0, "motorcycle": 0, "truck": 0, "bus": 0, "bicycle": 0}
        occupied_slots = 0
        detected_plates = []
        
        for det in detections:
            v_type = det.get("type", "car")
            if v_type in vehicle_counts:
                vehicle_counts[v_type] += 1
            slot_size = det.get("slot_size", 1)
            occupied_slots += slot_size
            # Collect plates
            plate = det.get("plate", "")
            if plate:
                detected_plates.append(plate)
        
        occupied = int(min(total_slots, round(occupied_slots)))
        available = max(0, total_slots - occupied)
        
        result = {
            "detections": detections,
            "vehicle_counts": vehicle_counts,
            "occupied": occupied,
            "available": available,
            "total_slots": total_slots,
            "vehicle_count": len(detections),
            "detected_plates": detected_plates,
            "timestamp": time.time(),
            "parking_name": parking_name
        }
        
        # Store in cache
        parking_detection_cache[camera_id] = result
        print(f"🔄 Background detection complete for {camera_id}: {len(detections)} vehicles, plates: {detected_plates}")
        
        return result
        
    except Exception as e:
        print(f"⚠️ Background detection error: {e}")
        return None

def get_cached_parking_detection(camera_id: str) -> dict:
    """Get cached detection results for a parking camera"""
    return parking_detection_cache.get(camera_id, {
        "detections": [],
        "vehicle_counts": {"car": 0, "motorcycle": 0, "truck": 0, "bus": 0, "bicycle": 0},
        "occupied": 0,
        "available": 0,
        "total_slots": 0,
        "vehicle_count": 0,
        "detected_plates": [],
        "timestamp": 0,
        "parking_name": ""
    })

def should_process_parking_frame(camera_id: str) -> bool:
    """Check if enough time has passed to process a new frame"""
    current_time = time.time()
    last_time = parking_last_process_time.get(camera_id, 0)
    if current_time - last_time >= PARKING_PROCESS_INTERVAL:
        parking_last_process_time[camera_id] = current_time
        return True
    return False

# Violation Detector
from parking_ai import ViolationDetector, upload_violation_to_firebase
violation_detector = ViolationDetector()

# ILLEGAL_PARKING_FINE constant
ILLEGAL_PARKING_FINE = 200  # Rs. 200 fine for illegal parking

async def create_illegal_parking_violation(
    parking_id: str, 
    parking_name: str, 
    total_slots: int, 
    current_vehicles: int,
    frame: any = None,
    detections: list = None
):
    """
    Create an illegal parking violation when parking is full and new vehicle enters
    Now includes number plate detection for violating vehicles
    """
    import time
    global violation_cooldown
    
    # Check cooldown (30 seconds between violations for same area)
    current_time = time.time()
    last_violation = violation_cooldown.get(parking_id, 0)
    if current_time - last_violation < 30:
        return False  # Still in cooldown
    
    # Try to get number plate from the most recent/extra vehicle
    vehicle_info = f"Unknown-{parking_id[:8]}-{int(current_time)}"
    if detections and len(detections) > 0:
        # Get the last detection (most likely the violating vehicle)
        for det in reversed(detections):
            plate = det.get("plate", "")
            if plate:
                vehicle_info = plate
                break
    
    # Create violation data
    violation = {
        "actionType": "fine",
        "address": f"Parking Area: {parking_name}",
        "description": f"Illegal parking detected. Area is full ({total_slots} slots occupied) but new vehicle entered.",
        "fineAmount": ILLEGAL_PARKING_FINE,
        "latitude": 19.8798401,  # Default coordinates - should be from parking area
        "longitude": 75.3564203,
        "note": f"Auto-detected by AI. Parking capacity exceeded. {current_vehicles} vehicles detected in {total_slots} slot area.",
        "officerId": "SYSTEM_AI_CAMERA",
        "status": "Active",
        "vehicleInfo": vehicle_info,
        "violationType": "illegal_parking",
        "parkingAreaId": parking_id,
        "parkingAreaName": parking_name,
        "totalSlots": total_slots,
        "detectedVehicles": current_vehicles,
    }
    
    # Encode frame as evidence if available
    evidence_b64 = ""
    if frame is not None:
        try:
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            evidence_b64 = base64.b64encode(buffer).decode('utf-8')
        except:
            pass
    
    # Upload to Firebase
    success = await upload_violation_to_firebase(violation, evidence_b64)
    
    if success:
        violation_cooldown[parking_id] = current_time
        print(f"🚨 ILLEGAL PARKING VIOLATION created for {parking_name}!")
        print(f"   💰 Fine: Rs. {ILLEGAL_PARKING_FINE}")
        print(f"   🚗 Vehicles: {current_vehicles}/{total_slots}")
    
    return success

# Default parking info
DEFAULT_PARKING = {
    "id": "main_parking",
    "name": "Main Parking Area",
    "total_slots": 20,
    "occupied": 0,
    "available": 20
}


# ==================== MOBILE CAMERA PAGE ====================

MOBILE_TRAFFIC_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>🚦 Traffic Camera</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh;
            color: white;
            overflow-x: hidden;
        }
        
        .header {
            background: rgba(0,0,0,0.5);
            padding: 15px;
            text-align: center;
            border-bottom: 2px solid #ff6b00;
        }
        
        .header h1 {
            font-size: 1.3em;
            background: linear-gradient(90deg, #ff6b00, #ff0000);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .container {
            padding: 15px;
            max-width: 600px;
            margin: 0 auto;
        }
        
        .status-card {
            background: rgba(255,255,255,0.1);
            border-radius: 15px;
            padding: 15px;
            margin-bottom: 15px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255,255,255,0.1);
        }
        
        .camera-select {
            width: 100%;
            padding: 15px;
            border-radius: 10px;
            border: 2px solid #ff6b00;
            background: rgba(0,0,0,0.5);
            color: white;
            font-size: 1em;
            margin-bottom: 10px;
            cursor: pointer;
        }
        
        .camera-select option {
            background: #1a1a2e;
            color: white;
            padding: 10px;
        }
        
        .camera-info {
            display: flex;
            justify-content: space-between;
            padding: 10px;
            background: rgba(255,107,0,0.1);
            border-radius: 8px;
            font-size: 0.9em;
        }
        
        .status-indicator {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 10px;
        }
        
        .status-dot {
            width: 12px;
            height: 12px;
            border-radius: 50%;
            animation: pulse 1.5s infinite;
        }
        
        .status-dot.connecting { background: #ffd700; }
        .status-dot.connected { background: #ff6b00; }
        .status-dot.streaming { background: #ff6b00; box-shadow: 0 0 20px #ff6b00; }
        .status-dot.error { background: #ff4444; }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.7; transform: scale(1.1); }
        }
        
        .video-container {
            position: relative;
            width: 100%;
            aspect-ratio: 4/3;
            background: #000;
            border-radius: 15px;
            overflow: hidden;
            margin-bottom: 15px;
            border: 2px solid #333;
        }
        
        #videoPreview {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        
        .video-overlay {
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            padding: 10px;
            background: linear-gradient(180deg, rgba(0,0,0,0.7) 0%, transparent 100%);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .live-badge {
            background: #ff0000;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 0.7em;
            font-weight: bold;
            display: flex;
            align-items: center;
            gap: 5px;
            animation: pulse 1s infinite;
        }
        
        .live-badge::before {
            content: '';
            width: 8px;
            height: 8px;
            background: white;
            border-radius: 50%;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
            margin-bottom: 15px;
        }
        
        .stat-box {
            background: rgba(0,0,0,0.3);
            padding: 15px 10px;
            border-radius: 10px;
            text-align: center;
        }
        
        .stat-value {
            font-size: 1.8em;
            font-weight: bold;
            margin-bottom: 5px;
            color: #ff6b00;
        }
        
        .stat-label {
            font-size: 0.7em;
            color: #888;
            text-transform: uppercase;
        }
        
        .btn {
            width: 100%;
            padding: 18px;
            border: none;
            border-radius: 12px;
            font-size: 1.1em;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
        }
        
        .btn-start {
            background: linear-gradient(135deg, #ff6b00 0%, #ff0000 100%);
            color: white;
        }
        
        .btn-stop {
            background: linear-gradient(135deg, #ff4444 0%, #ff6b6b 100%);
            color: white;
        }
        
        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }
        
        .fps-counter {
            position: fixed;
            bottom: 10px;
            right: 10px;
            background: rgba(0,0,0,0.7);
            padding: 5px 10px;
            border-radius: 5px;
            font-size: 0.7em;
            color: #ff6b00;
        }
        
        .loading {
            text-align: center;
            padding: 20px;
            color: #888;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🚦 CityFlux Traffic Camera</h1>
    </div>
    
    <div class="container">
        <!-- Traffic Camera Selection -->
        <div class="status-card">
            <label style="color: #ff6b00; font-weight: bold; margin-bottom: 10px; display: block;">
                📍 Select Traffic Camera:
            </label>
            <select class="camera-select" id="cameraSelect" onchange="onCameraChange()">
                <option value="">-- Loading Traffic Cameras --</option>
            </select>
            <div class="camera-info" id="cameraInfo" style="display: none;">
                <span>🚦 <span id="cameraName">-</span></span>
                <span><span id="cameraLocation">-</span></span>
            </div>
            <div class="status-indicator">
                <div class="status-dot" id="statusDot"></div>
                <span id="statusText">Select a camera to start</span>
            </div>
        </div>
        
        <div class="video-container">
            <video id="videoPreview" autoplay playsinline muted></video>
            <div class="video-overlay" id="videoOverlay" style="display: none;">
                <div class="live-badge">LIVE</div>
                <span id="aiStatus">🎥 Streaming</span>
            </div>
        </div>
        
        <div class="stats-grid">
            <div class="stat-box">
                <div class="stat-value" id="framesSent">0</div>
                <div class="stat-label">Frames Sent</div>
            </div>
            <div class="stat-box">
                <div class="stat-value" id="duration">0s</div>
                <div class="stat-label">Duration</div>
            </div>
        </div>
        
        <button class="btn btn-start" id="startBtn" onclick="startCamera()" disabled>
            📹 Select Camera First
        </button>
        
        <button class="btn btn-stop" id="stopBtn" onclick="stopCamera()" style="display: none;">
            ⏹️ Stop Camera
        </button>
    </div>
    
    <div class="fps-counter" id="fpsCounter">FPS: --</div>

    <script>
        let ws = null;
        let stream = null;
        let isStreaming = false;
        let frameCount = 0;
        let lastFpsTime = Date.now();
        let selectedCamera = null;
        let trafficCameras = [];
        let startTime = null;
        let durationInterval = null;
        
        const video = document.getElementById('videoPreview');
        const statusDot = document.getElementById('statusDot');
        const statusText = document.getElementById('statusText');
        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const videoOverlay = document.getElementById('videoOverlay');
        const cameraSelect = document.getElementById('cameraSelect');
        
        // Load traffic cameras on page load
        async function loadTrafficCameras() {
            try {
                const response = await fetch('/api/traffic-cameras');
                const data = await response.json();
                trafficCameras = data.cameras || [];
                
                cameraSelect.innerHTML = '<option value="">-- Select Traffic Camera --</option>';
                
                if (trafficCameras.length === 0) {
                    cameraSelect.innerHTML += '<option value="" disabled>No traffic cameras found</option>';
                } else {
                    trafficCameras.forEach(c => {
                        const option = document.createElement('option');
                        option.value = c.id;
                        option.textContent = `${c.name} - ${c.location || 'Unknown location'}`;
                        cameraSelect.appendChild(option);
                    });
                }
            } catch (e) {
                console.error('Failed to load traffic cameras:', e);
                cameraSelect.innerHTML = '<option value="">Failed to load - Refresh page</option>';
            }
        }
        
        function onCameraChange() {
            const cameraId = cameraSelect.value;
            selectedCamera = trafficCameras.find(c => c.id === cameraId);
            
            if (selectedCamera) {
                document.getElementById('cameraInfo').style.display = 'flex';
                document.getElementById('cameraName').textContent = selectedCamera.name || 'Unknown';
                document.getElementById('cameraLocation').textContent = selectedCamera.location || 'Unknown location';
                
                startBtn.disabled = false;
                startBtn.textContent = '📹 Start Camera';
                updateStatus('', 'Ready - Tap Start Camera');
            } else {
                document.getElementById('cameraInfo').style.display = 'none';
                startBtn.disabled = true;
                startBtn.textContent = '📹 Select Camera First';
            }
        }
        
        function updateStatus(status, text) {
            statusDot.className = 'status-dot ' + status;
            statusText.textContent = text;
        }
        
        async function startCamera() {
            if (!selectedCamera) {
                alert('Please select a traffic camera first!');
                return;
            }
            
            try {
                updateStatus('connecting', 'Accessing camera...');
                startBtn.disabled = true;
                
                const constraints = {
                    video: {
                        facingMode: { ideal: 'environment' },
                        width: { ideal: 1280 },
                        height: { ideal: 720 }
                    }
                };
                
                stream = await navigator.mediaDevices.getUserMedia(constraints);
                video.srcObject = stream;
                
                updateStatus('connecting', 'Connecting to server...');
                
                // Connect WebSocket with camera_id
                const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
                const wsUrl = `${protocol}//${location.host}/ws/traffic/${selectedCamera.id}`;
                
                ws = new WebSocket(wsUrl);
                
                ws.onopen = () => {
                    updateStatus('streaming', '🔴 LIVE - ' + (selectedCamera.name || 'Traffic Camera'));
                    startBtn.style.display = 'none';
                    stopBtn.style.display = 'flex';
                    videoOverlay.style.display = 'flex';
                    cameraSelect.disabled = true;
                    isStreaming = true;
                    startTime = Date.now();
                    startDurationCounter();
                    sendFrames();
                };
                
                ws.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    console.log('Server response:', data);
                };
                
                ws.onerror = (e) => {
                    console.error('WebSocket error:', e);
                    updateStatus('error', 'Connection error');
                };
                
                ws.onclose = () => {
                    if (isStreaming) {
                        updateStatus('error', 'Connection lost');
                        stopCamera();
                    }
                };
                
            } catch (error) {
                console.error('Camera error:', error);
                updateStatus('error', 'Camera access denied');
                startBtn.disabled = false;
            }
        }
        
        function stopCamera() {
            isStreaming = false;
            
            if (durationInterval) {
                clearInterval(durationInterval);
                durationInterval = null;
            }
            
            if (ws) {
                ws.close();
                ws = null;
            }
            
            if (stream) {
                stream.getTracks().forEach(track => track.stop());
                stream = null;
            }
            
            video.srcObject = null;
            startBtn.style.display = 'flex';
            startBtn.disabled = false;
            stopBtn.style.display = 'none';
            videoOverlay.style.display = 'none';
            cameraSelect.disabled = false;
            updateStatus('', 'Camera stopped');
            document.getElementById('framesSent').textContent = '0';
            document.getElementById('duration').textContent = '0s';
        }
        
        function startDurationCounter() {
            durationInterval = setInterval(() => {
                if (startTime) {
                    const elapsed = Math.floor((Date.now() - startTime) / 1000);
                    document.getElementById('duration').textContent = `${elapsed}s`;
                }
            }, 1000);
        }
        
        function sendFrames() {
            if (!isStreaming || !ws || ws.readyState !== WebSocket.OPEN) return;
            
            const canvas = document.createElement('canvas');
            canvas.width = 640;
            canvas.height = 480;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, 640, 480);
            
            const frame = canvas.toDataURL('image/jpeg', 0.7);
            
            try {
                ws.send(JSON.stringify({
                    type: 'frame',
                    data: frame,
                    camera_id: selectedCamera.id,
                    camera_name: selectedCamera.name,
                    timestamp: Date.now()
                }));
                
                frameCount++;
                document.getElementById('framesSent').textContent = frameCount;
                
                const now = Date.now();
                if (now - lastFpsTime >= 1000) {
                    document.getElementById('fpsCounter').textContent = `FPS: ${frameCount}`;
                    frameCount = 0;
                    lastFpsTime = now;
                }
            } catch (e) {
                console.error('Send error:', e);
            }
            
            setTimeout(sendFrames, 100);
        }
        
        // Initialize
        updateStatus('', 'Loading traffic cameras...');
        loadTrafficCameras();
    </script>
</body>
</html>
"""

MOBILE_CAMERA_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>🎥 CityFlux Camera</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh;
            color: white;
            overflow-x: hidden;
        }
        
        .header {
            background: rgba(0,0,0,0.5);
            padding: 15px;
            text-align: center;
            border-bottom: 2px solid #00ff88;
        }
        
        .header h1 {
            font-size: 1.3em;
            background: linear-gradient(90deg, #00ff88, #00d4ff);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        .container {
            padding: 15px;
            max-width: 600px;
            margin: 0 auto;
        }
        
        .status-card {
            background: rgba(255,255,255,0.1);
            border-radius: 15px;
            padding: 15px;
            margin-bottom: 15px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255,255,255,0.1);
        }
        
        .parking-select {
            width: 100%;
            padding: 15px;
            border-radius: 10px;
            border: 2px solid #00ff88;
            background: rgba(0,0,0,0.5);
            color: white;
            font-size: 1em;
            margin-bottom: 10px;
            cursor: pointer;
        }
        
        .parking-select option {
            background: #1a1a2e;
            color: white;
            padding: 10px;
        }
        
        .parking-info {
            display: flex;
            justify-content: space-between;
            padding: 10px;
            background: rgba(0,255,136,0.1);
            border-radius: 8px;
            font-size: 0.9em;
        }
        
        .status-indicator {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-top: 10px;
        }
        
        .status-dot {
            width: 12px;
            height: 12px;
            border-radius: 50%;
            animation: pulse 1.5s infinite;
        }
        
        .status-dot.connecting { background: #ffd700; }
        .status-dot.connected { background: #00ff88; }
        .status-dot.streaming { background: #00ff88; box-shadow: 0 0 20px #00ff88; }
        .status-dot.error { background: #ff4444; }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.7; transform: scale(1.1); }
        }
        
        .video-container {
            position: relative;
            width: 100%;
            aspect-ratio: 4/3;
            background: #000;
            border-radius: 15px;
            overflow: hidden;
            margin-bottom: 15px;
            border: 2px solid #333;
        }
        
        #videoPreview {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        
        .video-overlay {
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            padding: 10px;
            background: linear-gradient(180deg, rgba(0,0,0,0.7) 0%, transparent 100%);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .live-badge {
            background: #ff0000;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 0.7em;
            font-weight: bold;
            display: flex;
            align-items: center;
            gap: 5px;
            animation: pulse 1s infinite;
        }
        
        .live-badge::before {
            content: '';
            width: 8px;
            height: 8px;
            background: white;
            border-radius: 50%;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            margin-bottom: 15px;
        }
        
        .stat-box {
            background: rgba(0,0,0,0.3);
            padding: 15px 10px;
            border-radius: 10px;
            text-align: center;
        }
        
        .stat-value {
            font-size: 1.8em;
            font-weight: bold;
            margin-bottom: 5px;
        }
        
        .stat-value.green { color: #00ff88; }
        .stat-value.red { color: #ff4444; }
        .stat-value.yellow { color: #ffd700; }
        
        .stat-label {
            font-size: 0.7em;
            color: #888;
            text-transform: uppercase;
        }
        
        .btn {
            width: 100%;
            padding: 18px;
            border: none;
            border-radius: 12px;
            font-size: 1.1em;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
        }
        
        .btn-start {
            background: linear-gradient(135deg, #00ff88 0%, #00d4ff 100%);
            color: #000;
        }
        
        .btn-stop {
            background: linear-gradient(135deg, #ff4444 0%, #ff6b6b 100%);
            color: white;
        }
        
        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }
        
        .detection-list {
            max-height: 120px;
            overflow-y: auto;
            margin-top: 10px;
        }
        
        .detection-item {
            display: flex;
            justify-content: space-between;
            padding: 8px 10px;
            background: rgba(0,255,136,0.1);
            border-radius: 8px;
            margin-bottom: 5px;
            font-size: 0.85em;
        }
        
        .fps-counter {
            position: fixed;
            bottom: 10px;
            right: 10px;
            background: rgba(0,0,0,0.7);
            padding: 5px 10px;
            border-radius: 5px;
            font-size: 0.7em;
            color: #00ff88;
        }
        
        .loading {
            text-align: center;
            padding: 20px;
            color: #888;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🅿️ CityFlux AI Camera</h1>
    </div>
    
    <div class="container">
        <!-- Parking Selection -->
        <div class="status-card">
            <label style="color: #00ff88; font-weight: bold; margin-bottom: 10px; display: block;">
                📍 Select Parking Area:
            </label>
            <select class="parking-select" id="parkingSelect" onchange="onParkingChange()">
                <option value="">-- Loading Parking Areas --</option>
            </select>
            <div class="parking-info" id="parkingInfo" style="display: none;">
                <span>🅿️ <span id="parkingName">-</span></span>
                <span>Total: <span id="totalSlots">0</span> slots</span>
            </div>
            <div class="status-indicator">
                <div class="status-dot" id="statusDot"></div>
                <span id="statusText">Select a parking area to start</span>
            </div>
        </div>
        
        <div class="video-container">
            <video id="videoPreview" autoplay playsinline muted></video>
            <div class="video-overlay" id="videoOverlay" style="display: none;">
                <div class="live-badge">LIVE</div>
                <span id="aiStatus">🤖 YOLOv8</span>
            </div>
        </div>
        
        <div class="stats-grid">
            <div class="stat-box">
                <div class="stat-value green" id="vehicleCount">0</div>
                <div class="stat-label">Vehicles</div>
            </div>
            <div class="stat-box">
                <div class="stat-value yellow" id="availableSlots">-</div>
                <div class="stat-label">Available</div>
            </div>
            <div class="stat-box">
                <div class="stat-value red" id="occupancyRate">0%</div>
                <div class="stat-label">Occupancy</div>
            </div>
        </div>
        
        <button class="btn btn-start" id="startBtn" onclick="startCamera()" disabled>
            📹 Select Parking First
        </button>
        
        <button class="btn btn-stop" id="stopBtn" onclick="stopCamera()" style="display: none;">
            ⏹️ Stop Camera
        </button>
        
        <div class="status-card" id="detectionsCard" style="display: none;">
            <h3 style="margin-bottom: 10px;">🚗 Detected Vehicles</h3>
            <div class="detection-list" id="detectionList"></div>
        </div>
    </div>
    
    <div class="fps-counter" id="fpsCounter">FPS: --</div>

    <script>
        let ws = null;
        let stream = null;
        let isStreaming = false;
        let frameCount = 0;
        let lastFpsTime = Date.now();
        let selectedParking = null;
        let parkingAreas = [];
        
        const video = document.getElementById('videoPreview');
        const statusDot = document.getElementById('statusDot');
        const statusText = document.getElementById('statusText');
        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const videoOverlay = document.getElementById('videoOverlay');
        const parkingSelect = document.getElementById('parkingSelect');
        
        // Load parking areas on page load
        async function loadParkingAreas() {
            try {
                const response = await fetch('/api/parking-areas');
                const data = await response.json();
                parkingAreas = data.parking_areas || [];
                
                parkingSelect.innerHTML = '<option value="">-- Select Parking Area --</option>';
                
                if (parkingAreas.length === 0) {
                    parkingSelect.innerHTML += '<option value="" disabled>No parking areas found</option>';
                } else {
                    parkingAreas.forEach(p => {
                        const option = document.createElement('option');
                        option.value = p.id;
                        option.textContent = `${p.name || p.address} (${p.totalSlots || 0} slots)`;
                        parkingSelect.appendChild(option);
                    });
                }
            } catch (e) {
                console.error('Failed to load parking areas:', e);
                parkingSelect.innerHTML = '<option value="">Failed to load - Refresh page</option>';
            }
        }
        
        function onParkingChange() {
            const parkingId = parkingSelect.value;
            selectedParking = parkingAreas.find(p => p.id === parkingId);
            
            if (selectedParking) {
                document.getElementById('parkingInfo').style.display = 'flex';
                document.getElementById('parkingName').textContent = selectedParking.name || selectedParking.address;
                document.getElementById('totalSlots').textContent = selectedParking.totalSlots || 0;
                document.getElementById('availableSlots').textContent = selectedParking.availableSlots || selectedParking.totalSlots || 0;
                
                startBtn.disabled = false;
                startBtn.textContent = '📹 Start Camera';
                updateStatus('', 'Ready - Tap Start Camera');
            } else {
                document.getElementById('parkingInfo').style.display = 'none';
                startBtn.disabled = true;
                startBtn.textContent = '📹 Select Parking First';
            }
        }
        
        function updateStatus(status, text) {
            statusDot.className = 'status-dot ' + status;
            statusText.textContent = text;
        }
        
        async function startCamera() {
            if (!selectedParking) {
                alert('Please select a parking area first!');
                return;
            }
            
            try {
                updateStatus('connecting', 'Accessing camera...');
                startBtn.disabled = true;
                
                const constraints = {
                    video: {
                        facingMode: { ideal: 'environment' },
                        width: { ideal: 1280 },
                        height: { ideal: 720 }
                    }
                };
                
                stream = await navigator.mediaDevices.getUserMedia(constraints);
                video.srcObject = stream;
                
                updateStatus('connecting', 'Connecting to server...');
                
                // Connect WebSocket with parking_id
                const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
                const wsUrl = `${protocol}//${location.host}/ws/camera/${selectedParking.id}`;
                
                ws = new WebSocket(wsUrl);
                
                ws.onopen = () => {
                    updateStatus('streaming', '🔴 LIVE - Updating ' + (selectedParking.name || 'Parking'));
                    startBtn.style.display = 'none';
                    stopBtn.style.display = 'flex';
                    videoOverlay.style.display = 'flex';
                    parkingSelect.disabled = true;
                    isStreaming = true;
                    sendFrames();
                };
                
                ws.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    updateStats(data);
                };
                
                ws.onerror = (e) => {
                    console.error('WebSocket error:', e);
                    updateStatus('error', 'Connection error');
                };
                
                ws.onclose = () => {
                    if (isStreaming) {
                        updateStatus('error', 'Connection lost');
                        stopCamera();
                    }
                };
                
            } catch (error) {
                console.error('Camera error:', error);
                updateStatus('error', 'Camera access denied');
                startBtn.disabled = false;
            }
        }
        
        function stopCamera() {
            isStreaming = false;
            
            if (ws) {
                ws.close();
                ws = null;
            }
            
            if (stream) {
                stream.getTracks().forEach(track => track.stop());
                stream = null;
            }
            
            video.srcObject = null;
            startBtn.style.display = 'flex';
            startBtn.disabled = false;
            stopBtn.style.display = 'none';
            videoOverlay.style.display = 'none';
            parkingSelect.disabled = false;
            document.getElementById('detectionsCard').style.display = 'none';
            updateStatus('', 'Camera stopped');
        }
        
        function sendFrames() {
            if (!isStreaming || !ws || ws.readyState !== WebSocket.OPEN) return;
            
            const canvas = document.createElement('canvas');
            canvas.width = 640;
            canvas.height = 480;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, 640, 480);
            
            const frame = canvas.toDataURL('image/jpeg', 0.7);
            
            try {
                ws.send(JSON.stringify({
                    type: 'frame',
                    data: frame,
                    parking_id: selectedParking.id,
                    timestamp: Date.now()
                }));
                
                frameCount++;
                const now = Date.now();
                if (now - lastFpsTime >= 1000) {
                    document.getElementById('fpsCounter').textContent = `FPS: ${frameCount}`;
                    frameCount = 0;
                    lastFpsTime = now;
                }
            } catch (e) {
                console.error('Send error:', e);
            }
            
            setTimeout(sendFrames, 100);
        }
        
        function updateStats(data) {
            document.getElementById('vehicleCount').textContent = data.vehicle_count || 0;
            document.getElementById('availableSlots').textContent = data.available || 0;
            
            const total = data.total_slots || selectedParking?.totalSlots || 20;
            const occupied = data.occupied || 0;
            const rate = Math.round((occupied / total) * 100);
            document.getElementById('occupancyRate').textContent = rate + '%';
            
            if (data.detections && data.detections.length > 0) {
                document.getElementById('detectionsCard').style.display = 'block';
                const list = document.getElementById('detectionList');
                list.innerHTML = data.detections.map(d => `
                    <div class="detection-item">
                        <span>${d.emoji || '🚗'} ${d.type}</span>
                        <span>${d.confidence}%</span>
                    </div>
                `).join('');
            } else {
                document.getElementById('detectionsCard').style.display = 'none';
            }
            
            document.getElementById('aiStatus').textContent = 
                `🤖 ${data.ai_method === 'yolov8' ? 'YOLOv8' : 'AI'}`;
        }
        
        // Initialize
        updateStatus('', 'Loading parking areas...');
        loadParkingAreas();
    </script>
</body>
</html>
"""


# ==================== ROUTES ====================

@app.get("/", response_class=HTMLResponse)
async def home():
    """Home page with connection info"""
    ip = get_local_ip()
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>CityFlux AI Server</title>
        <style>
            body {{ font-family: Arial; background: #1a1a2e; color: white; padding: 40px; text-align: center; }}
            .card {{ background: rgba(255,255,255,0.1); padding: 30px; border-radius: 15px; max-width: 600px; margin: 0 auto; }}
            h1 {{ color: #00ff88; }}
            .subtitle {{ color: #00d4ff; margin-top: -10px; }}
            a {{ color: #00d4ff; text-decoration: none; }}
            .url {{ background: #000; padding: 15px; border-radius: 8px; margin: 15px 0; font-family: monospace; }}
            .btn {{ display: inline-block; background: linear-gradient(135deg, #00ff88, #00d4ff); color: #000; padding: 15px 30px; border-radius: 8px; font-weight: bold; margin: 10px; text-decoration: none; }}
            .btn-traffic {{ background: linear-gradient(135deg, #ff6b00, #ff0000); color: white; }}
            .section {{ margin: 30px 0; padding: 20px; background: rgba(0,0,0,0.3); border-radius: 10px; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>🚀 CityFlux AI Server v3.0</h1>
            <p class="subtitle">Real-Time Surveillance System with YOLOv8</p>
            <hr style="border-color: #333; margin: 20px 0;">
            
            <div class="section">
                <h3>🅿️ Parking Camera</h3>
                <p style="font-size: 0.9em; color: #888;">AI-Powered Parking Slot Detection</p>
                <div class="url">https://{ip}:8000/camera</div>
                <a href="/camera" class="btn">📹 Open Parking Camera</a>
            </div>

            <div class="section">
                <h3>🚦 Traffic Camera</h3>
                <p style="font-size: 0.9em; color: #888;">Live Traffic Monitoring & Broadcasting</p>
                <div class="url">https://{ip}:8000/traffic</div>
                <a href="/traffic" class="btn btn-traffic">📹 Open Traffic Camera</a>
            </div>
            
            <hr style="border-color: #333; margin: 20px 0;">
            <a href="/docs" class="btn">📚 API Docs</a>
            
            <p style="color: #666; margin-top: 20px; font-size: 0.8em;">
                Connect your mobile to the same WiFi/hotspot as this PC
            </p>
        </div>
    </body>
    </html>
    """


@app.get("/camera", response_class=HTMLResponse)
async def camera_page():
    """Mobile camera page - simple URL, no parking_id needed"""
    return HTMLResponse(content=MOBILE_CAMERA_HTML)


@app.get("/api/status")
async def get_status():
    """Get current parking status"""
    return {
        "server": "running",
        "ai_engine": "YOLOv8" if parking_ai.use_yolo else "OpenCV",
        "connected_cameras": len(connected_cameras),
        "connected_dashboards": len(connected_dashboards),
        "parking_data": parking_data or DEFAULT_PARKING
    }


@app.get("/api/parking-areas")
async def get_parking_areas():
    """Fetch all parking areas from Firebase REST API"""
    # Try Firebase REST API first
    areas = await fetch_parking_from_firebase()
    
    # If no areas from Firebase, use demo data
    if not areas:
        areas = [
            {"id": "demo_parking_1", "name": "Central Parking", "address": "Main Road", "totalSlots": 20, "availableSlots": 20, "parkingType": "paid"},
            {"id": "demo_parking_2", "name": "Market Parking", "address": "Market Area", "totalSlots": 15, "availableSlots": 15, "parkingType": "free"},
        ]
        print("⚠️ Using demo parking areas (Firebase fetch failed)")
    
    return {"parking_areas": areas, "count": len(areas)}


@app.get("/api/traffic-cameras")
async def get_traffic_cameras():
    """Fetch all traffic cameras from Firebase REST API"""
    cameras = await fetch_traffic_cameras_from_firebase()
    
    # If no cameras from Firebase, use demo data
    if not cameras:
        cameras = [
            {"id": "demo_traffic_1", "name": "Main Intersection", "location": "Downtown", "description": "Main traffic intersection camera"},
            {"id": "demo_traffic_2", "name": "Highway Exit", "location": "North Exit", "description": "Highway exit monitoring"},
        ]
        print("⚠️ Using demo traffic cameras (Firebase fetch failed)")
    
    return {"cameras": cameras, "count": len(cameras)}


# ==================== USB WEBCAM ENDPOINTS ====================

@app.get("/api/webcams")
async def list_webcams():
    """List available USB webcam devices"""
    devices = webcam_manager.enumerate_devices()
    return {
        "devices": [{"index": d.index, "name": d.name, "available": d.available} for d in devices],
        "count": len(devices)
    }


@app.get("/api/active-webcams")
async def list_active_webcams():
    """List currently active webcam streams"""
    return {
        "cameras": webcam_manager.get_active_cameras(),
        "count": len(webcam_manager.active_cameras)
    }


async def process_webcam_stream(camera_id: str):
    """Background task to continuously process webcam frames and broadcast updates.
    
    For PARKING mode: Background processing every 5 seconds (no lag)
    - Video stream shows smooth feed
    - AI detection (YOLO + OCR) runs every 5 seconds in background thread
    - Results are cached and used for overlay
    
    For TRAFFIC mode: Real-time processing (original behavior)
    """
    print(f"🎥 Starting background processing for {camera_id}")
    
    while camera_id in webcam_manager.active_cameras:
        try:
            # Use grab + retrieve for non-blocking read (reduces latency)
            cap = webcam_manager.active_cameras.get(camera_id)
            if cap is None:
                await asyncio.sleep(0.1)
                continue
            
            ret = cap.grab()
            if not ret:
                await asyncio.sleep(0.05)
                continue
            
            ret, frame = cap.retrieve()
            if not ret or frame is None:
                await asyncio.sleep(0.05)
                continue
            
            info = webcam_manager.camera_info.get(camera_id, {})
            mode = info.get("mode", "parking")
            target_name = info.get("target_name", "Unknown")
            total_slots = info.get("total_slots", 20)
            target_id = info.get("target_id", "")
            
            # === PARKING MODE: BACKGROUND PROCESSING (NO LAG) ===
            if mode == "parking":
                # Check if we should process a new frame (every 5 seconds)
                if should_process_parking_frame(camera_id):
                    # Submit frame for background processing (non-blocking)
                    frame_copy = frame.copy()
                    background_executor.submit(
                        process_parking_frame_background,
                        frame_copy, camera_id, total_slots, target_name
                    )
                    print(f"📸 Background: Captured frame for {camera_id}")
                
                # Get cached detection results (from last background processing)
                cached = get_cached_parking_detection(camera_id)
                detections = cached.get("detections", [])
                vehicle_counts = cached.get("vehicle_counts", {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0})
                occupied = cached.get("occupied", 0)
                available = cached.get("available", total_slots)
                
                # Apply smoothing to reduce flickering
                occupied = parking_ai.get_smoothed_count(camera_id, occupied)
                occupied = min(occupied, total_slots)
                available = max(0, total_slots - occupied)
                
                # === ILLEGAL PARKING DETECTION ===
                current_vehicle_count = len(detections)
                prev_count = previous_vehicle_counts.get(target_id, 0)
                
                if available == 0 and current_vehicle_count > prev_count and prev_count > 0:
                    print(f"🚨 ILLEGAL PARKING DETECTED at {target_name}!")
                    print(f"   Available: {available}, Vehicles: {prev_count} → {current_vehicle_count}")
                    
                    asyncio.create_task(create_illegal_parking_violation(
                        parking_id=target_id,
                        parking_name=target_name,
                        total_slots=total_slots,
                        current_vehicles=current_vehicle_count,
                        frame=frame,
                        detections=detections
                    ))
                
                previous_vehicle_counts[target_id] = current_vehicle_count
                
                # Draw overlay using CACHED detections (smooth video, no lag)
                processed_frame = parking_ai.draw_professional_overlay(
                    frame, detections, {
                        "total_slots": total_slots,
                        "occupied": occupied,
                        "available": available,
                        "vehicle_counts": vehicle_counts,
                        "name": f"[WEBCAM] {target_name}"
                    }
                )
                
                # Add "Background Processing" indicator
                cv2.putText(processed_frame, "BG: 5s", (processed_frame.shape[1] - 80, 60),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
                
            else:
                # === TRAFFIC MODE: REAL-TIME PROCESSING (FAST) ===
                detections = parking_ai.detect_vehicles_fast(frame)
                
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
                occupied = parking_ai.get_smoothed_count(camera_id, raw_occupied)
                occupied = min(occupied, total_slots)
                available = max(0, total_slots - occupied)
                
                # Draw overlay
                processed_frame = parking_ai.draw_professional_overlay(
                    frame, detections, {
                        "total_slots": total_slots,
                        "occupied": occupied,
                        "available": available,
                        "vehicle_counts": vehicle_counts,
                        "name": f"[WEBCAM] {target_name}"
                    }
                )
            
            # Encode frame with optimized quality
            _, buffer = cv2.imencode('.jpg', processed_frame, [
                cv2.IMWRITE_JPEG_QUALITY, 75,
                cv2.IMWRITE_JPEG_OPTIMIZE, 1
            ])
            frame_bytes = buffer.tobytes()
            
            # Store with target_id for dashboard
            if mode == "parking":
                latest_frames[target_id] = frame_bytes
                latest_frames[camera_id] = frame_bytes
            else:
                latest_traffic_frames[target_id] = frame_bytes
                latest_traffic_frames[camera_id] = frame_bytes
            
            # Encode to base64 for WebSocket
            processed_b64 = base64.b64encode(buffer).decode('utf-8')
            
            # Broadcast to dashboards
            if mode == "parking":
                await broadcast_to_dashboards(target_id, {
                    "parking_id": target_id,
                    "parking_name": target_name,
                    "vehicle_count": len(detections),
                    "occupied": occupied,
                    "available": available,
                    "total_slots": total_slots,
                    "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                    "vehicle_counts": vehicle_counts,
                    "detections": detections,
                    "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                    "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                    "timestamp": datetime.now().isoformat(),
                    "camera_source": "USB_WEBCAM",
                    "processing_mode": "background_5s"
                })
                
                # Update Firebase periodically (less frequent for background mode)
                if parking_ai.frame_count % 30 == 0:
                    await update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                
                # Update parking data
                if target_id in parking_data:
                    parking_data[target_id]["camera_connected"] = True
                else:
                    parking_data[target_id] = {
                        "id": target_id,
                        "name": target_name,
                        "total_slots": total_slots,
                        "occupied": occupied,
                        "available": available,
                        "camera_connected": True
                    }
            else:
                # Traffic mode
                await broadcast_to_traffic_dashboards(target_id, {
                    "camera_id": target_id,
                    "camera_name": target_name,
                    "vehicle_count": len(detections),
                    "vehicle_counts": vehicle_counts,
                    "detections": detections,
                    "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                    "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                    "timestamp": datetime.now().isoformat(),
                    "status": "streaming",
                    "camera_source": "USB_WEBCAM"
                })
                
                # Mark as connected
                connected_traffic_cameras[target_id] = None
            
        except Exception as e:
            print(f"❌ Webcam processing error for {camera_id}: {e}")
        
        await asyncio.sleep(0.05)  # ~20 FPS for smooth video (detection is cached)
    
    print(f"⏹️ Background processing stopped for {camera_id}")


@app.post("/api/start-webcam")
async def start_webcam(
    device_index: int = Query(..., description="Webcam device index (0, 1, 2...)"),
    mode: str = Query(..., description="parking or traffic"),
    target_id: str = Query(..., description="Parking area ID or Traffic camera ID"),
    target_name: str = Query("", description="Name for display"),
    total_slots: int = Query(20, description="Total parking slots (for parking mode)")
):
    """Start USB webcam stream for detection"""
    camera_mode = CameraMode.PARKING if mode == "parking" else CameraMode.TRAFFIC
    camera_id = f"webcam_{mode}_{target_id}"
    
    success = webcam_manager.start_camera(
        camera_id=camera_id,
        device_index=device_index,
        mode=camera_mode,
        target_id=target_id,
        target_name=target_name,
        total_slots=total_slots
    )
    
    if success:
        # Mark camera as connected in dashboard
        if mode == "parking":
            connected_cameras[target_id] = None  # Mark as connected (no WebSocket for webcam)
            parking_data[target_id] = {
                "id": target_id,
                "name": target_name,
                "total_slots": total_slots,
                "occupied": 0,
                "available": total_slots,
                "camera_connected": True,
                "camera_source": "USB_WEBCAM"
            }
        else:
            # Mark traffic camera as connected
            connected_traffic_cameras[target_id] = None
            print(f"✅ Traffic camera {target_id} marked as connected")
            
            # Send initial WebSocket message to dashboards
            asyncio.create_task(broadcast_to_traffic_dashboards(target_id, {
                "camera_id": target_id,
                "camera_name": target_name,
                "vehicle_count": 0,
                "vehicle_counts": {},
                "detections": [],
                "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                "timestamp": datetime.now().isoformat(),
                "status": "connected",
                "camera_source": "USB_WEBCAM"
            }))
        
        # Start background processing task
        asyncio.create_task(process_webcam_stream(camera_id))
        
        return {"success": True, "camera_id": camera_id, "target_id": target_id, "message": f"Webcam started for {mode} detection"}
    else:
        # Check what went wrong
        error_msg = "Failed to start webcam"
        
        # Check if camera_id already exists
        if f"webcam_{mode}_{target_id}" in webcam_manager.active_cameras:
            error_msg = f"This {mode} camera is already running. Stop it first."
        # Check if device is in use
        elif not any(info.get("device_index") == device_index for info in webcam_manager.camera_info.values()):
            error_msg = f"Camera device {device_index} could not be opened. Check if another app is using it (Chrome, Teams, Camera app)."
        else:
            error_msg = f"Device {device_index} may be in use by another stream."
        
        print(f"❌ Failed to start webcam: {error_msg}")
        raise HTTPException(status_code=400, detail=error_msg)


@app.post("/api/stop-webcam")
async def stop_webcam(camera_id: str = Query(...)):
    """Stop a USB webcam stream"""
    # Extract target_id from camera_id
    info = webcam_manager.camera_info.get(camera_id, {})
    target_id = info.get("target_id", "")
    mode = info.get("mode", "parking")
    
    success = webcam_manager.stop_camera(camera_id)
    
    if success and target_id:
        # Mark as disconnected
        if mode == "parking":
            if target_id in connected_cameras:
                del connected_cameras[target_id]
            if target_id in parking_data:
                parking_data[target_id]["camera_connected"] = False
        else:
            if target_id in connected_traffic_cameras:
                del connected_traffic_cameras[target_id]
    
    return {"success": success, "camera_id": camera_id}


@app.get("/api/parking-processing-config")
async def get_parking_processing_config():
    """Get current parking background processing configuration"""
    return {
        "processing_interval_seconds": PARKING_PROCESS_INTERVAL,
        "cached_cameras": list(parking_detection_cache.keys()),
        "description": "Parking mode captures frame every N seconds for AI processing (YOLO + OCR) in background thread. Video stream remains smooth."
    }


@app.post("/api/parking-processing-config")
async def set_parking_processing_config(interval: int = Query(5, ge=1, le=30, description="Processing interval in seconds (1-30)")):
    """Set parking background processing interval (default: 5 seconds)"""
    global PARKING_PROCESS_INTERVAL
    PARKING_PROCESS_INTERVAL = float(interval)
    print(f"⚙️ Parking processing interval set to {interval} seconds")
    return {
        "success": True,
        "processing_interval_seconds": PARKING_PROCESS_INTERVAL,
        "message": f"Parking AI will now process frames every {interval} seconds"
    }


@app.get("/webcam-stream/{camera_id}")
async def webcam_mjpeg_stream(camera_id: str):
    """MJPEG stream from USB webcam with AI detection overlay.
    
    For PARKING mode: Uses background processing every 5 seconds to reduce lag.
    - Displays smooth video stream (no lag)
    - AI detection runs every 5 seconds in background
    - Number plates and vehicle counts updated from cached results
    
    For TRAFFIC mode: Real-time processing (original behavior)
    """
    from fastapi.responses import StreamingResponse
    
    async def generate():
        while camera_id in webcam_manager.active_cameras:
            try:
                frame = webcam_manager.read_frame(camera_id)
                
                if frame is None:
                    await asyncio.sleep(0.1)
                    continue
                
                info = webcam_manager.camera_info.get(camera_id, {})
                mode = info.get("mode", "parking")
                target_name = info.get("target_name", "Unknown")
                total_slots = info.get("total_slots", 20)
                target_id = info.get("target_id", "")
                
                # === PARKING MODE: BACKGROUND PROCESSING (NO LAG) ===
                if mode == "parking":
                    # Check if we should process a new frame (every 5 seconds)
                    if should_process_parking_frame(camera_id):
                        # Submit frame for background processing (non-blocking)
                        frame_copy = frame.copy()
                        background_executor.submit(
                            process_parking_frame_background,
                            frame_copy, camera_id, total_slots, target_name
                        )
                        print(f"📸 Captured frame for background processing: {camera_id}")
                    
                    # Get cached detection results (from last background processing)
                    cached = get_cached_parking_detection(camera_id)
                    detections = cached.get("detections", [])
                    vehicle_counts = cached.get("vehicle_counts", {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0})
                    occupied = cached.get("occupied", 0)
                    available = cached.get("available", total_slots)
                    detected_plates = cached.get("detected_plates", [])
                    
                    # Check for illegal parking using cached results
                    current_vehicle_count = len(detections)
                    prev_count = previous_vehicle_counts.get(target_id, 0)
                    
                    if available == 0 and current_vehicle_count > prev_count and prev_count > 0:
                        print(f"🚨 ILLEGAL PARKING (MJPEG) at {target_name}!")
                        asyncio.create_task(create_illegal_parking_violation(
                            parking_id=target_id,
                            parking_name=target_name,
                            total_slots=total_slots,
                            current_vehicles=current_vehicle_count,
                            frame=frame,
                            detections=detections
                        ))
                    
                    previous_vehicle_counts[target_id] = current_vehicle_count
                    
                    # Draw overlay using CACHED detections (smooth, no lag)
                    processed_frame = parking_ai.draw_professional_overlay(
                        frame, detections, {
                            "total_slots": total_slots,
                            "occupied": occupied,
                            "available": available,
                            "vehicle_counts": vehicle_counts,
                            "name": f"[WEBCAM] {target_name}"
                        }
                    )
                    
                    # Add "Background Processing" indicator
                    cv2.putText(processed_frame, "BG-PROCESS: 5s", (processed_frame.shape[1] - 150, 60),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
                    
                else:
                    # === TRAFFIC MODE: REAL-TIME PROCESSING (FAST) ===
                    detections = parking_ai.detect_vehicles_fast(frame)
                    
                    # Calculate stats
                    occupied_slots = 0
                    vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                    
                    for det in detections:
                        v_type = det.get("type", "car")
                        slot_size = det.get("slot_size", 1)
                        occupied_slots += slot_size
                        if v_type in vehicle_counts:
                            vehicle_counts[v_type] += 1
                    
                    occupied = int(min(total_slots, round(occupied_slots)))
                    available = max(0, total_slots - occupied)
                    
                    # Draw overlay
                    processed_frame = parking_ai.draw_professional_overlay(
                        frame, detections, {
                            "total_slots": total_slots,
                            "occupied": occupied,
                            "available": available,
                            "vehicle_counts": vehicle_counts,
                            "name": f"[WEBCAM] {target_name}"
                        }
                    )
                
                # Encode frame
                _, buffer = cv2.imencode('.jpg', processed_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                frame_bytes = buffer.tobytes()
                
                # IMPORTANT: Store with target_id (actual parking/traffic ID) for dashboard
                if mode == "parking":
                    latest_frames[target_id] = frame_bytes
                    # Also store with camera_id for webcam control panel
                    latest_frames[camera_id] = frame_bytes
                else:
                    latest_traffic_frames[target_id] = frame_bytes
                    latest_traffic_frames[camera_id] = frame_bytes
                
                # Encode processed frame to base64 for WebSocket
                processed_b64 = base64.b64encode(buffer).decode('utf-8')
                
                # Broadcast to dashboards with WebSocket (use target_id for dashboard)
                if mode == "parking":
                    await broadcast_to_dashboards(target_id, {
                        "parking_id": target_id,
                        "parking_name": target_name,
                        "vehicle_count": len(detections),
                        "occupied": occupied,
                        "available": available,
                        "total_slots": total_slots,
                        "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                        "vehicle_counts": vehicle_counts,
                        "detections": detections,
                        "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                        "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                        "timestamp": datetime.now().isoformat(),
                        "camera_source": "USB_WEBCAM",
                        "processing_mode": "background_5s"
                    })
                else:
                    # Traffic mode - broadcast to traffic dashboards
                    await broadcast_to_traffic_dashboards(target_id, {
                        "camera_id": target_id,
                        "camera_name": target_name,
                        "vehicle_count": len(detections),
                        "vehicle_counts": vehicle_counts,
                        "detections": detections,
                        "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                        "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                        "timestamp": datetime.now().isoformat(),
                        "status": "streaming",
                        "camera_source": "USB_WEBCAM"
                    })
                
                # Update Firebase periodically (every ~10 frames for parking)
                if mode == "parking" and parking_ai.frame_count % 30 == 0:  # Less frequent for background mode
                    await update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                
                # Mark camera as connected
                if mode == "parking":
                    if target_id in parking_data:
                        parking_data[target_id]["camera_connected"] = True
                    else:
                        parking_data[target_id] = {
                            "id": target_id,
                            "name": target_name,
                            "total_slots": total_slots,
                            "occupied": occupied,
                            "available": available,
                            "camera_connected": True
                        }
                else:
                    # Mark traffic camera as connected
                    connected_traffic_cameras[target_id] = None
                
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                
            except Exception as e:
                print(f"Webcam stream error: {e}")
                await asyncio.sleep(0.1)
            
            await asyncio.sleep(0.033)  # ~30 FPS
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


@app.get("/traffic", response_class=HTMLResponse)
async def traffic_camera_page():
    """Mobile traffic camera page"""
    return HTMLResponse(content=MOBILE_TRAFFIC_HTML)


# ==================== WEBCAM CONTROL PAGE ====================

WEBCAM_CONTROL_HTML = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🎥 CityFlux USB Webcam Control</title>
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
        .container { max-width: 1200px; margin: 0 auto; }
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
        }
        .form-group { margin-bottom: 15px; }
        .form-group label {
            display: block;
            margin-bottom: 5px;
            color: #888;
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
            width: 100%;
            margin-top: 10px;
            transition: all 0.3s;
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
        .btn:hover { transform: translateY(-2px); }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; }
        .video-container {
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
        }
        .status-badge.online {
            background: rgba(0, 255, 136, 0.2);
            color: #00ff88;
        }
        .status-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #00ff88;
            animation: pulse 1s infinite;
        }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        .device-item {
            display: flex;
            justify-content: space-between;
            padding: 10px;
            background: rgba(0,0,0,0.3);
            border-radius: 8px;
            margin-bottom: 8px;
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
        #log {
            background: rgba(0,0,0,0.5);
            padding: 15px;
            border-radius: 10px;
            font-family: monospace;
            max-height: 150px;
            overflow-y: auto;
        }
        .log-entry { padding: 3px 0; border-bottom: 1px solid rgba(255,255,255,0.1); }
        .log-entry.success { color: #00ff88; }
        .log-entry.error { color: #ff4444; }
        .log-entry.info { color: #00d4ff; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎥 CityFlux USB Webcam Control</h1>
            <p>Zebion Webcam / CCTV Detection for Traffic & Parking</p>
            <div style="margin-top: 10px;">
                <span class="status-badge online" id="serverStatus">
                    <span class="status-dot"></span>
                    <span id="aiStatus">Checking...</span>
                </span>
            </div>
        </div>
        
        <div class="grid">
            <div class="card">
                <h2>📷 USB Webcam Devices</h2>
                <button class="btn btn-secondary" onclick="refreshDevices()">🔄 Scan for Webcams</button>
                <div id="deviceList" style="margin-top: 15px;">
                    <p style="color: #888;">Click scan to find webcams...</p>
                </div>
            </div>
            
            <div class="card">
                <h2>🅿️ Parking Detection</h2>
                <div class="form-group">
                    <label>Select Webcam</label>
                    <select id="parkingWebcam"><option value="">-- Scan first --</option></select>
                </div>
                <div class="form-group">
                    <label>Select Parking Area</label>
                    <select id="parkingArea"><option value="">-- Loading... --</option></select>
                </div>
                <button class="btn btn-primary" onclick="startParking()">▶️ Start Parking Detection</button>
            </div>
            
            <div class="card">
                <h2>🚦 Traffic Detection</h2>
                <div class="form-group">
                    <label>Select Webcam</label>
                    <select id="trafficWebcam"><option value="">-- Scan first --</option></select>
                </div>
                <div class="form-group">
                    <label>Select Traffic Camera</label>
                    <select id="trafficCamera"><option value="">-- Loading... --</option></select>
                </div>
                <button class="btn btn-secondary" onclick="startTraffic()">▶️ Start Traffic Detection</button>
            </div>
        </div>
        
        <div class="card">
            <h2>📡 Active Webcam Streams</h2>
            <div id="activeStreams"><p style="color: #888;">No active streams</p></div>
        </div>
        
        <div class="card" id="previewCard" style="display: none;">
            <h2>📺 Live Preview</h2>
            <div class="video-container">
                <img id="previewImg" src="" alt="Live Preview">
            </div>
            <button class="btn btn-danger" onclick="stopCurrent()">⏹️ Stop Stream</button>
        </div>
        
        <div class="card">
            <h2>📋 Log</h2>
            <div id="log"></div>
        </div>
    </div>
    
    <script>
        let currentStreamId = null;
        let parkingAreas = [];
        let trafficCameras = [];
        
        document.addEventListener('DOMContentLoaded', () => {
            checkStatus();
            loadParkingAreas();
            loadTrafficCameras();
            refreshDevices();
            setInterval(loadActiveStreams, 3000);
        });
        
        function log(msg, type = 'info') {
            const el = document.getElementById('log');
            el.innerHTML = `<div class="log-entry ${type}">[${new Date().toLocaleTimeString()}] ${msg}</div>` + el.innerHTML;
        }
        
        async function checkStatus() {
            try {
                const r = await fetch('/api/status');
                const d = await r.json();
                document.getElementById('aiStatus').textContent = d.ai_engine + ' Ready';
            } catch (e) {
                document.getElementById('aiStatus').textContent = 'Offline';
            }
        }
        
        async function refreshDevices() {
            log('Scanning USB webcams...', 'info');
            try {
                const r = await fetch('/api/webcams');
                const d = await r.json();
                const devices = d.devices || [];
                
                const list = document.getElementById('deviceList');
                const ps = document.getElementById('parkingWebcam');
                const ts = document.getElementById('trafficWebcam');
                
                if (devices.length === 0) {
                    list.innerHTML = '<p style="color:#ff4444;">No webcams found</p>';
                    ps.innerHTML = '<option value="">No webcams</option>';
                    ts.innerHTML = '<option value="">No webcams</option>';
                    log('No webcams detected', 'error');
                    return;
                }
                
                list.innerHTML = devices.map(d => 
                    `<div class="device-item"><span>📷 ${d.name}</span><span style="color:#00ff88;">Index: ${d.index}</span></div>`
                ).join('');
                
                const opts = '<option value="">-- Select --</option>' + 
                    devices.map(d => `<option value="${d.index}">${d.name}</option>`).join('');
                ps.innerHTML = opts;
                ts.innerHTML = opts;
                
                log(`Found ${devices.length} webcam(s)`, 'success');
            } catch (e) {
                log('Scan failed: ' + e.message, 'error');
            }
        }
        
        async function loadParkingAreas() {
            try {
                const r = await fetch('/api/parking-areas');
                const d = await r.json();
                parkingAreas = d.parking_areas || [];
                
                const sel = document.getElementById('parkingArea');
                sel.innerHTML = '<option value="">-- Select --</option>' +
                    parkingAreas.map(p => `<option value="${p.id}" data-name="${p.name}" data-slots="${p.totalSlots}">${p.name} (${p.totalSlots} slots)</option>`).join('');
            } catch (e) { log('Load parking failed', 'error'); }
        }
        
        async function loadTrafficCameras() {
            try {
                const r = await fetch('/api/traffic-cameras');
                const d = await r.json();
                trafficCameras = d.cameras || [];
                
                const sel = document.getElementById('trafficCamera');
                sel.innerHTML = '<option value="">-- Select --</option>' +
                    trafficCameras.map(c => `<option value="${c.id}" data-name="${c.name}">${c.name} - ${c.location || ''}</option>`).join('');
            } catch (e) { log('Load traffic failed', 'error'); }
        }
        
        async function loadActiveStreams() {
            try {
                const r = await fetch('/api/active-webcams');
                const d = await r.json();
                const el = document.getElementById('activeStreams');
                
                if (d.cameras.length === 0) {
                    el.innerHTML = '<p style="color:#888;">No active streams</p>';
                    return;
                }
                
                el.innerHTML = d.cameras.map(c => `
                    <div class="stream-item">
                        <div>
                            <strong>${c.mode === 'parking' ? '🅿️' : '🚦'} ${c.target_name}</strong><br>
                            <small>Device ${c.device_index}</small>
                        </div>
                        <button class="btn btn-danger" style="width:auto;padding:8px 15px;" onclick="stopStream('${c.camera_id}')">⏹️</button>
                    </div>
                `).join('');
            } catch (e) {}
        }
        
        async function startParking() {
            const idx = document.getElementById('parkingWebcam').value;
            const sel = document.getElementById('parkingArea');
            const id = sel.value;
            const name = sel.options[sel.selectedIndex]?.dataset?.name || '';
            const slots = sel.options[sel.selectedIndex]?.dataset?.slots || 20;
            
            if (!idx || !id) { alert('Select webcam and parking area'); return; }
            
            try {
                const r = await fetch(`/api/start-webcam?device_index=${idx}&mode=parking&target_id=${id}&target_name=${encodeURIComponent(name)}&total_slots=${slots}`, { method: 'POST' });
                const d = await r.json();
                
                if (d.success) {
                    log(`Started parking detection: ${name}`, 'success');
                    currentStreamId = d.camera_id;
                    showPreview(d.camera_id);
                    loadActiveStreams();
                } else { log('Failed to start', 'error'); }
            } catch (e) { log('Error: ' + e.message, 'error'); }
        }
        
        async function startTraffic() {
            const idx = document.getElementById('trafficWebcam').value;
            const sel = document.getElementById('trafficCamera');
            const id = sel.value;
            const name = sel.options[sel.selectedIndex]?.dataset?.name || '';
            
            if (!idx || !id) { alert('Select webcam and traffic camera'); return; }
            
            try {
                const r = await fetch(`/api/start-webcam?device_index=${idx}&mode=traffic&target_id=${id}&target_name=${encodeURIComponent(name)}`, { method: 'POST' });
                const d = await r.json();
                
                if (d.success) {
                    log(`Started traffic detection: ${name}`, 'success');
                    currentStreamId = d.camera_id;
                    showPreview(d.camera_id);
                    loadActiveStreams();
                } else { log('Failed to start', 'error'); }
            } catch (e) { log('Error: ' + e.message, 'error'); }
        }
        
        async function stopStream(cid) {
            try {
                await fetch(`/api/stop-webcam?camera_id=${cid}`, { method: 'POST' });
                log('Stream stopped', 'success');
                if (currentStreamId === cid) hidePreview();
                loadActiveStreams();
            } catch (e) { log('Stop failed', 'error'); }
        }
        
        function stopCurrent() { if (currentStreamId) stopStream(currentStreamId); }
        
        function showPreview(cid) {
            document.getElementById('previewCard').style.display = 'block';
            document.getElementById('previewImg').src = `/webcam-stream/${cid}`;
        }
        
        function hidePreview() {
            document.getElementById('previewCard').style.display = 'none';
            document.getElementById('previewImg').src = '';
            currentStreamId = null;
        }
    </script>
</body>
</html>
'''


@app.get("/webcam", response_class=HTMLResponse)
async def webcam_control_page():
    """USB Webcam control panel"""
    return HTMLResponse(content=WEBCAM_CONTROL_HTML)


# ==================== WEBSOCKET HANDLERS ====================

@app.websocket("/ws/camera/{parking_id}")
async def camera_websocket_with_parking(websocket: WebSocket, parking_id: str):
    """Handle mobile camera connection for specific parking area"""
    await websocket.accept()
    connected_cameras[parking_id] = websocket
    
    print(f"📹 Camera connected for parking: {parking_id}")
    
    # Get parking info from Firebase REST API
    total_slots = 20
    parking_name = parking_id
    
    try:
        url = f"{FIRESTORE_URL}/parking/{parking_id}?key={FIREBASE_CONFIG['apiKey']}"
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            if response.status_code == 200:
                doc = response.json()
                fields = doc.get("fields", {})
                
                # Helper function
                def get_val(field):
                    if not field:
                        return None
                    return field.get("stringValue") or field.get("integerValue") or field.get("booleanValue")
                
                total_slots = int(get_val(fields.get("totalSlots")) or 20)
                parking_name = get_val(fields.get("name")) or get_val(fields.get("address")) or parking_id
                print(f"📊 Parking: {parking_name}, Total Slots: {total_slots}")
    except Exception as e:
        print(f"⚠️ Could not fetch parking info: {e}")
    
    # Initialize parking data
    parking_data[parking_id] = {
        "id": parking_id,
        "name": parking_name,
        "total_slots": total_slots,
        "occupied": 0,
        "available": total_slots,
        "camera_connected": True
    }
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "frame":
                frame_data = data.get("data", "")
                
                if frame_data.startswith("data:image"):
                    img_data = base64.b64decode(frame_data.split(",")[1])
                    np_arr = np.frombuffer(img_data, np.uint8)
                    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                    
                    if frame is not None:
                        # AI Detection
                        detections = parking_ai.detect_vehicles(frame)
                        
                        # Calculate slots
                        occupied_slots = 0
                        vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                        
                        for det in detections:
                            v_type = det.get("type", "car")
                            slot_size = det.get("slot_size", 1)
                            occupied_slots += slot_size
                            if v_type in vehicle_counts:
                                vehicle_counts[v_type] += 1
                        
                        occupied = int(min(total_slots, round(occupied_slots)))
                        available = max(0, total_slots - occupied)
                        
                        # === ILLEGAL PARKING DETECTION ===
                        current_vehicle_count = len(detections)
                        prev_count = previous_vehicle_counts.get(parking_id, 0)
                        
                        # If available slots = 0 AND vehicle count increased → ILLEGAL PARKING
                        if available == 0 and current_vehicle_count > prev_count and prev_count > 0:
                            print(f"🚨 ILLEGAL PARKING DETECTED (Mobile) at {parking_name}!")
                            asyncio.create_task(create_illegal_parking_violation(
                                parking_id=parking_id,
                                parking_name=parking_name,
                                total_slots=total_slots,
                                current_vehicles=current_vehicle_count,
                                frame=frame,
                                detections=detections
                            ))
                        
                        # Update previous count
                        previous_vehicle_counts[parking_id] = current_vehicle_count
                        
                        # Draw overlay
                        processed_frame = parking_ai.draw_professional_overlay(
                            frame, detections, {
                                "total_slots": total_slots,
                                "occupied": occupied,
                                "available": available,
                                "vehicle_counts": vehicle_counts,
                                "name": parking_name
                            }
                        )
                        
                        _, buffer = cv2.imencode('.jpg', processed_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                        processed_b64 = base64.b64encode(buffer).decode('utf-8')
                        
                        latest_frames[parking_id] = buffer.tobytes()
                        
                        # Check for violations (over-capacity)
                        is_violation = len(detections) > total_slots if total_slots > 0 else False
                        over_count = max(0, len(detections) - total_slots) if total_slots > 0 else 0
                        violation_data = None
                        
                        if is_violation:
                            # Get parking info for violation
                            parking_info = {
                                "id": parking_id,
                                "name": parking_name,
                                "address": current_parking.get("address", ""),
                                "latitude": current_parking.get("latitude", 0),
                                "longitude": current_parking.get("longitude", 0),
                                "totalSlots": total_slots
                            }
                            
                            stats = {
                                "vehicle_count": len(detections),
                                "total_slots": total_slots
                            }
                            
                            violation = violation_detector.check_over_capacity(stats, parking_info)
                            
                            if violation:
                                print(f"🚨 VIOLATION DETECTED: {parking_name} - {len(detections)} vehicles in {total_slots} slots!")
                                
                                # Capture evidence frame
                                evidence_b64 = violation_detector.capture_evidence(processed_frame)
                                
                                # Try to detect number plates for extra vehicles
                                if len(detections) > total_slots:
                                    extra_vehicle = detections[-1]  # Last detected vehicle
                                    plate = violation_detector.detect_number_plate(frame, extra_vehicle)
                                    if plate:
                                        violation["vehicleInfo"] = plate
                                        print(f"📝 Number plate detected: {plate}")
                                
                                # Upload to Firebase
                                asyncio.create_task(upload_violation_to_firebase(violation, evidence_b64))
                                
                                violation_data = violation
                        
                        response_data = {
                            "parking_id": parking_id,
                            "parking_name": parking_name,
                            "vehicle_count": len(detections),
                            "occupied": occupied,
                            "available": available,
                            "total_slots": total_slots,
                            "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                            "vehicle_counts": vehicle_counts,
                            "detections": detections,
                            "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                            "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                            "timestamp": datetime.now().isoformat(),
                            "is_violation": is_violation,
                            "over_count": over_count,
                            "violation": violation_data
                        }
                        
                        # Send to mobile
                        await websocket.send_json(response_data)
                        
                        # Broadcast to dashboards
                        await broadcast_to_dashboards(parking_id, response_data)
                        
                        # Update Firebase (every 5 frames to avoid too many writes)
                        if parking_ai.frame_count % 5 == 0:
                            await update_parking_in_firebase(parking_id, available, occupied, vehicle_counts)
                        
                        # Update local data
                        parking_data[parking_id].update({
                            "occupied": occupied,
                            "available": available,
                            "vehicle_count": len(detections)
                        })
                        
    except WebSocketDisconnect:
        print(f"📹 Camera disconnected: {parking_id}")
    except Exception as e:
        print(f"Camera error: {e}")
    finally:
        if parking_id in connected_cameras:
            del connected_cameras[parking_id]
        if parking_id in parking_data:
            parking_data[parking_id]["camera_connected"] = False


@app.websocket("/ws/camera")
async def camera_websocket(websocket: WebSocket):
    """Handle mobile camera connection"""
    await websocket.accept()
    camera_id = f"cam_{datetime.now().strftime('%H%M%S')}"
    connected_cameras[camera_id] = websocket
    
    print(f"📹 Camera connected: {camera_id}")
    
    # Initialize parking data for this camera
    parking_data[camera_id] = {
        **DEFAULT_PARKING,
        "id": camera_id,
        "camera_connected": True
    }
    
    try:
        while True:
            # Receive frame from mobile
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "frame":
                frame_data = data.get("data", "")
                
                if frame_data.startswith("data:image"):
                    # Decode base64 image
                    img_data = base64.b64decode(frame_data.split(",")[1])
                    np_arr = np.frombuffer(img_data, np.uint8)
                    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                    
                    if frame is not None:
                        # AI Detection - detects ALL vehicle types
                        detections = parking_ai.detect_vehicles(frame)
                        
                        # Calculate parking stats based on vehicle slot sizes
                        total_slots = parking_data[camera_id].get("total_slots", 20)
                        
                        # Calculate occupied slots based on vehicle type
                        # Different vehicles take different slot sizes
                        occupied_slots = 0
                        vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                        
                        for det in detections:
                            v_type = det.get("type", "car")
                            slot_size = det.get("slot_size", 1)
                            occupied_slots += slot_size
                            if v_type in vehicle_counts:
                                vehicle_counts[v_type] += 1
                        
                        # Round up occupied slots
                        occupied = int(min(total_slots, round(occupied_slots)))
                        available = max(0, total_slots - occupied)
                        
                        # === ILLEGAL PARKING DETECTION ===
                        current_vehicle_count = len(detections)
                        prev_count = previous_vehicle_counts.get(camera_id, 0)
                        
                        # If available slots = 0 AND vehicle count increased → ILLEGAL PARKING
                        if available == 0 and current_vehicle_count > prev_count and prev_count > 0:
                            print(f"🚨 ILLEGAL PARKING (Stream) at {camera_id}!")
                            asyncio.create_task(create_illegal_parking_violation(
                                parking_id=camera_id,
                                parking_name=parking_data.get(camera_id, {}).get("name", camera_id),
                                total_slots=total_slots,
                                current_vehicles=current_vehicle_count,
                                frame=frame,
                                detections=detections
                            ))
                        
                        previous_vehicle_counts[camera_id] = current_vehicle_count
                        
                        # Draw professional overlay
                        processed_frame = parking_ai.draw_professional_overlay(
                            frame, detections, {
                                "total_slots": total_slots,
                                "occupied": occupied,
                                "available": available,
                                "vehicle_counts": vehicle_counts
                            }
                        )
                        
                        # Encode processed frame
                        _, buffer = cv2.imencode('.jpg', processed_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                        processed_b64 = base64.b64encode(buffer).decode('utf-8')
                        
                        # Store latest frame
                        latest_frames[camera_id] = buffer.tobytes()
                        
                        # Build response data
                        response_data = {
                            "camera_id": camera_id,
                            "vehicle_count": len(detections),
                            "occupied": occupied,
                            "available": available,
                            "total_slots": total_slots,
                            "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                            "vehicle_counts": vehicle_counts,
                            "detections": detections,
                            "ai_method": "yolov8" if parking_ai.use_yolo else "opencv",
                            "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                            "timestamp": datetime.now().isoformat()
                        }
                        
                        # Send back to mobile
                        await websocket.send_json(response_data)
                        
                        # Broadcast to dashboards
                        await broadcast_to_dashboards(camera_id, response_data)
                        
                        # Update parking data
                        parking_data[camera_id].update({
                            "occupied": occupied,
                            "available": available,
                            "vehicle_count": len(detections),
                            "vehicle_counts": vehicle_counts,
                            "last_update": datetime.now().isoformat()
                        })
                        
    except WebSocketDisconnect:
        print(f"📹 Camera disconnected: {camera_id}")
    except Exception as e:
        print(f"Camera error: {e}")
    finally:
        if camera_id in connected_cameras:
            del connected_cameras[camera_id]
        if camera_id in parking_data:
            parking_data[camera_id]["camera_connected"] = False


@app.websocket("/ws/dashboard")
async def dashboard_websocket(websocket: WebSocket):
    """Handle dashboard connection"""
    await websocket.accept()
    connected_dashboards.add(websocket)
    
    print(f"📊 Dashboard connected. Total: {len(connected_dashboards)}")
    
    # Send initial state
    await websocket.send_json({
        "type": "init",
        "cameras": list(connected_cameras.keys()),
        "parking_data": parking_data or {"default": DEFAULT_PARKING}
    })
    
    try:
        while True:
            # Keep connection alive
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        print("📊 Dashboard disconnected")
    except Exception as e:
        print(f"Dashboard error: {e}")
    finally:
        connected_dashboards.discard(websocket)


async def broadcast_to_dashboards(camera_id: str, data: dict):
    """Send updates to all connected dashboards"""
    if not connected_dashboards:
        return
    
    message = {
        "type": "parking_update",
        "parking_id": camera_id,
        "data": data
    }
    
    disconnected = set()
    for dashboard in connected_dashboards:
        try:
            await dashboard.send_json(message)
        except:
            disconnected.add(dashboard)
    
    # Clean up disconnected
    for d in disconnected:
        connected_dashboards.discard(d)


# ==================== TRAFFIC CAMERA WEBSOCKET ====================

@app.websocket("/ws/traffic/{camera_id}")
async def traffic_camera_websocket(websocket: WebSocket, camera_id: str):
    """Handle mobile traffic camera connection"""
    await websocket.accept()
    connected_traffic_cameras[camera_id] = websocket
    
    print(f"🚦 Traffic camera connected: {camera_id}")
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "frame":
                frame_data = data.get("data", "")
                
                if frame_data.startswith("data:image"):
                    img_data = base64.b64decode(frame_data.split(",")[1])
                    np_arr = np.frombuffer(img_data, np.uint8)
                    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                    
                    if frame is not None:
                        # Store the latest frame
                        _, buffer = cv2.imencode('.jpg', frame)
                        latest_traffic_frames[camera_id] = buffer.tobytes()
                        
                        # Broadcast to connected traffic dashboards
                        await broadcast_to_traffic_dashboards(camera_id, {
                            "camera_id": camera_id,
                            "camera_name": data.get("camera_name", "Unknown"),
                            "timestamp": data.get("timestamp"),
                            "status": "streaming"
                        })
                        
    except WebSocketDisconnect:
        print(f"🚦 Traffic camera disconnected: {camera_id}")
    except Exception as e:
        print(f"Traffic camera error: {e}")
    finally:
        if camera_id in connected_traffic_cameras:
            del connected_traffic_cameras[camera_id]
        if camera_id in latest_traffic_frames:
            del latest_traffic_frames[camera_id]


@app.websocket("/ws/traffic-dashboard")
async def traffic_dashboard_websocket(websocket: WebSocket):
    """Handle traffic dashboard connection"""
    await websocket.accept()
    connected_traffic_dashboards.add(websocket)
    
    print(f"📊 Traffic dashboard connected. Total: {len(connected_traffic_dashboards)}")
    
    # Send initial state
    await websocket.send_json({
        "type": "init",
        "cameras": list(connected_traffic_cameras.keys())
    })
    
    try:
        while True:
            # Keep connection alive
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        print("📊 Traffic dashboard disconnected")
    except Exception as e:
        print(f"Traffic dashboard error: {e}")
    finally:
        connected_traffic_dashboards.discard(websocket)


async def broadcast_to_traffic_dashboards(camera_id: str, data: dict):
    """Send updates to all connected traffic dashboards"""
    if not connected_traffic_dashboards:
        return
    
    message = {
        "type": "traffic_update",
        "camera_id": camera_id,
        "data": data
    }
    
    disconnected = set()
    for dashboard in connected_traffic_dashboards:
        try:
            await dashboard.send_json(message)
        except:
            disconnected.add(dashboard)
    
    # Clean up disconnected
    for d in disconnected:
        connected_traffic_dashboards.discard(d)


# ==================== MJPEG STREAM ====================

from fastapi.responses import StreamingResponse

@app.get("/stream/{camera_id}")
async def video_stream(camera_id: str):
    """MJPEG stream for a specific camera"""
    async def generate():
        while True:
            if camera_id in latest_frames:
                frame = latest_frames[camera_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            await asyncio.sleep(0.1)
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


@app.get("/traffic-stream/{camera_id}")
async def traffic_video_stream(camera_id: str):
    """MJPEG stream for a specific traffic camera"""
    async def generate():
        while True:
            if camera_id in latest_traffic_frames:
                frame = latest_traffic_frames[camera_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            await asyncio.sleep(0.1)
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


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


def generate_ssl_cert():
    """Generate self-signed SSL certificate"""
    cert_file = Path("cert.pem")
    key_file = Path("key.pem")
    
    if cert_file.exists() and key_file.exists():
        return True
    
    try:
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from datetime import timedelta
        
        # Generate key
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        
        # Generate certificate
        ip = get_local_ip()
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Maharashtra"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Chhatrapati Sambhajinagar"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "CityFlux"),
            x509.NameAttribute(NameOID.COMMON_NAME, ip),
        ])
        
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.utcnow())
            .not_valid_after(datetime.utcnow() + timedelta(days=365))
            .add_extension(
                x509.SubjectAlternativeName([
                    x509.DNSName("localhost"),
                    x509.DNSName(ip),
                    x509.IPAddress(ipaddress.IPv4Address(ip)),
                ]),
                critical=False,
            )
            .sign(key, hashes.SHA256())
        )
        
        # Save
        with open("key.pem", "wb") as f:
            f.write(key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        with open("cert.pem", "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        
        print("✅ SSL certificate generated!")
        return True
        
    except Exception as e:
        print(f"⚠️ SSL generation failed: {e}")
        return False


# ==================== MAIN ====================

if __name__ == "__main__":
    import ipaddress
    
    ip = get_local_ip()
    
    print("\n" + "="*60)
    print("🚀 CityFlux AI Parking Surveillance v3.0")
    print("="*60)
    print(f"🤖 AI Engine: {'YOLOv8' if parking_ai.use_yolo else 'OpenCV Fallback'}")
    print(f"🌐 Local IP: {ip}")
    print("="*60)
    
    # Enumerate webcams at startup
    print("\n📷 Scanning for USB webcams...")
    devices = webcam_manager.enumerate_devices()
    if devices:
        for d in devices:
            print(f"   ✅ [{d.index}] {d.name}")
    else:
        print("   ⚠️ No USB webcams detected")
    
    # Generate SSL for HTTPS
    ssl_available = generate_ssl_cert()
    
    if ssl_available:
        print(f"\n🎥 USB WEBCAM CONTROL:")
        print(f"   https://{ip}:8000/webcam")
        print(f"\n📱 MOBILE CAMERA URL:")
        print(f"   https://{ip}:8000/camera")
        print(f"\n🚦 TRAFFIC CAMERA URL:")
        print(f"   https://{ip}:8000/traffic")
        print(f"\n📊 DASHBOARD WEBSOCKET:")
        print(f"   wss://{ip}:8000/ws/dashboard")
        print(f"\n📚 API DOCS:")
        print(f"   https://localhost:8000/docs")
        print("\n" + "="*60)
        print("⚠️  Phone par 'Advanced' > 'Proceed' click karna hoga")
        print("="*60 + "\n")
        
        # Run with HTTPS
        uvicorn.run(
            app, 
            host="0.0.0.0", 
            port=8000,
            ssl_keyfile="key.pem",
            ssl_certfile="cert.pem",
            log_level="info"
        )
    else:
        print(f"\n⚠️ Running in HTTP mode (mobile camera won't work)")
        print(f"📱 Install 'cryptography' for HTTPS: pip install cryptography")
        print(f"\n🎥 USB WEBCAM CONTROL: http://localhost:8000/webcam")
        print(f"🌐 Local URL: http://localhost:8000")
        
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
