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
import socket
import ssl
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import httpx  # For Firebase REST API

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
        
    def detect_vehicles(self, frame: np.ndarray) -> List[dict]:
        """Detect ALL vehicles in frame using YOLOv8"""
        detections = []
        
        if self.use_yolo and self.model:
            try:
                # YOLOv8 detection - LOWER confidence for better detection
                results = self.model(frame, conf=0.2, verbose=False)
                
                for result in results:
                    boxes = result.boxes
                    for box in boxes:
                        cls_id = int(box.cls[0])
                        
                        # Check if it's a vehicle class
                        if cls_id in self.VEHICLE_CLASSES:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            conf = float(box.conf[0])
                            vehicle_type, color, emoji = self.VEHICLE_CLASSES[cls_id]
                            
                            # Skip persons for parking count
                            if vehicle_type == "person":
                                continue
                            
                            # Calculate area to help identify vehicle size
                            area = (x2 - x1) * (y2 - y1)
                            
                            detections.append({
                                "bbox": [x1, y1, x2, y2],
                                "type": vehicle_type,
                                "confidence": round(conf * 100, 1),
                                "color": "#00FF00",  # ✅ All vehicles = GREEN BOX
                                "emoji": emoji,
                                "center": ((x1 + x2) // 2, (y1 + y2) // 2),
                                "area": area,
                                "slot_size": self.SLOT_SIZES.get(vehicle_type, 1)
                            })
            except Exception as e:
                print(f"YOLO error: {e}")
                detections = self._fallback_detection(frame)
        else:
            detections = self._fallback_detection(frame)
        
        self.frame_count += 1
        return detections
    
    def _fallback_detection(self, frame: np.ndarray) -> List[dict]:
        """Fallback detection using background subtraction"""
        detections = []
        
        # Apply background subtraction
        fg_mask = self.bg_subtractor.apply(frame)
        
        # Threshold and clean up
        _, thresh = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)
        kernel = np.ones((5, 5), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 3000:  # Minimum area for vehicle
                x, y, w, h = cv2.boundingRect(contour)
                
                # Classify by size
                if area > 20000:
                    v_type, color, emoji = "truck", "#00FF00", "🚛"
                elif area > 10000:
                    v_type, color, emoji = "car", "#00FF00", "🚗"
                else:
                    v_type, color, emoji = "motorcycle", "#00FF00", "🏍️"
                
                detections.append({
                    "bbox": [x, y, x + w, y + h],
                    "type": v_type,
                    "confidence": 70.0,
                    "color": "#00FF00",  # ✅ All vehicles = GREEN BOX
                    "emoji": emoji,
                    "center": (x + w // 2, y + h // 2)
                })
        
        return detections
    
    def draw_professional_overlay(self, frame: np.ndarray, detections: List[dict], 
                                   parking_info: dict) -> np.ndarray:
        """Draw next-level professional HUD overlay"""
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
            
            # Label with background
            label = f"{det['emoji']} {det['type'].upper()} {det['confidence']}%"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            
            # Label background
            cv2.rectangle(overlay, (x1, y1 - 25), (x1 + label_size[0] + 10, y1), color, -1)
            cv2.putText(overlay, label, (x1 + 5, y1 - 8), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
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
        cv2.putText(overlay, "📍 Solapur", (20, 58), 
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
            for det in detections:
                v_type = det["type"]
                vehicle_counts[v_type] = vehicle_counts.get(v_type, 0) + 1
            
            panel_x2, panel_y2 = 15, 80
            panel_h2 = 30 + len(vehicle_counts) * 25
            
            # Semi-transparent background
            panel_overlay2 = overlay.copy()
            cv2.rectangle(panel_overlay2, (panel_x2, panel_y2), 
                         (panel_x2 + 150, panel_y2 + panel_h2), (40, 40, 50), -1)
            cv2.rectangle(panel_overlay2, (panel_x2, panel_y2), 
                         (panel_x2 + 150, panel_y2 + panel_h2), (100, 100, 120), 2)
            overlay = cv2.addWeighted(overlay, 0.3, panel_overlay2, 0.7, 0)
            
            cv2.putText(overlay, "VEHICLES", (panel_x2 + 10, panel_y2 + 20), 
                       cv2.FONT_HERSHEY_DUPLEX, 0.5, (255, 255, 255), 1)
            
            y_offset = panel_y2 + 45
            for v_type, count in vehicle_counts.items():
                emoji = {"car": "🚗", "motorcycle": "🏍️", "truck": "🚛", "bus": "🚌", "bicycle": "🚲"}.get(v_type, "🚗")
                cv2.putText(overlay, f"{emoji} {v_type.title()}: {count}", 
                           (panel_x2 + 15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                y_offset += 25
        
        # ==================== BOTTOM BAR ====================
        bottom_bar = np.zeros((40, w, 3), dtype=np.uint8)
        for i in range(40):
            alpha = (i / 40) * 0.8
            bottom_bar[i] = [int(30 * alpha), int(30 * alpha), int(40 * alpha)]
        overlay[h-40:h] = cv2.addWeighted(overlay[h-40:h], 0.3, bottom_bar, 0.7, 0)
        
        # Bottom info
        cv2.putText(overlay, "🏛️ Solapur Municipal Corporation", (15, h - 15), 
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

# Violation Detector
from parking_ai import ViolationDetector, upload_violation_to_firebase
violation_detector = ViolationDetector()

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


@app.get("/traffic", response_class=HTMLResponse)
async def traffic_camera_page():
    """Mobile traffic camera page"""
    return HTMLResponse(content=MOBILE_TRAFFIC_HTML)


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
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Solapur"),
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
    
    # Generate SSL for HTTPS
    ssl_available = generate_ssl_cert()
    
    if ssl_available:
        print(f"\n📱 MOBILE CAMERA URL:")
        print(f"   https://{ip}:8000/camera")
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
        print(f"\n🌐 Local URL: http://localhost:8000")
        
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
