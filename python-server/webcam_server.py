"""
ðŸŽ¥ CityFlux USB Webcam Detection Server
========================================
Direct USB Webcam Support for Traffic & Parking Detection
Replaces Mobile Camera with Zebion USB Webcam / CCTV

Features:
- USB webcam device enumeration and selection
- Direct OpenCV VideoCapture integration
- Support for both Traffic and Parking detection
- YOLOv8 AI vehicle detection
- ðŸš— ANPR (Automatic Number Plate Recognition) for traffic mode
- Real-time dashboard updates via WebSocket
- Firebase integration for status updates

Run: python webcam_server.py
"""

import asyncio
import base64
import json
import os
import re
import socket
import ssl
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set
from dataclasses import dataclass
from enum import Enum
from urllib.parse import quote

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
import uvicorn
import httpx

try:
    import firebase_admin
    from firebase_admin import credentials as firebase_credentials
    from firebase_admin import firestore as admin_firestore
except ImportError:
    firebase_admin = None
    firebase_credentials = None
    admin_firestore = None

# Keep console logging safe on Windows code pages.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ==================== ANPR ENGINE IMPORT ====================

ANPR_AVAILABLE = False
anpr_pipeline = None

try:
    from anpr_engine import ANPRPipeline, ANPRConfig
    ANPR_AVAILABLE = True
    print("âœ… ANPR Engine loaded successfully!")
except ImportError as e:
    print(f"âš ï¸ ANPR Engine not available: {e}")
    print("   Number plate recognition disabled. Run: pip install paddlepaddle paddleocr")

# ==================== FIREBASE CONFIG ====================

FIREBASE_CONFIG = {
    "apiKey": "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
    "projectId": "cityflux-1adab",
    "databaseURL": "https://cityflux-1adab-default-rtdb.firebaseio.com",
    "storageBucket": os.getenv("FIREBASE_STORAGE_BUCKET", "cityflux-1adab.firebasestorage.app"),
}

FIRESTORE_URL = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_CONFIG['projectId']}/databases/(default)/documents"
DASHBOARD_API_BASE_URL = os.getenv("DASHBOARD_API_BASE_URL", "http://localhost:3000").rstrip("/")
firebase_admin_initialized = False
firestore_admin_db = None

if firebase_admin and firebase_credentials and admin_firestore:
    try:
        if not firebase_admin._apps:
            cred_path = os.getenv("FIREBASE_CREDENTIALS", "").strip()
            if cred_path:
                candidate = Path(cred_path)
                if not candidate.is_absolute():
                    candidate = (Path(__file__).parent / candidate).resolve()
            else:
                candidate = (Path(__file__).parent / "firebase-credentials.json").resolve()

            if candidate.exists():
                firebase_admin.initialize_app(firebase_credentials.Certificate(str(candidate)))
                print(f"✅ Firebase Admin initialized for webcam server: {candidate}")
            else:
                print(f"⚠️ Firebase Admin credentials not found for webcam server: {candidate}")

        if firebase_admin._apps:
            firestore_admin_db = admin_firestore.client()
            firebase_admin_initialized = True
    except Exception as e:
        print(f"⚠️ Firebase Admin init failed in webcam server: {e}")
        firestore_admin_db = None
        firebase_admin_initialized = False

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
        2: ("car", "#00FF00", "CAR"),
        3: ("motorcycle", "#FFFF00", "BIKE"),
        5: ("bus", "#FF8800", "BUS"),
        7: ("truck", "#FF0000", "TRUCK"),
        1: ("bicycle", "#00FFFF", "CYCLE"),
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
        self.yolo_device = "cpu"
        self.yolo_half = False
        self.frame_count = 0
        # Perspective-aware detection settings for angled USB webcam feeds
        self.confidence_threshold = 0.12  # Increased from 0.08 to reduce false positives
        self.iou_threshold = 0.35
        self.inference_size = 640
        self.angle_tta_degrees = ()
        # Detection smoothing - keeps last N detections to reduce flickering
        self.detection_history: Dict[str, List[int]] = {}
        self.history_size = 5  # Increased from 3 for more stable averaging
        # Confidence-weighted counting
        self.confidences_history: Dict[str, List[List[float]]] = {}
        # Multi-scale detection cache
        self.scale_detections: Dict[str, List[dict]] = {}
        self._init_yolo()

    @staticmethod
    def _box_iou(box_a: List[int], box_b: List[int]) -> float:
        """Compute IoU for two [x1, y1, x2, y2] boxes."""
        ax1, ay1, ax2, ay2 = box_a
        bx1, by1, bx2, by2 = box_b

        inter_x1 = max(ax1, bx1)
        inter_y1 = max(ay1, by1)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)

        inter_w = max(0, inter_x2 - inter_x1)
        inter_h = max(0, inter_y2 - inter_y1)
        inter_area = inter_w * inter_h
        if inter_area == 0:
            return 0.0

        area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
        area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
        union = area_a + area_b - inter_area
        if union <= 0:
            return 0.0

        return inter_area / union

    @staticmethod
    def _box_overlap_min_ratio(box_a: List[int], box_b: List[int]) -> float:
        """Intersection over min(area_a, area_b) to catch nested duplicate boxes."""
        ax1, ay1, ax2, ay2 = box_a
        bx1, by1, bx2, by2 = box_b

        inter_x1 = max(ax1, bx1)
        inter_y1 = max(ay1, by1)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)

        inter_w = max(0, inter_x2 - inter_x1)
        inter_h = max(0, inter_y2 - inter_y1)
        inter_area = inter_w * inter_h
        if inter_area == 0:
            return 0.0

        area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
        area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
        min_area = min(area_a, area_b)
        if min_area <= 0:
            return 0.0

        return inter_area / min_area

    def _deduplicate_detections(
        self,
        detections: List[dict],
        iou_threshold: float = 0.35,
        overlap_min_threshold: float = 0.65,
    ) -> List[dict]:
        """Remove overlapping duplicate detections while keeping highest-confidence boxes.
        Use IoU + IoMin ratio to suppress near-duplicate/nested boxes."""
        if not detections:
            return detections

        sorted_dets = sorted(detections, key=lambda d: d.get("confidence", 0), reverse=True)
        kept: List[dict] = []

        for det in sorted_dets:
            is_duplicate = False
            for existing in kept:
                # Check for overlap regardless of type (same vehicle detected at different angles)
                iou = self._box_iou(det["bbox"], existing["bbox"])
                overlap_min = self._box_overlap_min_ratio(det["bbox"], existing["bbox"])
                if iou >= iou_threshold or overlap_min >= overlap_min_threshold:
                    is_duplicate = True
                    # Keep higher confidence detection
                    if det.get("confidence", 0) > existing.get("confidence", 0):
                        kept.remove(existing)
                        kept.append(det)
                    break

            if not is_duplicate:
                kept.append(det)

        return kept
    
    def _init_yolo(self):
        """Initialize YOLOv8 model"""
        try:
            from ultralytics import YOLO
            custom_model_path = os.getenv("CITYFLUX_YOLO_MODEL", "").strip()
            if custom_model_path:
                model_path = Path(custom_model_path)
                if not model_path.is_absolute():
                    model_path = (Path(__file__).parent / model_path).resolve()
            else:
                model_path = Path(__file__).parent / "yolov8n.pt"
            
            if model_path.exists():
                self.model = YOLO(str(model_path))
                self.use_yolo = True
                print(f"âœ… YOLOv8 model loaded successfully: {model_path}")
            else:
                print(f"âš ï¸ YOLOv8 model not found at {model_path}")
                self._init_fallback()
        except Exception as e:
            print(f"âš ï¸ YOLOv8 init failed: {e}")
            self._init_fallback()
    
    def _init_fallback(self):
        """Initialize OpenCV fallback detection"""
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=50, detectShadows=True
        )
        print("ðŸ“· Using OpenCV fallback detection")
    
    def detect_vehicles(self, frame: np.ndarray) -> List[dict]:
        """Detect vehicles in frame using YOLOv8 or fallback"""
        self.frame_count += 1
        if self.use_yolo and self.model:
            return self._yolo_detection(frame)
        return self._fallback_detection(frame)
    
    def get_smoothed_count(self, camera_id: str, current_count: int, confidences: List[float] = None) -> int:
        """Get smoothed vehicle count with confidence weighting for robust counting"""
        if camera_id not in self.detection_history:
            self.detection_history[camera_id] = []
            self.confidences_history[camera_id] = []
        
        history = self.detection_history[camera_id]
        conf_history = self.confidences_history[camera_id]
        
        history.append(current_count)
        
        # Store average confidence for this cycle
        if confidences:
            avg_conf = sum(confidences) / len(confidences) if confidences else 0.08
            conf_history.append([avg_conf] * current_count)
        else:
            conf_history.append([0.08] * current_count)
        
        # Keep only last N frames
        if len(history) > self.history_size:
            history.pop(0)
            conf_history.pop(0)
        
        # Confidence-weighted average: weight higher-confidence detections more heavily
        if history:
            weighted_sum = 0
            conf_weight_sum = 0
            for count, conf_list in zip(history, conf_history):
                # Average confidence for this frame
                frame_conf = sum(conf_list) / len(conf_list) if conf_list else 0.08
                # Higher confidence = higher weight (0.08 to 1.0 range)
                weight = max(0.1, frame_conf)
                weighted_sum += count * weight
                conf_weight_sum += weight
            
            if conf_weight_sum > 0:
                weighted_avg = weighted_sum / conf_weight_sum
                # Use standard rounding (no bias) for accurate counts
                return int(round(weighted_avg))
        
        return current_count
    
    def _multi_scale_detection(self, frame: np.ndarray, detections: List[dict]) -> List[dict]:
        """Multi-scale detection disabled - angle TTA already provides comprehensive coverage."""
        return detections
    
    def _yolo_detection(self, frame: np.ndarray) -> List[dict]:
        """YOLOv8 vehicle detection with multi-angle TTA + multi-scale for robust counting."""
        detections = []
        h, w = frame.shape[:2]

        def clamp_box(x1: int, y1: int, x2: int, y2: int) -> Optional[List[int]]:
            x1 = max(0, min(int(x1), w - 1))
            y1 = max(0, min(int(y1), h - 1))
            x2 = max(0, min(int(x2), w - 1))
            y2 = max(0, min(int(y2), h - 1))
            if x2 <= x1 or y2 <= y1:
                return None
            return [x1, y1, x2, y2]

        def map_box_with_affine(bbox: List[int], inverse_affine: np.ndarray) -> Optional[List[int]]:
            x1, y1, x2, y2 = bbox
            corners = np.array(
                [[[x1, y1]], [[x2, y1]], [[x2, y2]], [[x1, y2]]],
                dtype=np.float32,
            )
            mapped = cv2.transform(corners, inverse_affine)
            xs = mapped[:, 0, 0]
            ys = mapped[:, 0, 1]
            return clamp_box(np.min(xs), np.min(ys), np.max(xs), np.max(ys))

        def collect_variant_detections(variant_frame: np.ndarray, mapper) -> None:
            try:
                results = self.model(
                    variant_frame,
                    conf=self.confidence_threshold,
                    iou=self.iou_threshold,
                    imgsz=self.inference_size,
                    augment=True,
                    classes=list(self.VEHICLE_CLASSES.keys()),
                    verbose=False,
                )
            except Exception as variant_err:
                print(f"YOLO variant detection error: {variant_err}")
                return

            for result in results:
                boxes = result.boxes
                for box in boxes:
                    cls_id = int(box.cls[0])
                    if cls_id not in self.VEHICLE_CLASSES:
                        continue

                    vx1, vy1, vx2, vy2 = map(int, box.xyxy[0])
                    mapped = mapper([vx1, vy1, vx2, vy2])
                    if not mapped:
                        continue

                    x1, y1, x2, y2 = mapped
                    conf = float(box.conf[0])
                    is_partial = (x1 <= 8 or y1 <= 8 or x2 >= w - 8 or y2 >= h - 8)
                    # Don't artificially boost confidence for partial vehicles - reduces false positives
                    if is_partial and conf < self.confidence_threshold:
                        continue  # Skip partial vehicles with low confidence

                    vehicle_type, color, emoji = self.VEHICLE_CLASSES[cls_id]
                    box_area = (x2 - x1) * (y2 - y1)
                    frame_area = w * h
                    area_ratio = box_area / frame_area

                    if y2 < int(h * 0.45):
                        min_area_ratio = 0.0013
                    elif y2 < int(h * 0.70):
                        min_area_ratio = 0.0022
                    else:
                        min_area_ratio = 0.0032

                    if area_ratio < min_area_ratio:
                        continue

                    box_w = x2 - x1
                    box_h = y2 - y1
                    if box_w < 16 or box_h < 16:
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
        
        try:
            # Base view
            collect_variant_detections(frame, lambda b: clamp_box(*b))

            # Horizontal mirror view (helps side-angle asymmetric views).
            flipped = cv2.flip(frame, 1)

            def flip_mapper(bbox: List[int]) -> Optional[List[int]]:
                x1, y1, x2, y2 = bbox
                mapped_x1 = w - x2
                mapped_x2 = w - x1
                return clamp_box(mapped_x1, y1, mapped_x2, y2)

            collect_variant_detections(flipped, flip_mapper)

            # Slight rotation views for tilted installations.
            center = (w / 2.0, h / 2.0)
            for angle in self.angle_tta_degrees:
                if angle == 0:
                    continue
                affine = cv2.getRotationMatrix2D(center, angle, 1.0)
                rotated = cv2.warpAffine(
                    frame,
                    affine,
                    (w, h),
                    flags=cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REFLECT,
                )
                inverse_affine = cv2.invertAffineTransform(affine)
                collect_variant_detections(
                    rotated,
                    lambda b, inv=inverse_affine: map_box_with_affine(b, inv),
                )
        except Exception as e:
            print(f"YOLO detection error: {e}")
        
        # Apply multi-scale detection for small/distant vehicles if coverage is low
        detections = self._multi_scale_detection(frame, detections)
        
        return self._deduplicate_detections(detections)
    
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
                        ("car", "#00FF00", "CAR")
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
        """Draw clean, ASCII-safe HUD overlay on frame."""
        overlay = frame.copy()
        h, w = frame.shape[:2]
        mode = str(info.get("mode", "PARKING")).upper()

        def vehicle_label(v_type: str) -> str:
            return {
                "car": "CAR",
                "motorcycle": "BIKE",
                "bus": "BUS",
                "truck": "TRUCK",
                "bicycle": "CYCLE",
            }.get(str(v_type).lower(), str(v_type).upper())

        # Draw detection boxes and labels.
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            color_hex = det.get("color", "#00FF00")
            plate_text = str(det.get("plate") or det.get("plate_number") or "").strip()
            booking_check_pending = bool(det.get("booking_check_pending", False))
            booking_authorized = det.get("booking_authorized", True)
            if booking_check_pending:
                booking_authorized = True

            try:
                color_bgr = tuple(int(color_hex.lstrip("#")[i:i + 2], 16) for i in (4, 2, 0))
            except Exception:
                color_bgr = (0, 255, 0)

            if mode == "PARKING":
                color_bgr = (0, 255, 0)
            elif booking_check_pending:
                color_bgr = (0, 220, 255)  # amber/yellow for pending checks
            elif booking_authorized is False:
                color_bgr = (0, 255, 0)

            v_label = vehicle_label(det.get("type", "vehicle"))
            conf_pct = int(round(float(det.get("confidence", 0.0) or 0.0) * 100))

            if plate_text:
                if booking_check_pending:
                    label = f"{plate_text[:14]} | CHECKING"
                elif booking_authorized is False:
                    label = f"{plate_text[:14]} | NO BOOKING"
                else:
                    label = f"{plate_text[:14]} | BOOKED"
            else:
                if booking_check_pending:
                    label = f"{v_label} {conf_pct}% | CHECKING"
                else:
                    label = f"{v_label} {conf_pct}%"

            # Box + label tag.
            cv2.rectangle(overlay, (x1, y1), (x2, y2), color_bgr, 2)
            font_scale = 0.52
            thickness = 2
            (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)
            tag_y1 = max(0, y1 - lh - 12)
            cv2.rectangle(overlay, (x1, tag_y1), (x1 + lw + 12, y1), (20, 20, 20), -1)
            cv2.rectangle(overlay, (x1, tag_y1), (x1 + lw + 12, y1), color_bgr, 1)
            cv2.putText(
                overlay,
                label,
                (x1 + 6, y1 - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                font_scale,
                (240, 240, 240),
                thickness,
            )

        # Top HUD panel.
        hud = overlay.copy()
        panel_h = 78
        cv2.rectangle(hud, (0, 0), (w, panel_h), (10, 10, 10), -1)
        cv2.addWeighted(hud, 0.72, overlay, 0.28, 0, overlay)

        cam_name = str(info.get("name", "CAMERA")).strip()[:36]
        total = int(info.get("total_slots", 0) or 0)
        occupied = int(info.get("occupied", 0) or 0)
        available = int(info.get("available", 0) or 0)
        booking_sync_ready = bool(info.get("booking_sync_ready", True))
        vehicle_count = len(detections)
        avg_conf = sum(float(d.get("confidence", 0.0) or 0.0) for d in detections) / len(detections) if detections else 0.0
        conf_pct = int(round(avg_conf * 100))

        mode_color = (0, 235, 130) if mode == "PARKING" else (0, 170, 255)
        cv2.putText(overlay, f"CITYFLUX {mode} CAMERA", (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.63, mode_color, 2)
        cv2.putText(overlay, cam_name, (12, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (210, 210, 210), 1)

        right_x = max(10, w - 360)
        cv2.putText(overlay, f"VEHICLES: {vehicle_count}", (right_x, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 2)
        if mode == "PARKING":
            occ_pct = int(round((occupied / total) * 100)) if total > 0 else 0
            occ_color = (0, 220, 120) if occ_pct < 70 else (0, 190, 255) if occ_pct < 90 else (0, 0, 255)
            cv2.putText(overlay, f"SLOTS: {occupied}/{total}  FREE: {available}", (right_x, 47), cv2.FONT_HERSHEY_SIMPLEX, 0.5, occ_color, 1)
            sync_text = "READY" if booking_sync_ready else "PENDING"
            sync_color = (0, 220, 120) if booking_sync_ready else (0, 220, 255)
            cv2.putText(overlay, f"BOOKING SYNC: {sync_text}", (right_x, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.48, sync_color, 1)
        else:
            cv2.putText(overlay, f"AVG CONF: {conf_pct}%", (right_x, 47), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)

        # Footer line: timestamp + engine.
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ai_text = "YOLOv8" if self.use_yolo else "OpenCV"
        cv2.putText(overlay, ts, (12, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (210, 210, 210), 1)
        cv2.putText(overlay, f"AI: {ai_text}", (max(10, w - 125), h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 235, 130), 1)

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
        # âš¡ REAL-TIME: Store latest raw frames for instant access
        self.raw_frames: Dict[str, np.ndarray] = {}
        self.frame_locks: Dict[str, threading.Lock] = {}
    
    def _frame_grabber_thread(self, camera_id: str, cap: cv2.VideoCapture):
        """âš¡ REAL-TIME: Dedicated thread to continuously grab latest frames (no buffering)"""        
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
        """âš¡ REAL-TIME: Get the latest frame captured by the grabber thread"""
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
            print("âš ï¸ No USB webcams found!")
        else:
            print(f"ðŸ“· Found {len(devices)} webcam(s):")
            for d in devices:
                print(f"   [{d.index}] {d.name}")
        
        return devices
    
    def start_camera(self, camera_id: str, device_index: int, mode: CameraMode, 
                     target_id: str, target_name: str, total_slots: int = 20) -> bool:
        """Start streaming from a webcam device"""
        if camera_id in self.active_cameras:
            print(f"âš ï¸ Camera {camera_id} already active")
            return False
        
        cap = cv2.VideoCapture(device_index, cv2.CAP_DSHOW)
        
        if not cap.isOpened():
            print(f"âŒ Failed to open camera {device_index}")
            return False
        
        # Set camera properties for REAL-TIME with minimal latency
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, 30)
        
        # âš¡ CRITICAL: Minimize buffer for real-time (no frame delay)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        # âš¡ FOURCC codec for faster capture
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'))
        
        # âš¡ Flush any stale frames in buffer
        for _ in range(CAMERA_STARTUP_BUFFER_FLUSH_FRAMES):
            cap.grab()
        
        self.active_cameras[camera_id] = cap
        self.camera_running[camera_id] = True
        self.camera_info[camera_id] = {
            "device_index": device_index,
            "mode": mode.value,
            "target_id": target_id,
            "target_name": target_name,
            "total_slots": total_slots,
            "started_at": datetime.now().isoformat(),
            "started_ts": time.time(),
            "booking_sync_ready": False,
            "booking_sync_last_try": 0.0,
            "booking_sync_booking_count": 0,
            "booking_pending_queue": {},
        }
        
        # âš¡ REAL-TIME: Start dedicated frame grabber thread for minimal latency
        self.frame_locks[camera_id] = threading.Lock()
        grabber_thread = threading.Thread(
            target=self._frame_grabber_thread,
            args=(camera_id, cap),
            daemon=True
        )
        grabber_thread.start()
        self.camera_threads[camera_id] = grabber_thread
        
        print(f"âœ… Camera {camera_id} started with REAL-TIME grabber (Device {device_index}, Mode: {mode.value})")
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
        
        print(f"â¹ï¸ Camera {camera_id} stopped")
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
            vehicle_confidence=0.18,
            plate_confidence=0.25,
            use_paddle_ocr=True,
            use_easyocr=True,
            enable_tracking=True,
        )
        anpr_pipeline = ANPRPipeline(anpr_config)
        print("âœ… ANPR Pipeline initialized for traffic mode")
    except Exception as e:
        print(f"âš ï¸ ANPR Pipeline init error: {e}")
        anpr_pipeline = None

# WebSocket connections
connected_dashboards: Set[WebSocket] = set()
connected_traffic_dashboards: Set[WebSocket] = set()

# Frame storage
latest_frames: Dict[str, bytes] = {}
latest_traffic_frames: Dict[str, bytes] = {}
latest_frame_timestamps: Dict[str, float] = {}
latest_traffic_frame_timestamps: Dict[str, float] = {}


def _env_float_safe(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _env_int_safe(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


# Snapshot-first pipeline settings to reduce camera and dashboard lag
SNAPSHOT_INTERVAL_SECONDS = _env_float_safe("CITYFLUX_SNAPSHOT_INTERVAL_SECONDS", 0.08)
STARTUP_FAST_WINDOW_SECONDS = _env_float_safe("CITYFLUX_STARTUP_FAST_WINDOW_SECONDS", 6.0)
STARTUP_SNAPSHOT_INTERVAL_SECONDS = _env_float_safe("CITYFLUX_STARTUP_SNAPSHOT_INTERVAL_SECONDS", 0.2)
CAMERA_STARTUP_BUFFER_FLUSH_FRAMES = max(0, _env_int_safe("CITYFLUX_CAMERA_STARTUP_BUFFER_FLUSH_FRAMES", 1))
STREAM_IDLE_SLEEP_SECONDS = _env_float_safe("CITYFLUX_STREAM_IDLE_SLEEP_SECONDS", 0.02)
STREAM_WAIT_TIMEOUT_SECONDS = 30.0
SNAPSHOT_JPEG_QUALITY = 58
WEBSOCKET_JPEG_QUALITY = 42
MAX_TRANSMIT_WIDTH = 960
LIVE_PREVIEW_JPEG_QUALITY = 44
LIVE_PREVIEW_MAX_WIDTH = 1280

# Parking data
parking_data: Dict[str, dict] = {}

# ANPR detected plates storage (for dashboard)
detected_plates: Dict[str, List[dict]] = {}  # camera_id -> list of recent plates
traffic_data: Dict[str, dict] = {}
last_processed_at: Dict[str, float] = {}
frame_tick_by_camera: Dict[str, int] = {}
latest_detections: Dict[str, List[dict]] = {}

# Plate OCR stabilization + performance cache
plate_ocr_cache: Dict[str, List[dict]] = {}
PLATE_CACHE_TTL_SECONDS = _env_float_safe("CITYFLUX_PLATE_CACHE_TTL_SECONDS", 6.0)
PLATE_OCR_RETRY_SECONDS = _env_float_safe("CITYFLUX_PLATE_OCR_RETRY_SECONDS", 0.45)
PLATE_CACHE_MAX_ENTRIES_PER_CAMERA = _env_int_safe("CITYFLUX_PLATE_CACHE_MAX_ENTRIES", 200)
PLATE_CACHE_MATCH_IOU = 0.30
PLATE_CACHE_MATCH_OVERLAP_MIN = 0.55

# Booking-validation cache (parking mode)
parking_booking_cache: Dict[str, dict] = {}
parking_booking_plate_index_cache: Dict[str, dict] = {}
parking_booking_lookup_state: Dict[str, bool] = {}
booking_refresh_tasks: Dict[str, asyncio.Task] = {}
unbooked_violation_cooldown: Dict[str, float] = {}
unbooked_plate_tracker: Dict[str, dict] = {}
BOOKING_CACHE_TTL_SECONDS = _env_float_safe("CITYFLUX_BOOKING_CACHE_TTL_SECONDS", 2.0)
BOOKING_FETCH_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_BOOKING_FETCH_TIMEOUT_SECONDS", 3.0)
BOOKING_GRACE_BEFORE_SECONDS = _env_float_safe("CITYFLUX_BOOKING_GRACE_BEFORE_SECONDS", 900.0)
BOOKING_GRACE_AFTER_SECONDS = _env_float_safe("CITYFLUX_BOOKING_GRACE_AFTER_SECONDS", 600.0)
UNBOOKED_VIOLATION_COOLDOWN_SECONDS = _env_float_safe("CITYFLUX_UNBOOKED_VIOLATION_COOLDOWN_SECONDS", 90.0)
UNBOOKED_CONFIRM_FRAMES = max(1, _env_int_safe("CITYFLUX_UNBOOKED_CONFIRM_FRAMES", 1))
UNBOOKED_MIN_CONFIDENCE = _env_float_safe("CITYFLUX_UNBOOKED_MIN_CONFIDENCE", 0.60)
UNBOOKED_TRACK_TTL_SECONDS = _env_float_safe("CITYFLUX_UNBOOKED_TRACK_TTL_SECONDS", 6.0)
BOOKING_REQUIRE_PAYMENT_COMPLETED = os.getenv("CITYFLUX_BOOKING_REQUIRE_PAYMENT_COMPLETED", "1").strip() != "0"
BOOKING_PERMISSION_DENIED_BACKOFF_SECONDS = _env_float_safe(
    "CITYFLUX_BOOKING_PERMISSION_DENIED_BACKOFF_SECONDS", 60.0
)
BOOKING_SYNC_RETRY_SECONDS = _env_float_safe("CITYFLUX_BOOKING_SYNC_RETRY_SECONDS", 3.0)
PARKING_PLATE_OCR_MAX_RETRIES_PER_CYCLE = max(1, _env_int_safe("CITYFLUX_PARKING_PLATE_OCR_MAX_RETRIES_PER_CYCLE", 3))
background_tasks: Set[asyncio.Task] = set()
PARKING_STATUS_UPDATE_INTERVAL_SECONDS = _env_float_safe(
    "CITYFLUX_PARKING_STATUS_UPDATE_INTERVAL_SECONDS", 1.2
)
TRAFFIC_STATUS_UPDATE_INTERVAL_SECONDS = _env_float_safe(
    "CITYFLUX_TRAFFIC_STATUS_UPDATE_INTERVAL_SECONDS", 1.0
)
parking_status_last_update: Dict[str, float] = {}
traffic_status_last_update: Dict[str, float] = {}
snapshot_log_last_ts: Dict[str, float] = {}
SNAPSHOT_LOG_INTERVAL_SECONDS = _env_float_safe("CITYFLUX_SNAPSHOT_LOG_INTERVAL_SECONDS", 3.0)

BOOKING_FETCH_ERROR_BACKOFF_SECONDS = _env_float_safe("CITYFLUX_BOOKING_FETCH_ERROR_BACKOFF_SECONDS", 8.0)
PARKING_UPDATE_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_PARKING_UPDATE_TIMEOUT_SECONDS", 4.0)
TRAFFIC_UPDATE_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_TRAFFIC_UPDATE_TIMEOUT_SECONDS", 4.0)
FIREBASE_HTTP_CONNECT_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_FIREBASE_CONNECT_TIMEOUT_SECONDS", 12.0)
FIREBASE_HTTP_READ_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_FIREBASE_READ_TIMEOUT_SECONDS", 10.0)
FIREBASE_HTTP_WRITE_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_FIREBASE_WRITE_TIMEOUT_SECONDS", 10.0)
FIREBASE_HTTP_POOL_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_FIREBASE_POOL_TIMEOUT_SECONDS", 5.0)
FIREBASE_HTTP_RETRY_ATTEMPTS = max(1, _env_int_safe("CITYFLUX_FIREBASE_RETRY_ATTEMPTS", 2))
UNBOOKED_VIOLATION_POST_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_UNBOOKED_VIOLATION_POST_TIMEOUT_SECONDS", 12.0)
STORAGE_UPLOAD_TIMEOUT_SECONDS = _env_float_safe("CITYFLUX_STORAGE_UPLOAD_TIMEOUT_SECONDS", 8.0)
FIREBASE_WRITE_ERROR_BACKOFF_SECONDS = _env_float_safe("CITYFLUX_FIREBASE_WRITE_ERROR_BACKOFF_SECONDS", 10.0)
firebase_backoff_until: Dict[str, float] = {}
FIREBASE_NETWORK_BACKOFF_SECONDS = _env_float_safe("CITYFLUX_FIREBASE_NETWORK_BACKOFF_SECONDS", 20.0)
firebase_network_backoff_until: float = 0.0


def render_live_preview_frame(frame: np.ndarray, detections: List[dict], camera_name: str = "TRAFFIC CAMERA") -> np.ndarray:
    """Render traffic detections with the same HUD style used elsewhere in the webcam server."""
    overlay_info = {
        "mode": "TRAFFIC",
        "name": camera_name,
        "total_slots": 0,
        "occupied": len(detections or []),
        "available": 0,
        "booking_sync_ready": True,
    }
    return parking_ai.draw_overlay(frame, detections or [], overlay_info)


def preprocess_for_detection(frame: np.ndarray) -> np.ndarray:
    """Improve low-light and angled-view vehicle visibility before inference."""
    if frame is None or frame.size == 0:
        return frame

    try:
        yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV)
        y, u, v = cv2.split(yuv)

        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        y = clahe.apply(y)

        enhanced = cv2.merge([y, u, v])
        enhanced = cv2.cvtColor(enhanced, cv2.COLOR_YUV2BGR)

        # Light denoise + sharpening helps distant and angled vehicles.
        denoised = cv2.bilateralFilter(enhanced, 5, 40, 40)
        sharpen_kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
        return cv2.filter2D(denoised, -1, sharpen_kernel)
    except Exception:
        return frame


def _schedule_background_task(coro) -> None:
    """Run IO-heavy side effects without blocking frame processing."""
    try:
        task = asyncio.create_task(coro)
        background_tasks.add(task)

        def _on_done(done_task: asyncio.Task) -> None:
            background_tasks.discard(done_task)
            try:
                done_task.result()
            except Exception as e:
                print(f"Background task error: {e}")

        task.add_done_callback(_on_done)
    except Exception as e:
        print(f"Failed to schedule background task: {e}")


def _should_send_parking_status_update(parking_id: str, now_ts: float) -> bool:
    """Throttle parking status PATCH calls to keep camera loop responsive."""
    last = float(parking_status_last_update.get(parking_id, 0.0) or 0.0)
    if (now_ts - last) < PARKING_STATUS_UPDATE_INTERVAL_SECONDS:
        return False
    parking_status_last_update[parking_id] = now_ts
    return True


def _should_send_traffic_status_update(camera_id: str, now_ts: float) -> bool:
    """Throttle traffic status PATCH calls to keep camera loop responsive."""
    last = float(traffic_status_last_update.get(camera_id, 0.0) or 0.0)
    if (now_ts - last) < TRAFFIC_STATUS_UPDATE_INTERVAL_SECONDS:
        return False
    traffic_status_last_update[camera_id] = now_ts
    return True


def _firebase_backoff_key(kind: str, target: str) -> str:
    return f"{kind}:{target}"


def _is_firebase_backoff_active(kind: str, target: str, now_ts: float) -> bool:
    return now_ts < float(firebase_backoff_until.get(_firebase_backoff_key(kind, target), 0.0) or 0.0)


def _set_firebase_backoff(kind: str, target: str, duration_seconds: float, now_ts: Optional[float] = None) -> None:
    ts = time.time() if now_ts is None else now_ts
    firebase_backoff_until[_firebase_backoff_key(kind, target)] = ts + max(0.5, float(duration_seconds))


def _is_network_timeout_error(exc: Exception) -> bool:
    return isinstance(exc, (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError))


def _is_global_firebase_network_backoff_active(now_ts: float) -> bool:
    return now_ts < float(firebase_network_backoff_until or 0.0)


def _set_global_firebase_network_backoff(duration_seconds: float, now_ts: Optional[float] = None) -> None:
    global firebase_network_backoff_until
    ts = time.time() if now_ts is None else now_ts
    firebase_network_backoff_until = ts + max(1.0, float(duration_seconds))


def _firebase_http_timeout(total_timeout_seconds: float) -> httpx.Timeout:
    total = max(1.0, float(total_timeout_seconds))
    return httpx.Timeout(
        connect=max(FIREBASE_HTTP_CONNECT_TIMEOUT_SECONDS, min(total + 4.0, 20.0)),
        read=max(FIREBASE_HTTP_READ_TIMEOUT_SECONDS, total),
        write=max(FIREBASE_HTTP_WRITE_TIMEOUT_SECONDS, total),
        pool=FIREBASE_HTTP_POOL_TIMEOUT_SECONDS,
    )


async def _firebase_request(method: str, url: str, *, json_payload: Optional[dict] = None,
                            timeout_seconds: float = 10.0) -> httpx.Response:
    """Run a Firebase REST request with slightly more tolerant network settings.

    Important: ignore broken proxy env vars for direct Firebase access.
    Some Windows environments expose HTTP(S)_PROXY pointing at a dead local port,
    which causes Firestore writes to fail with ConnectTimeout.
    """
    last_error: Optional[Exception] = None

    for attempt in range(FIREBASE_HTTP_RETRY_ATTEMPTS):
        try:
            async with httpx.AsyncClient(
                timeout=_firebase_http_timeout(timeout_seconds),
                http2=False,
                trust_env=False,
            ) as client:
                response = await client.request(method, url, json=json_payload)
                return response
        except Exception as e:
            last_error = e
            if attempt + 1 >= FIREBASE_HTTP_RETRY_ATTEMPTS:
                raise
            if _is_network_timeout_error(e):
                await asyncio.sleep(0.6 * (attempt + 1))
            else:
                raise

    if last_error:
        raise last_error
    raise RuntimeError("Firebase request failed without an error")


def _throttled_snapshot_log(camera_id: str, message: str, now_ts: float) -> None:
    last = float(snapshot_log_last_ts.get(camera_id, 0.0) or 0.0)
    if (now_ts - last) < SNAPSHOT_LOG_INTERVAL_SECONDS:
        return
    snapshot_log_last_ts[camera_id] = now_ts
    print(message)


def _remaining_seconds(until_ts: float, now_ts: float) -> float:
    return round(max(0.0, float(until_ts or 0.0) - now_ts), 2)


def anpr_bbox_xywh_to_xyxy(bbox: List[int]) -> List[int]:
    """Convert ANPR bbox [x, y, w, h] to [x1, y1, x2, y2]."""
    if not bbox or len(bbox) != 4:
        return [0, 0, 0, 0]

    x, y, w, h = map(int, bbox)
    return [x, y, x + max(1, w), y + max(1, h)]


def _plate_bboxes_match(box_a: List[int], box_b: List[int]) -> bool:
    """Match two vehicle boxes for OCR cache reuse."""
    try:
        iou = parking_ai._box_iou(box_a, box_b)
        overlap = parking_ai._box_overlap_min_ratio(box_a, box_b)
        return iou >= PLATE_CACHE_MATCH_IOU or overlap >= PLATE_CACHE_MATCH_OVERLAP_MIN
    except Exception:
        return False


def _prune_plate_cache(camera_id: str, now_ts: float) -> List[dict]:
    entries = plate_ocr_cache.get(camera_id, [])
    fresh = [
        e for e in entries
        if (now_ts - float(e.get("updated_at", 0.0))) <= PLATE_CACHE_TTL_SECONDS
        or (now_ts - float(e.get("last_ocr_try", 0.0))) <= (PLATE_CACHE_TTL_SECONDS * 0.75)
    ]
    if len(fresh) > PLATE_CACHE_MAX_ENTRIES_PER_CAMERA:
        fresh = fresh[-PLATE_CACHE_MAX_ENTRIES_PER_CAMERA:]
    plate_ocr_cache[camera_id] = fresh
    return fresh


def get_cached_plate(camera_id: str, bbox_xyxy: List[int], now_ts: float) -> tuple[str, float]:
    """Return recently recognized plate for a matching vehicle bbox."""
    entries = _prune_plate_cache(camera_id, now_ts)
    for entry in reversed(entries):
        if _plate_bboxes_match(entry.get("bbox", [0, 0, 0, 0]), bbox_xyxy):
            plate = str(entry.get("plate", "")).strip()
            conf = float(entry.get("confidence", 0.0) or 0.0)
            if plate:
                return plate, conf
    return "", 0.0


def should_retry_plate_ocr(camera_id: str, bbox_xyxy: List[int], now_ts: float) -> bool:
    """
    Limit expensive fallback OCR retries for the same vehicle region.
    Returns True when a new OCR attempt should be made.
    """
    entries = _prune_plate_cache(camera_id, now_ts)
    for entry in entries:
        if _plate_bboxes_match(entry.get("bbox", [0, 0, 0, 0]), bbox_xyxy):
            last_try = float(entry.get("last_ocr_try", 0.0) or 0.0)
            if (now_ts - last_try) < PLATE_OCR_RETRY_SECONDS:
                return False
            entry["last_ocr_try"] = now_ts
            entry["bbox"] = bbox_xyxy
            return True

    entries.append({
        "bbox": bbox_xyxy,
        "plate": "",
        "confidence": 0.0,
        "updated_at": 0.0,
        "last_ocr_try": now_ts,
    })
    plate_ocr_cache[camera_id] = entries
    return True


def update_plate_cache(camera_id: str, bbox_xyxy: List[int], plate_text: str, confidence: float, now_ts: float) -> None:
    """Store normalized plate text for fast temporal reuse."""
    if not plate_text:
        return

    entries = _prune_plate_cache(camera_id, now_ts)
    for entry in entries:
        if _plate_bboxes_match(entry.get("bbox", [0, 0, 0, 0]), bbox_xyxy):
            entry["bbox"] = bbox_xyxy
            entry["plate"] = plate_text
            entry["confidence"] = float(confidence)
            entry["updated_at"] = now_ts
            entry["last_ocr_try"] = now_ts
            return

    entries.append({
        "bbox": bbox_xyxy,
        "plate": plate_text,
        "confidence": float(confidence),
        "updated_at": now_ts,
        "last_ocr_try": now_ts,
    })
    if len(entries) > PLATE_CACHE_MAX_ENTRIES_PER_CAMERA:
        entries = entries[-PLATE_CACHE_MAX_ENTRIES_PER_CAMERA:]
    plate_ocr_cache[camera_id] = entries


INDIAN_STANDARD_PLATE_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z]{1,3}\d{4}$")
INDIAN_BH_PLATE_RE = re.compile(r"^\d{2}BH\d{4}[A-Z]{2}$")
INDIAN_OLD_PLATE_RE = re.compile(r"^[A-Z]{2,3}\d{4}$")
INDIAN_STATE_CODES = {
    "AN", "AP", "AR", "AS", "BR", "CG", "CH", "DD", "DL", "GA",
    "GJ", "HP", "HR", "JH", "JK", "KA", "KL", "LA", "LD", "MH",
    "ML", "MN", "MP", "MZ", "NL", "OD", "PB", "PY", "RJ", "SK",
    "TN", "TR", "TS", "UK", "UP", "WB",
}

ALPHA_FIX_MAP = {
    "0": "O",
    "1": "I",
    "2": "Z",
    "4": "A",
    "5": "S",
    "6": "G",
    "8": "B",
}

DIGIT_FIX_MAP = {
    "O": "0",
    "Q": "0",
    "I": "1",
    "L": "1",
    "Z": "2",
    "S": "5",
    "B": "8",
    "G": "6",
    "A": "4",
    "T": "1",
}


def _fix_chars_for_letters(text: str) -> str:
    return "".join(ALPHA_FIX_MAP.get(ch, ch) for ch in text)


def _fix_chars_for_digits(text: str) -> str:
    return "".join(DIGIT_FIX_MAP.get(ch, ch) for ch in text)


def _is_valid_indian_plate_format(plate: str) -> bool:
    if INDIAN_BH_PLATE_RE.match(plate):
        return True
    if INDIAN_OLD_PLATE_RE.match(plate):
        return True
    if INDIAN_STANDARD_PLATE_RE.match(plate):
        return plate[:2] in INDIAN_STATE_CODES
    return False


def normalize_indian_plate_text(raw_text: str) -> str:
    """
    Normalize OCR text and return only valid Indian plate formats.
    Prioritizes exact formats like MH13SA2005.
    """
    if not raw_text:
        return ""

    cleaned = re.sub(r"[^A-Z0-9]", "", str(raw_text).upper())
    if len(cleaned) < 6 or len(cleaned) > 12:
        return ""

    validator = getattr(anpr_pipeline, "validator", None) if anpr_pipeline else None
    if validator:
        try:
            is_valid, corrected, _ = validator.validate_plate(cleaned)
            if is_valid:
                return corrected

            corrected_try = validator.correct_ocr_errors(cleaned)
            is_valid2, corrected2, _ = validator.validate_plate(corrected_try)
            if is_valid2:
                return corrected2
        except Exception:
            pass

    if _is_valid_indian_plate_format(cleaned):
        return cleaned

    # Heuristic salvage for common 10-char standard plates.
    if len(cleaned) == 10:
        state = _fix_chars_for_letters(cleaned[:2])
        district = _fix_chars_for_digits(cleaned[2:4])
        series = _fix_chars_for_letters(cleaned[4:6])
        number = _fix_chars_for_digits(cleaned[6:])
        candidate = f"{state}{district}{series}{number}"
        if _is_valid_indian_plate_format(candidate):
            return candidate

    return ""


def _firestore_field_value(field: Optional[dict]):
    """Extract primitive value from Firestore REST field payload."""
    if not field:
        return None
    for key in (
        "stringValue",
        "integerValue",
        "doubleValue",
        "booleanValue",
        "timestampValue",
    ):
        if key in field:
            return field.get(key)
    if "nullValue" in field:
        return None
    return None


def _firestore_first_field_value(fields: dict, field_names: List[str]):
    """Try multiple Firestore field names and return first non-empty value."""
    for name in field_names:
        value = _firestore_field_value(fields.get(name))
        if value not in (None, ""):
            return value
    return None


def _as_bool(value, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return value != 0
    token = str(value).strip().lower()
    if token in {"1", "true", "yes", "y", "paid", "completed"}:
        return True
    if token in {"0", "false", "no", "n", "unpaid", "pending", ""}:
        return False
    return default


def _normalize_token(value) -> str:
    return str(value or "").strip().upper().replace(" ", "_")


def _parse_firestore_timestamp(ts_value) -> Optional[datetime]:
    if not ts_value:
        return None
    try:
        ts_str = str(ts_value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _booking_is_active_now(booking: dict, now_utc: datetime) -> tuple[bool, str]:
    """Validate booking state/time/payment for parking authorization."""
    status = _normalize_token(booking.get("status", ""))
    if status != "CONFIRMED":
        return False, "status_not_confirmed"

    if booking.get("cancelled_at"):
        return False, "booking_cancelled"

    if booking.get("exit_time"):
        return False, "vehicle_exited"

    if BOOKING_REQUIRE_PAYMENT_COMPLETED:
        payment_status = _normalize_token(booking.get("payment_status", ""))
        paid = _as_bool(booking.get("paid", False), default=False)
        payment_required = _as_bool(booking.get("payment_required", True), default=True)

        payment_done = payment_status in {"COMPLETED", "SUCCESS", "PAID", "CAPTURED"}
        payment_exempt = (not payment_required) or payment_status in {
            "",
            "NA",
            "N_A",
            "NONE",
            "NOT_REQUIRED",
            "NOTREQUIRED",
            "FREE",
            "EXEMPT",
        }

        if not (payment_done or paid or payment_exempt):
            return False, "payment_not_completed"

    start_ts = booking.get("booking_start")
    end_ts = booking.get("booking_end")

    if start_ts and now_utc < (start_ts - timedelta(seconds=BOOKING_GRACE_BEFORE_SECONDS)):
        return False, "booking_not_started"
    if end_ts and now_utc > (end_ts + timedelta(seconds=BOOKING_GRACE_AFTER_SECONDS)):
        return False, "booking_expired"

    return True, "confirmed_active"


async def fetch_confirmed_bookings_for_parking(parking_spot_id: str) -> tuple[List[dict], bool]:
    """
    Fetch confirmed bookings for one parking area.
    Returns (bookings, lookup_available).
    """
    if not parking_spot_id:
        return [], False

    now_ts = time.time()
    cached = parking_booking_cache.get(parking_spot_id)
    if _is_global_firebase_network_backoff_active(now_ts):
        if cached:
            return cached.get("bookings", []), False
        return [], False
    if _is_firebase_backoff_active("booking_fetch", parking_spot_id, now_ts):
        if cached:
            return cached.get("bookings", []), False
        return [], False

    if cached:
        backoff_until = float(cached.get("backoff_until", 0.0) or 0.0)
        if now_ts < backoff_until:
            return cached.get("bookings", []), False
        if (now_ts - float(cached.get("fetched_at", 0.0))) < BOOKING_CACHE_TTL_SECONDS:
            return cached.get("bookings", []), bool(parking_booking_lookup_state.get(parking_spot_id, True))

    confirmed_only_query = {
        "structuredQuery": {
            "from": [{"collectionId": "bookings"}],
            "where": {
                "compositeFilter": {
                    "op": "AND",
                    "filters": [
                        {
                            "fieldFilter": {
                                "field": {"fieldPath": "parkingSpotId"},
                                "op": "EQUAL",
                                "value": {"stringValue": parking_spot_id},
                            }
                        },
                        {
                            "fieldFilter": {
                                "field": {"fieldPath": "status"},
                                "op": "EQUAL",
                                "value": {"stringValue": "CONFIRMED"},
                            }
                        },
                    ],
                }
            },
            "limit": 300,
        }
    }

    fallback_by_parking_query = {
        "structuredQuery": {
            "from": [{"collectionId": "bookings"}],
            "where": {
                "fieldFilter": {
                    "field": {"fieldPath": "parkingSpotId"},
                    "op": "EQUAL",
                    "value": {"stringValue": parking_spot_id},
                }
            },
            "limit": 300,
        }
    }

    url = f"{FIRESTORE_URL}:runQuery?key={FIREBASE_CONFIG['apiKey']}"
    bookings: List[dict] = []
    lookup_available = False

    try:
        async def _run_booking_query(payload: dict) -> tuple[int, List[dict], str]:
            async with httpx.AsyncClient(timeout=BOOKING_FETCH_TIMEOUT_SECONDS) as client:
                response = await client.post(url, json=payload)
                status_code = int(response.status_code)
                body_text = response.text[:280] if status_code != 200 else ""
                if status_code != 200:
                    return status_code, [], body_text

                parsed = response.json()
                rows = parsed if isinstance(parsed, list) else []
                row_docs = []
                for row in rows:
                    doc = row.get("document")
                    if doc:
                        row_docs.append(doc)
                return status_code, row_docs, ""

        def _parse_booking_doc(doc: dict) -> Optional[dict]:
            fields = doc.get("fields", {})
            booking = {
                "id": doc.get("name", "").split("/")[-1],
                "parking_spot_id": _firestore_first_field_value(fields, ["parkingSpotId", "parking_id", "parkingId"]) or "",
                "vehicle_number": _firestore_first_field_value(fields, ["vehicleNumber", "vehicle_number", "vehicleNo"]) or "",
                "status": _firestore_first_field_value(fields, ["status", "bookingStatus"]) or "",
                "payment_status": _firestore_first_field_value(fields, ["paymentStatus", "payment_status"]) or "",
                "paid": _as_bool(_firestore_first_field_value(fields, ["paid", "isPaid"]), default=False),
                "payment_required": _as_bool(_firestore_first_field_value(fields, ["paymentRequired"]), default=True),
                "booking_start": _parse_firestore_timestamp(_firestore_first_field_value(fields, ["bookingStartTime", "startTime", "bookingStart"])),
                "booking_end": _parse_firestore_timestamp(_firestore_first_field_value(fields, ["bookingEndTime", "endTime", "bookingEnd"])),
                "booking_created": _parse_firestore_timestamp(_firestore_first_field_value(fields, ["bookingCreatedAt", "createdAt"])),
                "cancelled_at": _parse_firestore_timestamp(_firestore_first_field_value(fields, ["cancelledAt", "canceledAt"])),
                "entry_time": _parse_firestore_timestamp(_firestore_first_field_value(fields, ["entryTime"])),
                "exit_time": _parse_firestore_timestamp(_firestore_first_field_value(fields, ["exitTime"])),
            }
            if booking["parking_spot_id"] != parking_spot_id or not booking["vehicle_number"]:
                return None
            return booking

        primary_status, primary_docs, primary_error = await _run_booking_query(confirmed_only_query)
        if primary_status != 200:
            print(
                f"Booking query failed for {parking_spot_id} (status+spot): "
                f"{primary_status} {primary_error}"
            )
            # Rules or access issue: avoid hammering Firestore every cycle.
            if primary_status == 403:
                parking_booking_cache[parking_spot_id] = {
                    "fetched_at": now_ts,
                    "bookings": [],
                    "backoff_until": now_ts + BOOKING_PERMISSION_DENIED_BACKOFF_SECONDS,
                }
                parking_booking_lookup_state[parking_spot_id] = False
                return cached.get("bookings", []) if cached else [], False

        for doc in primary_docs:
            booking = _parse_booking_doc(doc)
            if booking:
                bookings.append(booking)

        # Fallback: some environments store mixed-case status or alternate field names.
        # If strict query returned nothing, try parking-only query and keep only confirmed records in Python.
        if primary_status == 200 and not bookings:
            fallback_status, fallback_docs, fallback_error = await _run_booking_query(fallback_by_parking_query)
            if fallback_status != 200:
                print(
                    f"Booking fallback query failed for {parking_spot_id} (spot only): "
                    f"{fallback_status} {fallback_error}"
                )
                parking_booking_lookup_state[parking_spot_id] = False
                return cached.get("bookings", []) if cached else [], False
            else:
                for doc in fallback_docs:
                    booking = _parse_booking_doc(doc)
                    if booking:
                        bookings.append(booking)

        lookup_available = True

    except Exception as e:
        print(f"Booking fetch error for parking {parking_spot_id}: {type(e).__name__}: {e!r}")
        _set_firebase_backoff("booking_fetch", parking_spot_id, BOOKING_FETCH_ERROR_BACKOFF_SECONDS, now_ts)
        if _is_network_timeout_error(e):
            _set_global_firebase_network_backoff(FIREBASE_NETWORK_BACKOFF_SECONDS, now_ts)
        parking_booking_lookup_state[parking_spot_id] = False
        return cached.get("bookings", []) if cached else [], False

    plate_index: Dict[str, List[dict]] = {}
    for booking in bookings:
        plate_key = normalize_indian_plate_text(booking.get("vehicle_number", ""))
        if not plate_key:
            continue
        plate_index.setdefault(plate_key, []).append(booking)

    parking_booking_cache[parking_spot_id] = {"fetched_at": now_ts, "bookings": bookings}
    parking_booking_plate_index_cache[parking_spot_id] = {
        "fetched_at": now_ts,
        "by_plate": plate_index,
    }
    parking_booking_lookup_state[parking_spot_id] = lookup_available
    return bookings, lookup_available


def _ensure_booking_refresh_for_parking(parking_spot_id: str) -> None:
    """Refresh bookings in background if there isn't already an active refresh."""
    if not parking_spot_id:
        return
    if _is_global_firebase_network_backoff_active(time.time()):
        return
    existing = booking_refresh_tasks.get(parking_spot_id)
    if existing and not existing.done():
        return

    task = asyncio.create_task(fetch_confirmed_bookings_for_parking(parking_spot_id))
    booking_refresh_tasks[parking_spot_id] = task

    def _done(done_task: asyncio.Task) -> None:
        booking_refresh_tasks.pop(parking_spot_id, None)
        try:
            done_task.result()
        except Exception as e:
            print(f"Booking refresh task error for {parking_spot_id}: {e}")

    task.add_done_callback(_done)


def _resolve_booking_map_from_cache(parking_spot_id: str, detected_plates: List[dict]) -> Dict[str, dict]:
    """Resolve booking decisions using current cache only (non-blocking)."""
    normalized_plates = []
    for plate_info in detected_plates:
        plate = normalize_indian_plate_text(plate_info.get("plate_number", ""))
        if plate:
            normalized_plates.append(plate)

    if not normalized_plates:
        return {}

    now_utc = datetime.now(timezone.utc)
    now_ts = time.time()
    cached = parking_booking_cache.get(parking_spot_id, {})
    cached_bookings: List[dict] = list(cached.get("bookings", []) or [])
    cache_age = now_ts - float(cached.get("fetched_at", 0.0) or 0.0)
    cache_is_fresh = bool(cached) and (cache_age < BOOKING_CACHE_TTL_SECONDS)
    lookup_available = bool(parking_booking_lookup_state.get(parking_spot_id, False))

    if not cache_is_fresh:
        _ensure_booking_refresh_for_parking(parking_spot_id)

    if not lookup_available:
        return {
            plate: {"authorized": False, "pending": True, "reason": "booking_lookup_unavailable", "booking_id": ""}
            for plate in set(normalized_plates)
        }

    index_cache = parking_booking_plate_index_cache.get(parking_spot_id, {})
    booking_by_plate: Dict[str, List[dict]] = dict(index_cache.get("by_plate", {}) or {})
    if not booking_by_plate and cached_bookings:
        for booking in cached_bookings:
            booking_plate = normalize_indian_plate_text(booking.get("vehicle_number", ""))
            if not booking_plate:
                continue
            booking_by_plate.setdefault(booking_plate, []).append(booking)

    result: Dict[str, dict] = {}
    for plate in set(normalized_plates):
        candidates = booking_by_plate.get(plate, [])
        if not candidates:
            result[plate] = {"authorized": False, "reason": "no_confirmed_booking_for_parking", "booking_id": ""}
            continue

        active_booking = None
        last_reason = "booking_not_active"
        for booking in candidates:
            is_active, reason = _booking_is_active_now(booking, now_utc)
            if is_active:
                active_booking = booking
                break
            last_reason = reason

        if active_booking:
            result[plate] = {
                "authorized": True,
                "reason": "confirmed_active",
                "booking_id": active_booking.get("id", ""),
            }
        else:
            result[plate] = {
                "authorized": False,
                "reason": last_reason,
                "booking_id": "",
            }

    return result


async def evaluate_detected_plates_booking(parking_spot_id: str, detected_plates: List[dict]) -> Dict[str, dict]:
    """
    For all detected plates in current frame, return booking authorization map.
    """
    normalized_plates = []
    for plate_info in detected_plates:
        plate = normalize_indian_plate_text(plate_info.get("plate_number", ""))
        if plate:
            normalized_plates.append(plate)

    if not normalized_plates:
        return {}

    now_utc = datetime.now(timezone.utc)
    now_ts = time.time()

    cached = parking_booking_cache.get(parking_spot_id, {})
    cached_bookings: List[dict] = list(cached.get("bookings", []) or [])
    cache_age = now_ts - float(cached.get("fetched_at", 0.0) or 0.0)
    cache_is_fresh = bool(cached) and (cache_age < BOOKING_CACHE_TTL_SECONDS)
    lookup_available = bool(parking_booking_lookup_state.get(parking_spot_id, False))

    if not cache_is_fresh:
        if cached_bookings:
            # Use stale cache immediately and refresh in background (fast path).
            _ensure_booking_refresh_for_parking(parking_spot_id)
        else:
            # First-time lookup: wait once to establish baseline booking state.
            cached_bookings, lookup_available = await fetch_confirmed_bookings_for_parking(parking_spot_id)

    if not lookup_available:
        # Booking lookup unavailable: keep detections pending (do not mark booked/unbooked yet).
        return {
            plate: {"authorized": False, "pending": True, "reason": "booking_lookup_unavailable", "booking_id": ""}
            for plate in set(normalized_plates)
        }

    index_cache = parking_booking_plate_index_cache.get(parking_spot_id, {})
    booking_by_plate: Dict[str, List[dict]] = dict(index_cache.get("by_plate", {}) or {})
    if not booking_by_plate and cached_bookings:
        for booking in cached_bookings:
            booking_plate = normalize_indian_plate_text(booking.get("vehicle_number", ""))
            if not booking_plate:
                continue
            booking_by_plate.setdefault(booking_plate, []).append(booking)

    result: Dict[str, dict] = {}
    for plate in set(normalized_plates):
        candidates = booking_by_plate.get(plate, [])
        if not candidates:
            result[plate] = {"authorized": False, "reason": "no_confirmed_booking_for_parking", "booking_id": ""}
            continue

        active_booking = None
        last_reason = "booking_not_active"
        for booking in candidates:
            is_active, reason = _booking_is_active_now(booking, now_utc)
            if is_active:
                active_booking = booking
                break
            last_reason = reason

        if active_booking:
            result[plate] = {
                "authorized": True,
                "reason": "confirmed_active",
                "booking_id": active_booking.get("id", ""),
            }
        else:
            result[plate] = {
                "authorized": False,
                "reason": last_reason,
                "booking_id": "",
            }

    return result


def _unbooked_key(parking_spot_id: str, plate_number: str) -> str:
    return f"{parking_spot_id}:{plate_number}"


def _clear_unbooked_plate_state(parking_spot_id: str, plate_number: str) -> None:
    key = _unbooked_key(parking_spot_id, plate_number)
    unbooked_plate_tracker.pop(key, None)


def _cleanup_unbooked_tracker(now_ts: float) -> None:
    stale_keys = [
        key
        for key, rec in unbooked_plate_tracker.items()
        if (now_ts - float(rec.get("last_seen", 0.0))) > UNBOOKED_TRACK_TTL_SECONDS
    ]
    for key in stale_keys:
        unbooked_plate_tracker.pop(key, None)


def _should_report_unbooked_plate(
    parking_spot_id: str,
    plate_number: str,
    now_ts: float,
    confidence: float = 0.0
) -> bool:
    """
    Return True only when the same unbooked plate is seen in consecutive cycles
    and cooldown has elapsed.
    """
    if float(confidence or 0.0) < UNBOOKED_MIN_CONFIDENCE:
        return False

    _cleanup_unbooked_tracker(now_ts)
    key = _unbooked_key(parking_spot_id, plate_number)
    rec = unbooked_plate_tracker.get(key)
    if rec:
        rec["count"] = int(rec.get("count", 0)) + 1
        rec["last_seen"] = now_ts
    else:
        rec = {"count": 1, "last_seen": now_ts}
    unbooked_plate_tracker[key] = rec

    if int(rec.get("count", 0)) < UNBOOKED_CONFIRM_FRAMES:
        return False

    last_saved = float(unbooked_violation_cooldown.get(key, 0.0))
    if (now_ts - last_saved) < UNBOOKED_VIOLATION_COOLDOWN_SECONDS:
        return False

    unbooked_violation_cooldown[key] = now_ts
    rec["count"] = 0
    return True


def _plate_detection_index(detections: List[dict]) -> Dict[str, dict]:
    """Map normalized plate to strongest detection in the current frame."""
    index: Dict[str, dict] = {}
    for det in detections:
        plate = normalize_indian_plate_text(det.get("plate", ""))
        if not plate:
            continue
        score = float(det.get("plate_confidence", 0.0) or 0.0)
        prev = index.get(plate)
        prev_score = float(prev.get("plate_confidence", 0.0) or 0.0) if prev else -1.0
        if score >= prev_score:
            index[plate] = det
    return index


def detect_plate_from_vehicle_roi(frame: np.ndarray, bbox_xyxy: List[int], quick_mode: bool = False) -> tuple[str, float]:
    """
    OCR fallback for toy/dummy vehicle setups:
    scan multiple sub-ROIs and preprocessing variants inside vehicle bbox.
    """
    if (
        frame is None
        or frame.size == 0
        or not bbox_xyxy
        or len(bbox_xyxy) != 4
        or anpr_pipeline is None
        or not hasattr(anpr_pipeline, "ocr_engine")
    ):
        return "", 0.0

    h, w = frame.shape[:2]
    x1, y1, x2, y2 = map(int, bbox_xyxy)
    x1 = max(0, min(x1, w - 1))
    y1 = max(0, min(y1, h - 1))
    x2 = max(0, min(x2, w - 1))
    y2 = max(0, min(y2, h - 1))
    if x2 <= x1 or y2 <= y1:
        return "", 0.0

    # Expand ROI to include pasted paper labels that may sit outside strict plate region.
    pad_x = max(4, int((x2 - x1) * 0.10))
    pad_y = max(4, int((y2 - y1) * 0.10))
    rx1 = max(0, x1 - pad_x)
    ry1 = max(0, y1 - pad_y)
    rx2 = min(w, x2 + pad_x)
    ry2 = min(h, y2 + pad_y)
    vehicle_roi = frame[ry1:ry2, rx1:rx2]
    if vehicle_roi.size == 0:
        return "", 0.0

    vh, vw = vehicle_roi.shape[:2]
    rois = [vehicle_roi]
    if vh > 24 and vw > 24:
        rois.append(vehicle_roi[int(vh * 0.45):, :])
        rois.append(vehicle_roi[int(vh * 0.30):int(vh * 0.90), int(vw * 0.05):int(vw * 0.95)])

    ocr_engine = anpr_pipeline.ocr_engine
    if not ocr_engine.paddle_reader and not ocr_engine.easy_reader:
        return "", 0.0

    best_plate = ""
    best_score = 0.0
    best_conf = 0.0

    def score_candidate(raw_text: str, conf: float):
        nonlocal best_plate, best_score, best_conf
        normalized = normalize_indian_plate_text(raw_text)
        if not normalized:
            return

        score = float(conf)
        if INDIAN_STANDARD_PLATE_RE.match(normalized):
            score += 0.20
        if len(normalized) == 10:
            score += 0.08

        if score > best_score:
            best_score = score
            best_conf = float(conf)
            best_plate = normalized

    # Fewer variants in quick mode for higher throughput.
    if quick_mode and len(rois) > 2:
        rois = rois[:2]

    for roi in rois:
        if roi is None or roi.size == 0:
            continue

        # Upscale helps OCR on small labels.
        rh, rw = roi.shape[:2]
        scale = max(1.0, min(2.2, 220.0 / max(1, rh)))
        resized = cv2.resize(roi, (max(1, int(rw * scale)), max(1, int(rh * scale))), interpolation=cv2.INTER_CUBIC)

        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY) if len(resized.shape) == 3 else resized
        gray = cv2.bilateralFilter(gray, 7, 40, 40)
        _, thr = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        thr_inv = cv2.bitwise_not(thr)
        variants = [resized, gray, thr, thr_inv]
        if not quick_mode:
            adap = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            variants.append(adap)

        for var in variants:
            try:
                if ocr_engine.paddle_reader:
                    for t, c in ocr_engine.read_paddle(var):
                        score_candidate(t, c)
                if ocr_engine.easy_reader:
                    for t, c in ocr_engine.read_easy(var):
                        score_candidate(t, c)
                # Ensemble pass is accurate but expensive - keep it for deeper mode.
                if not quick_mode:
                    t_ens, c_ens = ocr_engine.ensemble_read(var)
                    if t_ens:
                        score_candidate(t_ens, c_ens)
            except Exception:
                continue

            # Early exit on very strong confidence.
            if best_score >= 1.05:
                return best_plate, min(0.99, best_conf)

    return best_plate, min(0.99, best_conf)


def frame_to_data_uri(frame: np.ndarray, quality: int = WEBSOCKET_JPEG_QUALITY) -> str:
    """Encode frame to compact data URI for dashboard image snapshots."""
    if frame is None or frame.size == 0:
        return ""

    h, w = frame.shape[:2]
    encode_frame = frame
    if w > MAX_TRANSMIT_WIDTH:
        new_h = max(1, int((MAX_TRANSMIT_WIDTH / w) * h))
        encode_frame = cv2.resize(frame, (MAX_TRANSMIT_WIDTH, new_h), interpolation=cv2.INTER_AREA)

    ok, buffer = cv2.imencode(
        ".webp",
        encode_frame,
        [cv2.IMWRITE_WEBP_QUALITY, quality],
    )
    if not ok:
        return ""

    return f"data:image/webp;base64,{base64.b64encode(buffer).decode('utf-8')}"


def encode_preview_frame(frame: np.ndarray, quality: int = LIVE_PREVIEW_JPEG_QUALITY) -> bytes:
    """Encode raw camera frame for smoother preview streaming when detection is throttled."""
    if frame is None or frame.size == 0:
        return b""

    h, w = frame.shape[:2]
    preview = frame
    if w > LIVE_PREVIEW_MAX_WIDTH:
        new_h = max(1, int((LIVE_PREVIEW_MAX_WIDTH / w) * h))
        preview = cv2.resize(frame, (LIVE_PREVIEW_MAX_WIDTH, new_h), interpolation=cv2.INTER_AREA)

    ok, buffer = cv2.imencode(
        ".jpg",
        preview,
        [cv2.IMWRITE_JPEG_QUALITY, quality, cv2.IMWRITE_JPEG_OPTIMIZE, 1],
    )
    if not ok:
        return b""

    return buffer.tobytes()


def draw_detection_overlay_for_preview(frame: np.ndarray, detections: List[dict]) -> np.ndarray:
    """Draw latest known detections on live preview frame so boxes stay visible."""
    if frame is None or frame.size == 0:
        return frame

    if not detections:
        return frame

    preview = frame.copy()
    h, w = preview.shape[:2]

    def vehicle_label(v_type: str) -> str:
        return {
            "car": "CAR",
            "motorcycle": "BIKE",
            "bus": "BUS",
            "truck": "TRUCK",
            "bicycle": "CYCLE",
        }.get(str(v_type).lower(), str(v_type).upper())

    for det in detections:
        bbox = det.get("bbox") or [0, 0, 0, 0]
        if len(bbox) != 4:
            continue

        x1, y1, x2, y2 = map(int, bbox)
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(0, min(x2, w - 1))
        y2 = max(0, min(y2, h - 1))
        if x2 <= x1 or y2 <= y1:
            continue

        color_hex = det.get("color", "#00FF00")
        try:
            color_bgr = tuple(int(color_hex.lstrip('#')[i:i + 2], 16) for i in (4, 2, 0))
        except Exception:
            color_bgr = (0, 255, 0)

        confidence = int(float(det.get("confidence", 0.0)) * 100)
        vehicle_type = vehicle_label(det.get("type", "car"))
        booking_check_pending = bool(det.get("booking_check_pending", False))
        booking_authorized = det.get("booking_authorized", True)
        if booking_check_pending:
            booking_authorized = True
            color_bgr = (0, 255, 0)
        label = f"{vehicle_type} {confidence}%"
        plate_text = str(det.get("plate") or det.get("plate_number") or "").strip()
        if plate_text:
            label = f"{plate_text[:14]} | {vehicle_type} {confidence}%"
            if booking_check_pending:
                label = f"{plate_text[:14]} | CHECKING"
            elif booking_authorized is False:
                label = f"{plate_text[:14]} | NO BOOKING"
        elif booking_check_pending:
            label = f"CHECKING | {vehicle_type} {confidence}%"
        elif booking_authorized is False:
            label = f"NO BOOKING | {vehicle_type} {confidence}%"

        if booking_authorized is False:
            color_bgr = (0, 255, 0)

        cv2.rectangle(preview, (x1, y1), (x2, y2), color_bgr, 2)
        (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
        tag_y1 = max(0, y1 - lh - 10)
        cv2.rectangle(preview, (x1, tag_y1), (x1 + lw + 10, y1), (20, 20, 20), -1)
        cv2.rectangle(preview, (x1, tag_y1), (x1 + lw + 10, y1), color_bgr, 1)
        cv2.putText(
            preview,
            label,
            (x1 + 5, y1 - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (240, 240, 240),
            2,
        )

    return preview


def merge_detection_lists(
    primary: List[dict],
    secondary: List[dict],
    iou_threshold: float = 0.35,
    overlap_min_threshold: float = 0.65,
) -> List[dict]:
    """Merge two detection lists while removing overlapping duplicates."""
    merged = list(primary)

    for det in secondary:
        duplicated = False
        for existing in merged:
            iou = parking_ai._box_iou(det.get("bbox", [0, 0, 0, 0]), existing.get("bbox", [0, 0, 0, 0]))
            overlap_min = parking_ai._box_overlap_min_ratio(
                det.get("bbox", [0, 0, 0, 0]),
                existing.get("bbox", [0, 0, 0, 0]),
            )
            if iou >= iou_threshold or overlap_min >= overlap_min_threshold:
                duplicated = True
                break
        if not duplicated:
            merged.append(det)

    return merged


def sanitize_detections_for_count(frame: np.ndarray, detections: List[dict], mode: str = "parking") -> List[dict]:
    """Keep only renderable, stable detections so count matches visible boxes."""
    if frame is None or frame.size == 0 or not detections:
        return []

    h, w = frame.shape[:2]
    min_area = max(450, int(0.0009 * w * h))
    mode_norm = str(mode or "parking").lower()
    cleaned: List[dict] = []

    for det in detections:
        bbox = det.get("bbox") or [0, 0, 0, 0]
        if len(bbox) != 4:
            continue

        x1, y1, x2, y2 = map(int, bbox)
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(0, min(x2, w - 1))
        y2 = max(0, min(y2, h - 1))
        bw = x2 - x1
        bh = y2 - y1
        if bw < 18 or bh < 18 or (bw * bh) < min_area:
            continue

        conf = float(det.get("confidence", 0.0))
        source = str(det.get("source", "")).lower()
        if conf < 0.15:
            continue
        if source == "yolo" and conf < 0.25:
            continue

        # Parking-mode false-positive suppression:
        # vertical structures (pillars/walls) are often misclassified as bus/truck.
        det_type = str(det.get("type", "car")).lower()
        aspect_ratio = bw / max(1.0, float(bh))
        area_ratio = (bw * bh) / max(1.0, float(w * h))
        if mode_norm == "parking":
            if det_type in {"bus", "truck"}:
                # In this setup, genuine heavy vehicles should appear wider than pillars.
                if aspect_ratio < 0.62:
                    continue
                # Require stronger confidence + size for bus/truck in parking scenes.
                if conf < 0.45 or area_ratio < 0.020:
                    continue
            # Also reject very tall/thin boxes regardless of class in parking scenes.
            if aspect_ratio < 0.36 and area_ratio > 0.010:
                continue
        else:
            # Traffic-mode hard suppression for pillar/wall false positives.
            # In the user's setup these are repeatedly tagged as bus/truck.
            if det_type in {"bus", "truck"}:
                if aspect_ratio < 0.95:
                    continue
                if conf < 0.60 or area_ratio < 0.030:
                    continue
            # Global tall-thin rejection in traffic mode.
            if aspect_ratio < 0.40 and area_ratio > 0.008:
                continue

        normalized = dict(det)
        normalized["bbox"] = [x1, y1, x2, y2]
        normalized["confidence"] = conf
        cleaned.append(normalized)

    if not cleaned:
        return []

    return parking_ai._deduplicate_detections(
        cleaned,
        iou_threshold=0.30,
        overlap_min_threshold=0.55,
    )

# ==================== VIOLATION TRACKING ====================

# Track parking violations: parking_id -> {first_over_time, warning_sent, violation_saved}
violation_tracker: Dict[str, dict] = {}

# Grace period before capturing violation (10 seconds)
VIOLATION_GRACE_PERIOD = 5

# Stable count tracker - needs 3 consecutive over-capacity readings
stable_count_tracker: Dict[str, List[int]] = {}
STABLE_COUNT_THRESHOLD = 3  # Keep at 3 for good balance

# Minimum time between captures (2 minutes = 120 seconds)
MIN_CAPTURE_INTERVAL = 30
ENTRY_OVERFLOW_LATCH_SECONDS = 8
VIOLATION_REQUIRE_NEW_ENTRY = os.getenv("CITYFLUX_VIOLATION_REQUIRE_NEW_ENTRY", "0").strip() == "1"


def _is_same_vehicle_detection(det_a: dict, det_b: dict) -> bool:
    """Heuristic matching between detections across frames."""
    box_a = det_a.get("bbox", [0, 0, 0, 0])
    box_b = det_b.get("bbox", [0, 0, 0, 0])
    if len(box_a) != 4 or len(box_b) != 4:
        return False

    iou = parking_ai._box_iou(box_a, box_b)
    if iou >= 0.25:
        return True

    overlap_min = parking_ai._box_overlap_min_ratio(box_a, box_b)
    if overlap_min >= 0.45:
        return True

    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    acx, acy = (ax1 + ax2) / 2.0, (ay1 + ay2) / 2.0
    bcx, bcy = (bx1 + bx2) / 2.0, (by1 + by2) / 2.0
    center_dist = ((acx - bcx) ** 2 + (acy - bcy) ** 2) ** 0.5
    return center_dist <= 45


def _find_new_vehicle_entries(previous_detections: List[dict], current_detections: List[dict]) -> List[dict]:
    """Return detections that appear to be newly entered in the current frame."""
    if not current_detections:
        return []
    if not previous_detections:
        return list(current_detections)

    unmatched_current: List[dict] = []
    used_prev_indexes = set()

    for current in current_detections:
        matched_idx = None
        for idx, prev in enumerate(previous_detections):
            if idx in used_prev_indexes:
                continue
            if _is_same_vehicle_detection(current, prev):
                matched_idx = idx
                break
        if matched_idx is not None:
            used_prev_indexes.add(matched_idx)
        else:
            unmatched_current.append(current)

    return unmatched_current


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
    
    # âœ… FIX: Check if MAJORITY of recent readings are over capacity
    # (Not all readings need exact same count, just need to be positive)
    # Initialize tracker for this parking FIRST
    if target_id not in violation_tracker:
        violation_tracker[target_id] = {
            "first_over_time": None,
            "warning_sent": False,
            "last_violation_time": 0,
            "violation_count": 0,
            "last_warning_broadcast": 0,  # Track last time we sent warning to dashboard
            "prev_detections": [],
            "violator_bbox": None,
            "was_over_capacity": False,
            "pending_entry_until": 0.0,
        }
    
    tracker = violation_tracker[target_id]
    previous_detections = tracker.get("prev_detections", [])
    new_entries = _find_new_vehicle_entries(previous_detections, detections)

    # Start violation when overflow is stable.
    # Optional stricter mode requires a newly entered vehicle to trigger overflow.
    has_new_overflow_entry = (vehicle_count > total_slots) and (len(new_entries) > 0)
    if has_new_overflow_entry:
        tracker["violator_bbox"] = (new_entries[0].get("bbox") or None)
        tracker["pending_entry_until"] = current_time + ENTRY_OVERFLOW_LATCH_SECONDS
    entry_latched = float(tracker.get("pending_entry_until", 0.0)) >= current_time
    
    is_stable_over = False
    if len(stable_count_tracker[target_id]) >= STABLE_COUNT_THRESHOLD:
        over_readings = sum(1 for x in stable_count_tracker[target_id] if x > 0)
        # If 2 out of 3 readings are over, consider it stable
        is_stable_over = over_readings >= 2
        
        # DEBUG: Show detection stability
        if tracker.get("first_over_time") is None and is_stable_over:
            print(f"ðŸ“Š Detection history: {stable_count_tracker[target_id]} â†’ Stable over: {is_stable_over}")
        
    # Calculate average over_count for more stable value
    if is_stable_over:
        avg_over = sum(x for x in stable_count_tracker[target_id] if x > 0) / max(1, sum(1 for x in stable_count_tracker[target_id] if x > 0))
        over_count = int(avg_over)  # Use average for reporting
    
    if is_stable_over and over_count > 0:
        # VIOLATION: More vehicles than slots
        
        if tracker["first_over_time"] is None:
            can_start_timer = (has_new_overflow_entry or entry_latched) if VIOLATION_REQUIRE_NEW_ENTRY else True
            if not can_start_timer:
                tracker["prev_detections"] = detections
                tracker["was_over_capacity"] = vehicle_count > total_slots
                return

            # First detection of overcapacity - START TIMER
            tracker["first_over_time"] = current_time
            tracker["warning_sent"] = False
            tracker["last_warning_broadcast"] = current_time
            next_allowed_in = 0
            if tracker["last_violation_time"] > 0:
                next_allowed_in = max(0, int(MIN_CAPTURE_INTERVAL - (current_time - tracker["last_violation_time"])))
            print(f"\nðŸš¨ [{target_name}] VIOLATION STARTED! Over by {over_count} vehicles")
            print(f"   Grace period: {VIOLATION_GRACE_PERIOD} seconds | Next capture allowed in: {next_allowed_in}s\n")
            print(f"   [DEBUG] first_over_time set to {tracker['first_over_time']} (current_time: {current_time})")
            
            # Send warning via WebSocket (ONLY ONCE when violation starts)
            warning_data = {
                "type": "violation_warning",
                "target_id": target_id,
                "target_name": target_name,
                "vehicle_count": vehicle_count,
                "total_slots": total_slots,
                "over_count": over_count,
                "grace_remaining": VIOLATION_GRACE_PERIOD,
                "message": f"Parking over capacity by {over_count}! {VIOLATION_GRACE_PERIOD} seconds to remove vehicles.",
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
            time_since_last = current_time - tracker["last_violation_time"]
            
            print(f"   [DEBUG] Elapsed since over-capacity: {elapsed:.2f}s (grace remaining: {grace_remaining:.2f}s)")
            print(f"   [DEBUG] Time since last violation: {time_since_last:.2f}s (min interval: {MIN_CAPTURE_INTERVAL}s)")
            if elapsed >= VIOLATION_GRACE_PERIOD:
                # Grace period expired - CHECK IF WE CAN CAPTURE
                
                # MAJOR FIX: Minimum 2 minutes (120s) between captures
                if time_since_last >= MIN_CAPTURE_INTERVAL:
                    print(f"   [DEBUG] Grace expired and min interval passed. Proceeding to capture violation.")
                    print(f"\nðŸ“¸ [{target_name}] CAPTURING VIOLATION! Over by {over_count} vehicles")
                    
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
                        plates=recent_plates,
                        violator_bbox=tracker.get("violator_bbox")
                    )
                    
                    if success:
                        print(f"   [DEBUG] Violation successfully saved to Firebase.")
                        tracker["last_violation_time"] = current_time
                        tracker["violation_count"] += 1
                        tracker["pending_entry_until"] = 0.0
                        
                        # DON'T reset timer - let it stay in violation state
                        # Only reset when actually back to normal capacity
                        
                        print(f"âœ… Violation #{tracker['violation_count']} saved!")
                        print(f"   Next capture allowed in: {MIN_CAPTURE_INTERVAL} seconds\n")

                        # Send violation alert to dashboard after successful capture.
                        violation_alert = {
                            "type": "violation_captured",
                            "target_id": target_id,
                            "target_name": target_name,
                            "vehicle_count": vehicle_count,
                            "total_slots": total_slots,
                            "over_count": over_count,
                            "violation_number": tracker["violation_count"],
                            "message": f"ðŸš¨ VIOLATION: {over_count} extra vehicles captured!",
                            "timestamp": datetime.now().isoformat()
                        }
                        
                        for dashboard in list(connected_dashboards):
                            try:
                                await dashboard.send_json(violation_alert)
                            except:
                                pass
                    else:
                        print(f"   [DEBUG] Violation NOT saved (save_violation_to_firebase returned False)")
                    # Prevent rapid repeated capture attempts when persistence fails.
                    tracker["last_violation_time"] = current_time
                else:
                    print(f"   [DEBUG] Too soon to capture again. Waiting for min interval.")
                    # Too soon to capture again - just log silently (only once per minute)
                    if int(time_since_last) % 60 == 0 and int(time_since_last) > 0:
                        wait_time = int(MIN_CAPTURE_INTERVAL - time_since_last)
                        print(f"â³ [{target_name}] Still over capacity. Next capture in {wait_time}s")
            
            elif not tracker["warning_sent"] and elapsed >= 5:
                # 5 second warning (halfway point) - SEND ONLY ONCE
                tracker["warning_sent"] = True
                print(f"â° [{target_name}] 5 seconds remaining!")
                
                warning_data = {
                    "type": "violation_warning",
                    "target_id": target_id,
                    "target_name": target_name,
                    "over_count": over_count,
                    "grace_remaining": int(grace_remaining),
                    "message": f"â° 5 seconds remaining! {over_count} vehicles must leave.",
                    "timestamp": datetime.now().isoformat()
                }
                
                for dashboard in list(connected_dashboards):
                    try:
                        await dashboard.send_json(warning_data)
                    except:
                        pass
    
    else:
        # Within capacity OR not stable - reset tracker
        # âœ… FIX: Check if MAJORITY of readings are under/at capacity
        is_stable_under = False
        if len(stable_count_tracker[target_id]) >= STABLE_COUNT_THRESHOLD:
            under_readings = sum(1 for x in stable_count_tracker[target_id] if x <= 0)
            # If 2 out of 3 readings are under/at capacity, consider it cleared
            is_stable_under = under_readings >= 2
        
        if is_stable_under and tracker["first_over_time"] is not None:
            print(f"\nâœ… [{target_name}] VIOLATION CLEARED - Back within capacity!\n")
            tracker["first_over_time"] = None
            tracker["warning_sent"] = False
            tracker["violator_bbox"] = None
            tracker["pending_entry_until"] = 0.0
            
            # Send cleared message (ONLY ONCE when state changes)
            cleared_data = {
                "type": "violation_cleared",
                "target_id": target_id,
                "target_name": target_name,
                "vehicle_count": vehicle_count,
                "total_slots": total_slots,
                "message": "âœ… Parking within capacity",
                "timestamp": datetime.now().isoformat()
            }
            
            for dashboard in list(connected_dashboards):
                try:
                    await dashboard.send_json(cleared_data)
                except:
                    pass

    tracker["prev_detections"] = detections
    tracker["was_over_capacity"] = vehicle_count > total_slots


async def save_violation_to_firebase(
    camera_id: str,
    target_id: str,
    target_name: str,
    vehicle_count: int,
    total_slots: int,
    over_count: int,
    frame: np.ndarray,
    detections: List[dict],
    plates: List[dict],
    violator_bbox: Optional[List[int]] = None,
):
    """Save parking violation with evidence to Firebase"""
    now_ts = time.time()
    if _is_global_firebase_network_backoff_active(now_ts):
        return False

    try:
        captured_at = datetime.now()

        # Draw vehicle markers; highlight only overflow vehicles in red.
        evidence_frame = frame.copy()

        normalized_detections: List[dict] = []
        for det in detections:
            bbox = det.get("bbox") or [0, 0, 0, 0]
            if len(bbox) != 4:
                continue

            x1, y1, x2, y2 = map(int, bbox)
            if x2 <= x1 or y2 <= y1:
                continue
            confidence = float(det.get("confidence", 0.0))
            vehicle_class = str(det.get("type") or det.get("class") or "car")

            normalized_detections.append({
                "bbox": [x1, y1, x2, y2],
                "confidence": confidence,
                "type": vehicle_class
            })

        red_indexes = set()
        if violator_bbox and len(violator_bbox) == 4 and normalized_detections:
            best_idx = -1
            best_score = 0.0
            for i, det in enumerate(normalized_detections):
                iou = parking_ai._box_iou(det["bbox"], violator_bbox)
                overlap_min = parking_ai._box_overlap_min_ratio(det["bbox"], violator_bbox)
                score = max(iou, overlap_min)
                if score > best_score:
                    best_score = score
                    best_idx = i
            if best_idx >= 0:
                red_indexes.add(best_idx)

        # Fallback: if we couldn't match a violator box, use strongest overflow detections.
        if not red_indexes:
            extra_to_mark = max(0, min(over_count, len(normalized_detections)))
            ranked_indexes = sorted(
                range(len(normalized_detections)),
                key=lambda i: normalized_detections[i]["confidence"],
                reverse=True
            )
            red_indexes = set(ranked_indexes[:extra_to_mark])

        for idx, det in enumerate(normalized_detections):
            x1, y1, x2, y2 = det["bbox"]
            confidence = det["confidence"]
            vehicle_class = str(det["type"])
            is_extra = idx in red_indexes
            box_color = (0, 0, 255) if is_extra else (0, 255, 0)

            cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), box_color, 3)

            label_prefix = "EXTRA " if is_extra else ""
            label = f"{label_prefix}{vehicle_class.upper()} {confidence:.0%}"
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)

            cv2.rectangle(
                evidence_frame,
                (x1, y1 - label_size[1] - 10),
                (x1 + label_size[0] + 10, y1),
                box_color,
                -1
            )

            cv2.putText(
                evidence_frame,
                label,
                (x1 + 5, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            cv2.circle(evidence_frame, (center_x, center_y), 8, box_color, -1)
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
            cv2.FONT_HERSHEY_DUPLEX,
            1.2,
            (0, 0, 255),
            3
        )
        
        # Timestamp
        timestamp_text = captured_at.strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(
            evidence_frame,
            timestamp_text,
            (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )
        
        # Encode marked frame and upload to Firebase Storage.
        _, buffer = cv2.imencode('.jpg', evidence_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        image_bytes = buffer.tobytes()
        storage_info = await upload_violation_image_to_storage(
            image_bytes=image_bytes,
            camera_id=camera_id,
            target_id=target_id,
            captured_at=captured_at,
        )
        frame_base64 = base64.b64encode(image_bytes).decode('utf-8')
        if not storage_info:
            print("âš ï¸ Storage upload failed; saving violation with inline evidence_image fallback.")
        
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
                "timestamp": {"stringValue": captured_at.isoformat()},
                "date": {"stringValue": captured_at.strftime("%Y-%m-%d")},
                "time": {"stringValue": captured_at.strftime("%H:%M:%S")},
                "status": {"stringValue": "pending"},  # pending, reviewed, resolved
                "evidence_image": {"stringValue": storage_info["download_url"] if storage_info else f"data:image/jpeg;base64,{frame_base64}"},
                "evidence_image_source": {"stringValue": "firebase_storage" if storage_info else "inline_base64_fallback"},
                "evidence_storage_bucket": {"stringValue": storage_info["bucket"] if storage_info else ""},
                "evidence_storage_path": {"stringValue": storage_info["path"] if storage_info else ""},
                "vehicle_details": {"stringValue": json.dumps([{
                    "type": d["type"],
                    "confidence": round(d["confidence"] * 100, 1),
                    "is_extra": idx in red_indexes
                } for idx, d in enumerate(normalized_detections[:10])])},  # First 10 vehicles
                "detected_plates": {"stringValue": json.dumps([{
                    "plate_number": p.get("plate_number", ""),
                    "confidence": round(p.get("confidence", 0) * 100, 1),
                    "vehicle_type": p.get("vehicle_type", "car")
                } for p in plates[:10]])},  # First 10 plates
            }
        }
        
        # Save to Firestore
        url = f"{FIRESTORE_URL}/parking-camera-violation?key={FIREBASE_CONFIG['apiKey']}"
        print(f"ðŸ“¤ Saving violation to Firebase...")
        print(f"   URL: {url}")
        print(f"   Data: vehicle_count={vehicle_count}, over_count={over_count}")
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=violation_data)
            
            if response.status_code in [200, 201]:
                print(f"âœ… VIOLATION SAVED TO FIREBASE! {target_name} ({over_count} over)")
                print(f"   Response: {response.status_code}")
                return True
            else:
                print(f"âŒ Failed to save violation: {response.status_code}")
                print(f"   Error: {response.text[:500]}")
                return False
                
    except Exception as e:
        if _is_network_timeout_error(e):
            _set_global_firebase_network_backoff(FIREBASE_NETWORK_BACKOFF_SECONDS, now_ts)
        print(f"âŒ Error saving violation: {e}")
        import traceback
        traceback.print_exc()
        return False


async def save_unbooked_vehicle_violation_to_firebase(
    camera_id: str,
    target_id: str,
    target_name: str,
    plate_number: str,
    reason: str,
    frame: np.ndarray,
    detection: Optional[dict] = None,
    booking_check: Optional[dict] = None,
) -> bool:
    """Save parking-camera violation when detected plate has no active confirmed booking."""
    now_ts = time.time()
    if _is_global_firebase_network_backoff_active(now_ts):
        return False
    if _is_firebase_backoff_active("unbooked_violation", target_id, now_ts):
        return False

    try:
        normalized_plate = normalize_indian_plate_text(plate_number)
        if not normalized_plate:
            return False

        captured_at = datetime.now()
        if frame is not None and getattr(frame, "size", 0) > 0:
            evidence_frame = frame.copy()
        else:
            evidence_frame = np.zeros((480, 640, 3), dtype=np.uint8)

        bbox = (detection or {}).get("bbox") if detection else None
        vehicle_type = str((detection or {}).get("type") or "car")
        det_conf = float((detection or {}).get("confidence", 0.0) or 0.0)
        if bbox and len(bbox) == 4:
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
            cv2.putText(
                evidence_frame,
                f"{normalized_plate} | NO BOOKING",
                (x1, max(22, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 0, 255),
                2,
            )

        header = evidence_frame.copy()
        cv2.rectangle(header, (0, 0), (evidence_frame.shape[1], 86), (30, 30, 30), -1)
        evidence_frame = cv2.addWeighted(evidence_frame, 0.8, header, 0.2, 0)
        cv2.putText(
            evidence_frame,
            "UNBOOKED VEHICLE VIOLATION",
            (18, 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.85,
            (0, 0, 255),
            2,
        )
        cv2.putText(
            evidence_frame,
            f"Plate: {normalized_plate} | Parking: {target_name[:30]}",
            (18, 58),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            evidence_frame,
            captured_at.strftime("%Y-%m-%d %H:%M:%S"),
            (18, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (210, 210, 210),
            1,
        )

        ok, buffer = cv2.imencode(".jpg", evidence_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            return False
        image_bytes = buffer.tobytes()

        storage_info = await upload_violation_image_to_storage(
            image_bytes=image_bytes,
            camera_id=camera_id,
            target_id=target_id,
            captured_at=captured_at,
        )
        frame_base64 = base64.b64encode(image_bytes).decode("utf-8")
        booking_id = str((booking_check or {}).get("booking_id") or "")

        violation_payload = {
            "fields": {
                "type": {"stringValue": "unbooked_vehicle_violation"},
                "violation_category": {"stringValue": "booking_validation"},
                "camera_id": {"stringValue": camera_id},
                "parking_id": {"stringValue": target_id},
                "parking_name": {"stringValue": target_name},
                "plate_number": {"stringValue": normalized_plate},
                "vehicle_type": {"stringValue": vehicle_type},
                "detection_confidence": {"doubleValue": det_conf},
                "booking_status": {"stringValue": "UNAUTHORIZED"},
                "violation_reason": {"stringValue": str(reason or "no_confirmed_booking_for_parking")},
                "booking_id": {"stringValue": booking_id},
                # Keep these fields for compatibility with existing violation list parsing.
                "vehicle_count": {"integerValue": "0"},
                "total_slots": {"integerValue": "0"},
                "over_count": {"integerValue": "0"},
                "timestamp": {"stringValue": captured_at.isoformat()},
                "date": {"stringValue": captured_at.strftime("%Y-%m-%d")},
                "time": {"stringValue": captured_at.strftime("%H:%M:%S")},
                "status": {"stringValue": "pending"},
                "detected_plates": {"stringValue": json.dumps([{
                    "plate_number": normalized_plate,
                    "confidence": round(det_conf * 100, 1),
                    "vehicle_type": vehicle_type,
                    "authorized": False,
                    "reason": reason,
                }])},
                "vehicle_details": {"stringValue": json.dumps([{
                    "type": vehicle_type,
                    "confidence": round(det_conf * 100, 1),
                    "is_extra": False,
                    "booking_authorized": False,
                }])},
                "evidence_image": {"stringValue": storage_info["download_url"] if storage_info else f"data:image/jpeg;base64,{frame_base64}"},
                "evidence_image_source": {"stringValue": "firebase_storage" if storage_info else "inline_base64_fallback"},
                "evidence_storage_bucket": {"stringValue": storage_info["bucket"] if storage_info else ""},
                "evidence_storage_path": {"stringValue": storage_info["path"] if storage_info else ""},
            }
        }

        url = f"{FIRESTORE_URL}/parking-camera-violation?key={FIREBASE_CONFIG['apiKey']}"
        async with httpx.AsyncClient(timeout=UNBOOKED_VIOLATION_POST_TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=violation_payload)
            if response.status_code in [200, 201]:
                print(f"ðŸš« Unbooked vehicle violation saved: {normalized_plate} @ {target_name}")
                return True
            _set_firebase_backoff("unbooked_violation", target_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
            print(f"âŒ Failed to save unbooked violation: {response.status_code} {response.text[:280]}")
            return False

    except Exception as e:
        _set_firebase_backoff("unbooked_violation", target_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
        if _is_network_timeout_error(e):
            _set_global_firebase_network_backoff(FIREBASE_NETWORK_BACKOFF_SECONDS, now_ts)
        print(f"âŒ Error saving unbooked vehicle violation: {type(e).__name__}: {e!r}")
        return False


async def upload_violation_image_to_storage(
    image_bytes: bytes,
    camera_id: str,
    target_id: str,
    captured_at: datetime,
) -> Optional[dict]:
    """Upload violation evidence image to Firebase Storage and return metadata."""
    if not image_bytes:
        return None
    now_ts = time.time()
    if _is_global_firebase_network_backoff_active(now_ts):
        return None
    if _is_firebase_backoff_active("storage_upload", target_id, now_ts):
        return None

    # Match storage rules path shape: /violations/{violationId} (single path segment).
    object_path = f"violations/{target_id}_{camera_id}_{int(captured_at.timestamp() * 1000)}.jpg"

    configured_bucket = (FIREBASE_CONFIG.get("storageBucket") or "").strip()
    env_bucket = os.getenv("FIREBASE_STORAGE_BUCKET", "").strip()
    candidate_buckets = []
    for b in [
        env_bucket,
        configured_bucket,
        f"{FIREBASE_CONFIG['projectId']}.firebasestorage.app",
        f"{FIREBASE_CONFIG['projectId']}.appspot.com",
    ]:
        if b and b not in candidate_buckets:
            candidate_buckets.append(b)

    auth_token = os.getenv("FIREBASE_STORAGE_AUTH_TOKEN", "").strip()
    headers = {"Content-Type": "image/jpeg"}
    if auth_token:
        headers["Authorization"] = f"Firebase {auth_token}"

    last_error = ""
    try:
        async with httpx.AsyncClient(timeout=STORAGE_UPLOAD_TIMEOUT_SECONDS) as client:
            for bucket in candidate_buckets:
                upload_url = (
                    f"https://firebasestorage.googleapis.com/v0/b/{bucket}/o"
                    f"?uploadType=media&name={quote(object_path, safe='')}"
                )
                response = await client.post(upload_url, content=image_bytes, headers=headers)

                if response.status_code in [200, 201]:
                    payload = response.json()
                    stored_name = payload.get("name", object_path)
                    token = payload.get("downloadTokens", "")
                    encoded_name = quote(stored_name, safe="")
                    if token:
                        download_url = (
                            f"https://firebasestorage.googleapis.com/v0/b/{bucket}/o/{encoded_name}"
                            f"?alt=media&token={token}"
                        )
                    else:
                        download_url = (
                            f"https://firebasestorage.googleapis.com/v0/b/{bucket}/o/{encoded_name}?alt=media"
                        )

                    print(f"âœ… Violation image uploaded to Storage: {bucket}/{stored_name}")
                    return {"bucket": bucket, "path": stored_name, "download_url": download_url}

                # Try next bucket only for bucket-not-found.
                if response.status_code == 404:
                    last_error = f"{bucket}: {response.text[:200]}"
                    continue

                if response.status_code in [401, 403]:
                    print("âŒ Storage auth denied. Set FIREBASE_STORAGE_AUTH_TOKEN or relax storage rules.")
                    print(f"   Bucket: {bucket}, Status: {response.status_code}, Error: {response.text[:300]}")
                    _set_firebase_backoff("storage_upload", target_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
                    return None

                last_error = f"{bucket}: {response.status_code} {response.text[:300]}"

        print("âŒ Failed to upload violation image to Storage for all buckets.")
        if last_error:
            print(f"   Last error: {last_error}")
        _set_firebase_backoff("storage_upload", target_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
        return None
    except Exception as e:
        _set_firebase_backoff("storage_upload", target_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
        if _is_network_timeout_error(e):
            _set_global_firebase_network_backoff(FIREBASE_NETWORK_BACKOFF_SECONDS, now_ts)
        print(f"âŒ Storage upload error: {type(e).__name__}: {e!r}")
        return None


# ==================== FIREBASE HELPERS ====================

async def fetch_parking_areas():
    """Fetch parking areas from Firebase"""
    def normalize_area(area_id: str, data: dict) -> dict:
        name = data.get("name") or data.get("address") or data.get("locationName") or area_id
        total_slots = data.get("totalSlots")
        if total_slots is None:
            total_slots = data.get("slots", 20)
        return {
            "id": str(area_id),
            "name": str(name),
            "totalSlots": int(total_slots or 20),
            "address": str(data.get("address") or data.get("location") or ""),
        }

    async def fetch_from_admin_sdk():
        if not (firebase_admin_initialized and firestore_admin_db is not None):
            return []
        try:
            areas = []
            for coll_name in ["parking", "parking_spots", "map_parking_spots"]:
                docs = firestore_admin_db.collection(coll_name).stream()
                for doc in docs:
                    data = doc.to_dict() or {}
                    areas.append(normalize_area(doc.id, data))
            if areas:
                print(f"Firebase Admin SDK returned {len(areas)} parking areas")
            return areas
        except Exception as e:
            print(f"Firebase Admin SDK fetch error: {e}")
            return []

    async def fetch_from_dashboard_api():
        try:
            url = f"{DASHBOARD_API_BASE_URL}/api/cameras?type=parking"
            print(f"Fallback fetch from dashboard API: {url}")
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url)
                if response.status_code != 200:
                    print(f"Dashboard API returned status {response.status_code}")
                    return []

                payload = response.json()
                cameras = payload.get("cameras", [])
                areas = []
                for cam in cameras:
                    parking_data = cam.get("parkingData") or {}
                    area_id = cam.get("firestoreId") or cam.get("id")
                    if not area_id:
                        continue

                    total_slots = parking_data.get("totalSlots")
                    if total_slots is None:
                        total_slots = cam.get("totalSlots", 20)

                    areas.append({
                        "id": str(area_id),
                        "name": cam.get("name") or cam.get("address") or str(area_id),
                        "totalSlots": int(total_slots or 20),
                        "address": parking_data.get("address") or cam.get("address") or "",
                    })

                print(f"Dashboard API returned {len(areas)} parking areas")
                return areas
        except Exception as e:
            print(f"Dashboard API fallback error: {e}")
            return []

    async def fetch_from_realtime_db():
        try:
            url = f"{FIREBASE_CONFIG['databaseURL'].rstrip('/')}/parking_live.json"
            print(f"Fallback fetch from Realtime DB: {url}")
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url)
                if response.status_code != 200:
                    print(f"Realtime DB returned status {response.status_code}")
                    return []

                payload = response.json() or {}
                if not isinstance(payload, dict):
                    return []

                areas = []
                for area_id, data in payload.items():
                    if not isinstance(data, dict):
                        continue
                    areas.append(normalize_area(str(area_id), data))

                print(f"Realtime DB returned {len(areas)} parking areas")
                return areas
        except Exception as e:
            print(f"Realtime DB fallback error: {e}")
            return []

    admin_areas = await fetch_from_admin_sdk()
    if admin_areas:
        return admin_areas

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            rest_areas = []
            for coll_name in ["parking", "parking_spots", "map_parking_spots"]:
                url = f"{FIRESTORE_URL}/{coll_name}?key={FIREBASE_CONFIG['apiKey']}"
                print(f"ðŸ”¥ Fetching from: {url}")
                response = await client.get(url)
                print(f"ðŸ”¥ Response status: {response.status_code}")

                if response.status_code != 200:
                    print(f"âŒ Firebase returned status {response.status_code}")
                    print(f"Response: {response.text[:200]}")
                    continue

                data = response.json()
                documents = data.get("documents", [])
                print(f"ðŸ”¥ Found {len(documents)} documents in {coll_name}")

                for doc in documents:
                    doc_id = doc["name"].split("/")[-1]
                    fields = doc.get("fields", {})

                    def get_val(f):
                        if not f:
                            return None
                        return f.get("stringValue") or f.get("integerValue") or f.get("booleanValue")

                    rest_areas.append(normalize_area(doc_id, {
                        "name": get_val(fields.get("name")),
                        "address": get_val(fields.get("address")),
                        "locationName": get_val(fields.get("locationName")),
                        "location": get_val(fields.get("location")),
                        "totalSlots": get_val(fields.get("totalSlots")),
                        "slots": get_val(fields.get("slots")),
                    }))

            if rest_areas:
                return rest_areas

            print("Parking REST returned empty list, trying dashboard fallback")
    except Exception as e:
        print(f"âŒ Firebase fetch error: {e}")
        import traceback
        traceback.print_exc()

    realtime_areas = await fetch_from_realtime_db()
    if realtime_areas:
        return realtime_areas

    # Final fallback when direct Firebase access fails (apiKey restrictions, etc).
    return await fetch_from_dashboard_api()


async def fetch_traffic_cameras():
    """Fetch traffic cameras from Firebase"""
    async def fetch_from_dashboard_api():
        try:
            url = f"{DASHBOARD_API_BASE_URL}/api/cameras?type=traffic"
            print(f"Fallback fetch from dashboard API: {url}")
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url)
                if response.status_code != 200:
                    print(f"Dashboard API returned status {response.status_code}")
                    return []

                payload = response.json()
                cameras = []
                for cam in payload.get("cameras", []):
                    cam_id = cam.get("id")
                    if not cam_id:
                        continue

                    cameras.append({
                        "id": str(cam_id),
                        "name": cam.get("name") or "Camera",
                        "location": cam.get("locationName") or cam.get("address") or "",
                        "countedVehicles": int(cam.get("countedVehicles") or cam.get("vehicleCount") or 0),
                    })

                print(f"Dashboard API returned {len(cameras)} traffic cameras")
                return cameras
        except Exception as e:
            print(f"Dashboard API fallback error: {e}")
            return []

    try:
        url = f"{FIRESTORE_URL}/traffic-cameras?key={FIREBASE_CONFIG['apiKey']}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            if response.status_code != 200:
                print(f"Traffic Firebase returned status {response.status_code}: {response.text[:200]}")
            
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
                        "location": get_val(fields.get("location")) or "",
                        "countedVehicles": int(
                            get_val(fields.get("countedVehicles"))
                            or get_val(fields.get("counted"))
                            or get_val(fields.get("vehicleCount"))
                            or 0
                        ),
                    })

                if cameras:
                    return cameras

                print("Traffic REST returned empty list, trying dashboard fallback")
    except Exception as e:
        print(f"Firebase fetch error: {e}")

    return await fetch_from_dashboard_api()


async def _prime_booking_sync_for_camera(camera_id: str, target_id: str):
    """Warm booking cache in background so camera start API returns quickly."""
    if not target_id:
        return
    try:
        prefetched, lookup_ok = await fetch_confirmed_bookings_for_parking(target_id)
        cam_info = webcam_manager.camera_info.get(camera_id)
        if cam_info is not None:
            cam_info["booking_sync_ready"] = bool(lookup_ok)
            cam_info["booking_sync_last_try"] = time.time()
            cam_info["booking_sync_booking_count"] = len(prefetched)
        if lookup_ok:
            print(f"Booking sync ready for {target_id}: {len(prefetched)} bookings loaded")
        else:
            print(f"Booking sync pending for {target_id}. Unbooked checks will wait for next retry.")
    except Exception as e:
        print(f"Initial booking sync failed for {target_id}: {e}")


async def update_parking_in_firebase(parking_id: str, available: int, occupied: int, vehicle_counts: dict):
    """Update parking status in Firebase"""
    now_ts = time.time()
    if _is_global_firebase_network_backoff_active(now_ts):
        return
    if _is_firebase_backoff_active("parking_update", parking_id, now_ts):
        return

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
        
        async with httpx.AsyncClient(timeout=PARKING_UPDATE_TIMEOUT_SECONDS) as client:
            response = await client.patch(url, json=payload)
            if response.status_code not in [200, 201]:
                _set_firebase_backoff("parking_update", parking_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
                print(f"Firebase update error [{parking_id}]: HTTP {response.status_code} {response.text[:160]}")
    except Exception as e:
        _set_firebase_backoff("parking_update", parking_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
        if _is_network_timeout_error(e):
            _set_global_firebase_network_backoff(FIREBASE_NETWORK_BACKOFF_SECONDS, now_ts)
        print(f"Firebase update error [{parking_id}]: {type(e).__name__}: {e!r}")


async def update_traffic_in_firebase(camera_id: str, vehicle_count: int, vehicle_counts: dict):
    """Update traffic camera live count in Firebase."""
    now_ts = time.time()
    if _is_global_firebase_network_backoff_active(now_ts):
        return
    if _is_firebase_backoff_active("traffic_update", camera_id, now_ts):
        return

    cleaned_vehicle_counts = {}
    for k, v in (vehicle_counts or {}).items():
        try:
            int_v = int(v or 0)
        except Exception:
            continue
        if int_v > 0:
            cleaned_vehicle_counts[str(k)] = {"integerValue": str(int_v)}

    normalized_count = max(0, int(vehicle_count or 0))
    admin_vehicle_counts = {str(k): int(v.get("integerValue", 0)) for k, v in cleaned_vehicle_counts.items()}

    if firebase_admin_initialized and firestore_admin_db is not None:
        try:
            def _write_admin() -> None:
                firestore_admin_db.collection("traffic-cameras").document(str(camera_id)).set({
                    "vehicleCount": normalized_count,
                    "countedVehicles": normalized_count,
                    "vehicleCounts": admin_vehicle_counts,
                    "counted": normalized_count,
                    "detected": normalized_count,
                    "lastUpdated": datetime.now().isoformat(),
                    "cameraSource": "USB_WEBCAM",
                }, merge=True)

            await asyncio.to_thread(_write_admin)
            return
        except Exception as e:
            print(f"Firebase Admin traffic update fallback [{camera_id}]: {type(e).__name__}: {e!r}")

    try:
        url = (
            f"{FIRESTORE_URL}/traffic-cameras/{quote(str(camera_id), safe='')}?key={FIREBASE_CONFIG['apiKey']}"
            "&updateMask.fieldPaths=vehicleCount"
            "&updateMask.fieldPaths=countedVehicles"
            "&updateMask.fieldPaths=vehicleCounts"
            "&updateMask.fieldPaths=counted"
            "&updateMask.fieldPaths=detected"
            "&updateMask.fieldPaths=lastUpdated"
            "&updateMask.fieldPaths=cameraSource"
        )

        payload = {
            "fields": {
                "vehicleCount": {"integerValue": str(normalized_count)},
                "countedVehicles": {"integerValue": str(normalized_count)},
                "vehicleCounts": {"mapValue": {"fields": cleaned_vehicle_counts}},
                "counted": {"integerValue": str(normalized_count)},
                "detected": {"integerValue": str(normalized_count)},
                "lastUpdated": {"stringValue": datetime.now().isoformat()},
                "cameraSource": {"stringValue": "USB_WEBCAM"},
            }
        }

        response = await _firebase_request(
            "PATCH",
            url,
            json_payload=payload,
            timeout_seconds=TRAFFIC_UPDATE_TIMEOUT_SECONDS,
        )
        if response.status_code not in [200, 201]:
            _set_firebase_backoff("traffic_update", camera_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
            print(f"Firebase traffic update error [{camera_id}]: HTTP {response.status_code} {response.text[:160]}")
    except Exception as e:
        _set_firebase_backoff("traffic_update", camera_id, FIREBASE_WRITE_ERROR_BACKOFF_SECONDS, now_ts)
        if _is_network_timeout_error(e):
            _set_global_firebase_network_backoff(FIREBASE_NETWORK_BACKOFF_SECONDS, now_ts)
        print(f"Firebase traffic update error [{camera_id}]: {type(e).__name__}: {e!r}")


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
                print(f"ðŸš— Plate saved ({mode}): {plate_text} @ {location}")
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
        print("ðŸ“ Fetching parking areas...")
        areas = await fetch_parking_areas()
        print(f"ðŸ“ Found {len(areas)} parking areas")
        return {"parking_areas": areas, "count": len(areas)}
    except Exception as e:
        print(f"âŒ Error in get_parking_areas: {e}")
        import traceback
        traceback.print_exc()
        return {"parking_areas": [], "count": 0, "error": str(e)}


@app.get("/api/traffic-cameras")
async def get_traffic_cameras():
    """Get traffic cameras from Firebase"""
    try:
        print("ðŸš¦ Fetching traffic cameras...")
        cameras = await fetch_traffic_cameras()
        print(f"ðŸš¦ Found {len(cameras)} traffic cameras")
        return {"cameras": cameras, "count": len(cameras)}
    except Exception as e:
        print(f"âŒ Error in get_traffic_cameras: {e}")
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


@app.get("/api/booking-health")
async def booking_health(
    target_id: str = Query(None, description="Optional parking area id to filter"),
    camera_id: str = Query(None, description="Optional camera id to filter"),
):
    """Debug booking sync/cache/backoff health for parking cameras."""
    now_ts = time.time()

    all_entries = []
    for cid, info in webcam_manager.camera_info.items():
        if info.get("mode") != "parking":
            continue

        pid = str(info.get("target_id", "") or "")
        if target_id and pid != target_id:
            continue
        if camera_id and cid != camera_id:
            continue

        cache = parking_booking_cache.get(pid, {}) if pid else {}
        cache_fetched_at = float(cache.get("fetched_at", 0.0) or 0.0)
        cache_age = round(now_ts - cache_fetched_at, 2) if cache_fetched_at > 0 else None

        local_backoff_until = float(
            firebase_backoff_until.get(_firebase_backoff_key("booking_fetch", pid), 0.0) or 0.0
        )
        refresh_task = booking_refresh_tasks.get(pid)
        refresh_running = bool(refresh_task and not refresh_task.done())

        entry = {
            "camera_id": cid,
            "parking_id": pid,
            "booking_sync_ready": bool(info.get("booking_sync_ready", False)),
            "booking_sync_booking_count": int(info.get("booking_sync_booking_count", 0) or 0),
            "booking_sync_last_try_age_seconds": (
                round(now_ts - float(info.get("booking_sync_last_try", 0.0) or 0.0), 2)
                if float(info.get("booking_sync_last_try", 0.0) or 0.0) > 0
                else None
            ),
            "lookup_available": bool(parking_booking_lookup_state.get(pid, False)),
            "cache_bookings_count": int(len(cache.get("bookings", []) or [])),
            "cache_age_seconds": cache_age,
            "cache_ttl_seconds": BOOKING_CACHE_TTL_SECONDS,
            "booking_fetch_backoff_active": now_ts < local_backoff_until,
            "booking_fetch_backoff_remaining_seconds": _remaining_seconds(local_backoff_until, now_ts),
            "refresh_task_running": refresh_running,
        }
        all_entries.append(entry)

    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "global_network_backoff_active": _is_global_firebase_network_backoff_active(now_ts),
        "global_network_backoff_remaining_seconds": _remaining_seconds(firebase_network_backoff_until, now_ts),
        "count": len(all_entries),
        "entries": all_entries,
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
    <title>CityFlux Webcam Control</title>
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
            <h1>CityFlux Webcam Control Center</h1>
            <p>USB Webcam AI Detection for Traffic & Parking</p>
            <div style="margin-top: 10px;">
                <span class="status-badge" id="serverStatus">
                    <span class="status-dot offline"></span>
                    Checking...
                </span>
            </div>
        </div>
        
        <div class="tabs">
            <div class="tab active" onclick="switchTab('parking')">Parking Detection</div>
            <div class="tab" onclick="switchTab('traffic')">Traffic Detection</div>
        </div>
        
        <div class="grid">
            <!-- Webcam Devices -->
            <div class="card">
                <h2>USB Webcam Devices</h2>
                <button class="btn btn-secondary" onclick="refreshDevices()">Refresh Devices</button>
                <div class="device-list" id="deviceList">
                    <p style="color: #888;">Click refresh to scan for webcams...</p>
                </div>
            </div>
            
            <!-- Parking Tab -->
            <div class="card tab-content active" id="parking-tab">
                <h2>Parking Detection Setup</h2>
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
                    Start Parking Detection
                </button>
            </div>
            
            <!-- Traffic Tab -->
            <div class="card tab-content" id="traffic-tab">
                <h2>Traffic Detection Setup</h2>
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
                    Start Traffic Detection
                </button>
            </div>
        </div>
        
        <!-- Active Streams -->
        <div class="card">
            <h2>Active Camera Streams</h2>
            <div class="active-streams" id="activeStreams">
                <p style="color: #888;">No active streams. Start a detection above.</p>
            </div>
        </div>
        
        <!-- Live Preview -->
        <div class="card" id="previewCard" style="display: none;">
            <h2>Live Preview</h2>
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
                Stop Stream
            </button>
        </div>
        
        <!-- Log -->
        <div class="card">
            <h2>Activity Log</h2>
            <div id="log"></div>
        </div>
    </div>
    
    <script>
        let ws = null;
        let currentStreamId = null;
        let parkingAreas = [];
        let trafficCameras = [];
        let webcamDevices = [];
        let previewRetryTimer = null;
        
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
                    deviceList.innerHTML = '<p style="color: #ff4444;">No USB webcams detected. Please connect a webcam and refresh.</p>';
                    parkingSelect.innerHTML = '<option value="">No webcams found</option>';
                    trafficSelect.innerHTML = '<option value="">No webcams found</option>';
                    log('No webcams found', 'error');
                    return;
                }
                
                deviceList.innerHTML = webcamDevices.map(d => `
                    <div class="device-item">
                        <span>${d.name}</span>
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
                            <h4>${c.target_name}</h4>
                            <span>Device ${c.device_index} | Started: ${new Date(c.started_at).toLocaleTimeString()}</span>
                        </div>
                        <button class="btn btn-danger" style="width: auto; padding: 8px 15px;" onclick="stopStream('${c.camera_id}')">
                            Stop
                        </button>
                    </div>
                `).join('');
            } catch (e) {
                // Ignore errors during polling
            }
        }

        function setButtonLoading(buttonId, isLoading, loadingText, defaultText) {
            const btn = document.getElementById(buttonId);
            if (!btn) return;
            btn.disabled = isLoading;
            btn.textContent = isLoading ? loadingText : defaultText;
        }

        function triggerFastStreamRefresh() {
            loadActiveStreams();
            setTimeout(loadActiveStreams, 400);
            setTimeout(loadActiveStreams, 1000);
            setTimeout(loadActiveStreams, 1800);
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
            
            setButtonLoading('startParkingBtn', true, 'Starting...', 'Start Parking Detection');
            const optimisticCameraId = `parking_${parkingId}`;
            currentStreamId = optimisticCameraId;
            showPreview(optimisticCameraId);
            triggerFastStreamRefresh();
            log(`Starting parking detection for ${parkingName}...`, 'info');
            
            try {
                const response = await fetch(`/api/start-camera?device_index=${webcamIndex}&mode=parking&target_id=${parkingId}&target_name=${encodeURIComponent(parkingName)}&total_slots=${totalSlots}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    log(`Parking detection started: ${parkingName}`, 'success');
                    currentStreamId = data.camera_id || optimisticCameraId;
                    showPreview(data.camera_id);
                    triggerFastStreamRefresh();
                } else {
                    if (currentStreamId === optimisticCameraId) hidePreview();
                    log('Failed to start parking detection', 'error');
                }
            } catch (e) {
                if (currentStreamId === optimisticCameraId) hidePreview();
                log('Error: ' + e.message, 'error');
            } finally {
                setButtonLoading('startParkingBtn', false, 'Starting...', 'Start Parking Detection');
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
            
            setButtonLoading('startTrafficBtn', true, 'Starting...', 'Start Traffic Detection');
            const optimisticCameraId = `traffic_${cameraId}`;
            currentStreamId = optimisticCameraId;
            showPreview(optimisticCameraId);
            triggerFastStreamRefresh();
            log(`Starting traffic detection for ${cameraName}...`, 'info');
            
            try {
                const response = await fetch(`/api/start-camera?device_index=${webcamIndex}&mode=traffic&target_id=${cameraId}&target_name=${encodeURIComponent(cameraName)}`, {
                    method: 'POST'
                });
                
                const data = await response.json();
                
                if (data.success) {
                    log(`Traffic detection started: ${cameraName}`, 'success');
                    currentStreamId = data.camera_id || optimisticCameraId;
                    showPreview(data.camera_id);
                    triggerFastStreamRefresh();
                } else {
                    if (currentStreamId === optimisticCameraId) hidePreview();
                    log('Failed to start traffic detection', 'error');
                }
            } catch (e) {
                if (currentStreamId === optimisticCameraId) hidePreview();
                log('Error: ' + e.message, 'error');
            } finally {
                setButtonLoading('startTrafficBtn', false, 'Starting...', 'Start Traffic Detection');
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
            const isParking = cameraId.startsWith('parking_');
            const streamUrl = isParking ? `/stream/${cameraId}` : `/traffic-stream/${cameraId}`;
            const img = document.getElementById('previewImg');
            const setFreshSrc = () => {
                const ts = Date.now();
                img.src = `${streamUrl}${streamUrl.includes('?') ? '&' : '?'}t=${ts}`;
            };

            if (previewRetryTimer) {
                clearInterval(previewRetryTimer);
                previewRetryTimer = null;
            }

            img.onload = () => {
                if (previewRetryTimer) {
                    clearInterval(previewRetryTimer);
                    previewRetryTimer = null;
                }
            };

            img.onerror = () => {
                if (previewRetryTimer) return;
                previewRetryTimer = setInterval(() => {
                    if (currentStreamId !== cameraId) {
                        clearInterval(previewRetryTimer);
                        previewRetryTimer = null;
                        return;
                    }
                    setFreshSrc();
                }, 450);
            };

            setFreshSrc();
        }
        
        function hidePreview() {
            if (previewRetryTimer) {
                clearInterval(previewRetryTimer);
                previewRetryTimer = null;
            }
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
                
                // Handle live detection updates from parking and traffic flows.
                if (data.type === 'detection_update' || data.type === 'parking_update' || data.type === 'traffic_update') {
                    // Only apply stats for the currently previewed stream to prevent cross-camera drift.
                    if (currentStreamId && data.camera_id !== currentStreamId && data.target_id !== currentStreamId) {
                        return;
                    }

                    // Update vehicle count with animation
                    const liveVehicleCount =
                        data.counted_vehicles
                        ?? data.countedVehicles
                        ?? data.counted
                        ?? data.vehicle_count
                        ?? data.vehicleCount
                        ?? data.detected
                        ?? 0;
                    const vehicleCountEl = document.getElementById('vehicleCount');
                    vehicleCountEl.textContent = liveVehicleCount;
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
                        log(`VIOLATION: ${data.over_count} vehicles over capacity!`, 'error');
                    }
                }
                
                // Handle violation warnings
                else if (data.type === 'violation_warning') {
                    log(`${data.message} (${data.grace_remaining}s remaining)`, 'error');
                }
                
                // Handle violation captured
                else if (data.type === 'violation_captured') {
                    log(`${data.message}`, 'error');
                }
                
                // Handle violation cleared
                else if (data.type === 'violation_cleared') {
                    log(`${data.message}`, 'success');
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
    
    print(f"ðŸ“Š Webcam dashboard connected. Total: {len(connected_dashboards)}")
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        print("ðŸ“Š Webcam dashboard disconnected")
    finally:
        connected_dashboards.discard(websocket)


# ==================== WEBCAM STREAM PROCESSOR ====================

async def process_webcam_frames():
    """Background task to process webcam frames as compressed periodic snapshots."""
    global detected_plates
    
    while True:
        for camera_id in list(webcam_manager.active_cameras.keys()):
            if not webcam_manager.camera_running.get(camera_id, False):
                continue
            
            try:
                now_ts = time.time()
                info = webcam_manager.camera_info.get(camera_id, {})
                mode = info.get("mode", "parking")
                started_ts = float(info.get("started_ts", now_ts) or now_ts)
                camera_age = max(0.0, now_ts - started_ts)
                snapshot_interval = SNAPSHOT_INTERVAL_SECONDS
                if mode == "traffic" and camera_age <= STARTUP_FAST_WINDOW_SECONDS:
                    snapshot_interval = STARTUP_SNAPSHOT_INTERVAL_SECONDS
                if mode == "parking" and camera_age <= STARTUP_FAST_WINDOW_SECONDS:
                    snapshot_interval = min(snapshot_interval, 0.45)
                if (now_ts - last_processed_at.get(camera_id, 0.0)) < snapshot_interval:
                    continue

                # âš¡ Get latest frame from grabber thread (always fresh)
                frame = webcam_manager.get_latest_frame(camera_id)
                if frame is None:
                    continue

                frame_for_detection = preprocess_for_detection(frame)
                frame_tick = int(frame_tick_by_camera.get(camera_id, 0) or 0) + 1
                frame_tick_by_camera[camera_id] = frame_tick

                target_id = info.get("target_id", "")
                target_name = info.get("target_name", "Unknown")
                total_slots = info.get("total_slots", 20)
                booking_validation_active = False
                unbooked_plates_in_frame: List[dict] = []
                booking_sync_ready = False
                visible_detections: List[dict] = []
                
                # ==================== ANPR ENABLED FOR BOTH MODES ====================
                if ANPR_AVAILABLE and anpr_pipeline:
                    # Use ANPR pipeline for vehicle + plate detection
                    anpr_result = anpr_pipeline.process_frame(frame_for_detection)
                    traffic_fast_mode = mode == "traffic"
                    
                    # Extract vehicle and plate data
                    detections = []
                    new_plates = []
                    vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                    occupied_slots = 0
                    parking_fast_start = mode == "parking" and camera_age <= STARTUP_FAST_WINDOW_SECONDS
                    if mode == "traffic":
                        # Traffic mode: keep fast counting + include plate detection from ANPR results.
                        anpr_detections = []
                        for vehicle in anpr_result['vehicles']:
                            v_type = vehicle.get('type', 'car')
                            anpr_bbox = anpr_bbox_xywh_to_xyxy(vehicle.get('bbox', [0, 0, 0, 0]))
                            plate_data = vehicle.get('plate') or {}
                            raw_plate_text = str(plate_data.get('text', '')).strip()
                            plate_confidence = float(plate_data.get("confidence", 0.0) or 0.0)
                            plate_text = normalize_indian_plate_text(raw_plate_text)

                            det = {
                                "type": v_type,
                                "bbox": anpr_bbox,
                                "confidence": vehicle.get('confidence', 0.0),
                                "source": "anpr",
                                "color": "#00FF00",
                                "slot_size": 1,
                            }
                            if plate_text:
                                det["plate"] = plate_text
                                det["plate_confidence"] = max(plate_confidence, 0.55)
                                det["plate_valid"] = True
                                new_plates.append({
                                    "plate_number": plate_text,
                                    "confidence": det["plate_confidence"],
                                    "valid": True,
                                    "vehicle_type": v_type,
                                    "mode": mode,
                                    "location": target_name,
                                    "timestamp": datetime.now().isoformat()
                                })
                            anpr_detections.append(det)

                        yolo_detections = sanitize_detections_for_count(frame, parking_ai.detect_vehicles(frame_for_detection), mode=mode)
                        for yolo_det in yolo_detections:
                            yolo_det["source"] = "yolo"
                            yolo_det["color"] = "#00FF00"
                            yolo_det["slot_size"] = 1

                        detections = merge_detection_lists(
                            anpr_detections,
                            yolo_detections,
                            iou_threshold=0.35,
                            overlap_min_threshold=0.65,
                        )

                        # Keep best confidence per plate in this cycle.
                        if new_plates:
                            unique_plates: Dict[str, dict] = {}
                            for plate in new_plates:
                                key = plate.get("plate_number", "")
                                if not key:
                                    continue
                                if key not in unique_plates or plate.get("confidence", 0) > unique_plates[key].get("confidence", 0):
                                    unique_plates[key] = plate
                            new_plates = list(unique_plates.values())

                        # Keep traffic plate persistence as before.
                        for plate_info in new_plates:
                            plate_text = plate_info.get("plate_number", "")
                            plate_conf = float(plate_info.get("confidence", 0.0) or 0.0)
                            v_type = plate_info.get("vehicle_type", "car")
                            if plate_text and plate_conf > 0.7 and parking_ai.frame_count % 150 == 0:
                                await save_plate_detection_to_firebase(
                                    camera_id=camera_id,
                                    plate_text=plate_text,
                                    confidence=plate_conf,
                                    vehicle_type=v_type
                                )

                        for det in detections:
                            v_type = str(det.get("type", "car"))
                            if v_type in vehicle_counts:
                                vehicle_counts[v_type] += 1
                    else:
                        for vehicle in anpr_result['vehicles']:
                            v_type = vehicle.get('type', 'car')
                            anpr_bbox = anpr_bbox_xywh_to_xyxy(vehicle.get('bbox', [0, 0, 0, 0]))
                            if mode == "parking" and v_type in {"bus", "truck"}:
                                bx1, by1, bx2, by2 = anpr_bbox
                                box_area = max(1, (bx2 - bx1) * (by2 - by1))
                                frame_area = max(1, frame_for_detection.shape[0] * frame_for_detection.shape[1])
                                if (box_area / frame_area) < 0.22:
                                    v_type = "car"
                            # Parking mode now runs count-only pipeline for better realtime performance.
                            plate_text = ""
                            plate_confidence = 0.0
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
                                "bbox": anpr_bbox,
                                "confidence": vehicle['confidence'],
                                "source": "anpr",
                                "color": "#00FF00" if v_type == "car" else "#FFFF00" if v_type == "motorcycle" else "#FF8800",
                                "emoji": "CAR" if v_type == "car" else "BIKE" if v_type == "motorcycle" else "TRUCK",
                                "slot_size": slot_size
                            }
                            detections.append(det)

                    # Keep traffic path lean for faster counting; parking keeps full fusion flow.
                    if mode == "parking":
                        yolo_angle_detections = parking_ai.detect_vehicles(frame_for_detection)
                        for yolo_det in yolo_angle_detections:
                            yolo_det["source"] = "yolo"
                        detections = merge_detection_lists(
                            detections,
                            yolo_angle_detections,
                            iou_threshold=0.35,
                            overlap_min_threshold=0.65,
                        )

                    # In ANPR parking mode, count exactly what is rendered:
                    # ANPR boxes + only robust YOLO recoveries that don't overlap ANPR.
                    visible_detections = detections
                    if mode == "parking":
                        anpr_detections = [d for d in detections if d.get("source") == "anpr"]
                        anpr_boxes = [d.get("bbox", [0, 0, 0, 0]) for d in anpr_detections]
                        recovered_yolo = []
                        for det in detections:
                            if det.get("source") != "yolo":
                                continue
                            if det.get("confidence", 0.0) < 0.25:
                                continue

                            det_box = det.get("bbox", [0, 0, 0, 0])
                            overlaps_anpr = any(
                                parking_ai._box_iou(det_box, anpr_box) >= 0.20
                                or parking_ai._box_overlap_min_ratio(det_box, anpr_box) >= 0.50
                                for anpr_box in anpr_boxes
                            )
                            if overlaps_anpr:
                                continue
                            recovered_yolo.append(det)

                        visible_detections = anpr_detections + recovered_yolo

                    visible_detections = sanitize_detections_for_count(frame, visible_detections, mode=mode)

                    # Parking mode uses count-only realtime updates. Booking checks and OCR plate loops are disabled.

                    # Recompute counts from visible detections for render/count consistency.
                    vehicle_counts = {"car": 0, "motorcycle": 0, "bicycle": 0, "bus": 0, "truck": 0}
                    occupied_slots = 0
                    for det in visible_detections:
                        v_type = det.get("type", "car")
                        slot_size = det.get("slot_size", 1)
                        occupied_slots += slot_size
                        if v_type in vehicle_counts:
                            vehicle_counts[v_type] += 1
                    
                    # Store detected plates only for traffic path.
                    if mode != "parking":
                        if camera_id not in detected_plates:
                            detected_plates[camera_id] = []
                        detected_plates[camera_id].extend(new_plates)
                        detected_plates[camera_id] = detected_plates[camera_id][-100:]  # Keep last 100
                    
                    # Per-cycle count (no smoothing): dashboard value matches live detections.
                    actual_vehicle_count = len(visible_detections)
                    occupied = min(total_slots, actual_vehicle_count)
                    
                    # ====== VIOLATION CHECK FOR PARKING MODE ======
                    if mode == "parking" and actual_vehicle_count > total_slots:
                        await check_and_handle_violation(
                            camera_id=camera_id,
                            target_id=target_id,
                            target_name=target_name,
                            vehicle_count=actual_vehicle_count,
                            total_slots=total_slots,
                            frame=frame.copy(),
                            detections=visible_detections,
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
                            detections=visible_detections,
                            recent_plates=new_plates
                        )
                    
                    available = max(0, total_slots - occupied)
                    is_violation = actual_vehicle_count > total_slots
                    over_count = max(0, actual_vehicle_count - total_slots)
                    
                    # Get ANPR annotated frame and add parking overlay if in parking mode
                    if mode == "parking":
                        overlay_info = {
                            "mode": mode.upper(),
                            "name": target_name,
                            "total_slots": total_slots,
                            "occupied": occupied,
                            "available": available,
                            "booking_sync_ready": booking_sync_ready,
                            "is_violation": is_violation,
                            "over_count": over_count
                        }
                        processed_frame = parking_ai.draw_overlay(frame, visible_detections, overlay_info)
                        if is_violation:
                            h, w = processed_frame.shape[:2]
                            overlay = processed_frame.copy()
                            cv2.rectangle(overlay, (0, 0), (w, 40), (0, 0, 200), -1)
                            cv2.addWeighted(overlay, 0.8, processed_frame, 0.2, 0, processed_frame)
                            cv2.putText(processed_frame, f"VIOLATION: {over_count} EXTRA VEHICLES", (15, 28),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    else:
                        for det in visible_detections:
                            det["color"] = "#00FF00"
                        processed_frame = render_live_preview_frame(frame, visible_detections, target_name)
                    
                    # Build update data
                    update_data = {
                        "type": "parking_update" if mode == "parking" else "traffic_update",
                        "camera_id": camera_id,
                        "target_id": target_id,
                        "mode": mode,
                        "vehicle_count": actual_vehicle_count,
                        "counted_vehicles": actual_vehicle_count,
                        "counted": actual_vehicle_count,
                        "detected": actual_vehicle_count,
                        "vehicle_counts": vehicle_counts,
                        "occupied": occupied,
                        "available": available,
                        "total_slots": total_slots,
                        "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                        "plates_detected": 0 if mode == "parking" else len(new_plates),
                        "recent_plates": [] if mode == "parking" else new_plates[-5:],  # Last 5 plates
                        "booking_validation_active": False if mode == "parking" else booking_validation_active,
                        "booking_sync_ready": False if mode == "parking" else booking_sync_ready,
                        "booking_sync_booking_count": 0 if mode == "parking" else int(info.get("booking_sync_booking_count", 0) or 0),
                        "unbooked_count": 0 if mode == "parking" else len(unbooked_plates_in_frame),
                        "unbooked_plates": [] if mode == "parking" else unbooked_plates_in_frame[:10],
                        "anpr_active": True,
                        "is_violation": is_violation,
                        "over_count": over_count,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    # Update Firebase for parking (reduced frequency to save resources)
                    if mode == "parking":
                        if _should_send_parking_status_update(target_id, now_ts):
                            _schedule_background_task(
                                update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                            )
                    elif mode == "traffic" and target_id:
                        if _should_send_traffic_status_update(target_id, now_ts):
                            _schedule_background_task(
                                update_traffic_in_firebase(target_id, actual_vehicle_count, vehicle_counts)
                            )
                    
                else:
                    # ==================== FALLBACK: NO ANPR (Original parking detection) ====================
                    detections = parking_ai.detect_vehicles(frame_for_detection)
                    detections = sanitize_detections_for_count(frame, detections, mode=mode)
                    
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
                    
                    occupied = min(total_slots, actual_vehicle_count)
                    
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
                    
                    available = max(0, total_slots - occupied)
                    
                    # Check violation status
                    is_violation = actual_vehicle_count > total_slots
                    over_count = max(0, actual_vehicle_count - total_slots)

                    visible_detections = detections
                    if mode == "parking":
                        overlay_info = {
                            "mode": mode.upper(),
                            "name": target_name,
                            "total_slots": total_slots,
                            "occupied": occupied,
                            "available": available,
                            "booking_sync_ready": False,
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
                            cv2.putText(processed_frame, f"VIOLATION: {over_count} EXTRA VEHICLES", (15, 28),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    else:
                        for det in visible_detections:
                            det["color"] = "#00FF00"
                        processed_frame = render_live_preview_frame(frame, visible_detections, target_name)

                    update_data = {
                        "type": "parking_update" if mode == "parking" else "traffic_update",
                        "camera_id": camera_id,
                        "target_id": target_id,
                        "mode": mode,
                        "vehicle_count": actual_vehicle_count,
                        "counted_vehicles": actual_vehicle_count,
                        "counted": actual_vehicle_count,
                        "detected": actual_vehicle_count,
                        "occupied": occupied,
                        "available": available,
                        "total_slots": total_slots,
                        "occupancy_rate": round((occupied / total_slots) * 100) if total_slots > 0 else 0,
                        "vehicle_counts": vehicle_counts,
                        "plates_detected": 0,
                        "recent_plates": [],
                        "booking_validation_active": False,
                        "booking_sync_ready": False,
                        "booking_sync_booking_count": 0,
                        "unbooked_count": 0,
                        "unbooked_plates": [],
                        "anpr_active": False,
                        "is_violation": is_violation,
                        "over_count": over_count,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    if mode == "parking" and parking_ai.frame_count % 10 == 0:
                        if _should_send_parking_status_update(target_id, now_ts):
                            _schedule_background_task(
                                update_parking_in_firebase(target_id, available, occupied, vehicle_counts)
                            )
                    elif mode == "traffic" and target_id:
                        if _should_send_traffic_status_update(target_id, now_ts):
                            _schedule_background_task(
                                update_traffic_in_firebase(target_id, actual_vehicle_count, vehicle_counts)
                            )
                
                # Encode and store snapshot frame with stronger compression to reduce lag.
                _, buffer = cv2.imencode('.jpg', processed_frame, [
                    cv2.IMWRITE_JPEG_QUALITY, SNAPSHOT_JPEG_QUALITY,
                    cv2.IMWRITE_JPEG_OPTIMIZE, 1
                ])
                frame_bytes = buffer.tobytes()
                processed_frame_uri = frame_to_data_uri(processed_frame)

                update_data["processed_frame"] = processed_frame_uri
                update_data["snapshot_interval_seconds"] = snapshot_interval
                update_data["target_name"] = target_name
                update_data["data"] = update_data.copy()

                # Keep latest detections for smooth preview overlays.
                preview_detections = visible_detections or detections
                latest_detections[target_id] = preview_detections
                latest_detections[camera_id] = preview_detections
                
                # Store for MJPEG streaming 
                if mode == "parking":
                    latest_frames[target_id] = frame_bytes
                    latest_frames[camera_id] = frame_bytes
                    latest_frame_timestamps[target_id] = now_ts
                    latest_frame_timestamps[camera_id] = now_ts
                    _throttled_snapshot_log(
                        camera_id,
                        f"Parking snapshot: {target_name} ({target_id}), Vehicles: {actual_vehicle_count}",
                        now_ts,
                    )
                else:
                    latest_traffic_frames[target_id] = frame_bytes
                    latest_traffic_frames[camera_id] = frame_bytes
                    latest_traffic_frame_timestamps[target_id] = now_ts
                    latest_traffic_frame_timestamps[camera_id] = now_ts
                    _throttled_snapshot_log(
                        camera_id,
                        f"Traffic snapshot: {target_name} ({target_id}), Vehicles: {actual_vehicle_count}",
                        now_ts,
                    )

                last_processed_at[camera_id] = now_ts
                
                # Broadcast to dashboards
                for dashboard in list(connected_dashboards):
                    try:
                        await dashboard.send_json(update_data)
                    except:
                        connected_dashboards.discard(dashboard)
                
            except Exception as e:
                print(f"Frame processing error: {e}")
        
        # Keep scheduler responsive while per-camera detection runs at throttled interval.
        await asyncio.sleep(0.05)


# ==================== MJPEG STREAMS ====================

@app.get("/stream/{camera_id}")
async def video_stream(camera_id: str):
    """Hybrid stream: recent processed snapshot + smooth raw preview frames."""
    print(f"ðŸ“º Stream requested for parking camera: {camera_id}")
    
    async def generate():
        frame_count = 0
        stream_start = time.time()
        mapped_camera_id = camera_id if camera_id in webcam_manager.active_cameras else f"parking_{camera_id}"
        while True:
            frame = None
            live_frame = webcam_manager.get_latest_frame(mapped_camera_id)
            if live_frame is not None:
                overlay_detections = latest_detections.get(camera_id) or latest_detections.get(mapped_camera_id) or []
                live_frame = draw_detection_overlay_for_preview(live_frame, overlay_detections)
                frame = encode_preview_frame(live_frame)
            else:
                frame_ts = latest_frame_timestamps.get(camera_id, 0.0)
                is_fresh_snapshot = (time.time() - frame_ts) <= (SNAPSHOT_INTERVAL_SECONDS * 1.8)
                if camera_id in latest_frames and is_fresh_snapshot:
                    frame = latest_frames[camera_id]

            if frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
                frame_count += 1
                if frame_count == 1:
                    print(f"âœ… Hybrid stream active for parking camera {camera_id}")
            else:
                if frame_count == 0:
                    print(f"â³ Waiting for frames from camera {camera_id}...")
                    frame_count = -1
                if (time.time() - stream_start) > STREAM_WAIT_TIMEOUT_SECONDS:
                    break

            await asyncio.sleep(STREAM_IDLE_SLEEP_SECONDS)
    
    return StreamingResponse(
        generate(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )


@app.get("/traffic-stream/{camera_id}")
async def traffic_video_stream(camera_id: str):
    """Hybrid stream: recent processed snapshot + smooth raw preview frames."""
    print(f"ðŸ“º Stream requested for traffic camera: {camera_id}")
    
    async def generate():
        frame_count = 0
        stream_start = time.time()
        mapped_camera_id = camera_id if camera_id in webcam_manager.active_cameras else f"traffic_{camera_id}"
        while True:
            frame = None
            live_frame = webcam_manager.get_latest_frame(mapped_camera_id)
            if live_frame is not None:
                overlay_detections = latest_detections.get(camera_id) or latest_detections.get(mapped_camera_id) or []
                live_frame = draw_detection_overlay_for_preview(live_frame, overlay_detections)
                frame = encode_preview_frame(live_frame)
            else:
                frame_ts = latest_traffic_frame_timestamps.get(camera_id, 0.0)
                is_fresh_snapshot = (time.time() - frame_ts) <= (SNAPSHOT_INTERVAL_SECONDS * 1.8)
                if camera_id in latest_traffic_frames and is_fresh_snapshot:
                    frame = latest_traffic_frames[camera_id]

            if frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
                frame_count += 1
                if frame_count == 1:
                    print(f"âœ… Hybrid stream active for traffic camera {camera_id}")
            else:
                if frame_count == 0:
                    print(f"â³ Waiting for frames from traffic camera {camera_id}...")
                    frame_count = -1
                if (time.time() - stream_start) > STREAM_WAIT_TIMEOUT_SECONDS:
                    break

            await asyncio.sleep(STREAM_IDLE_SLEEP_SECONDS)
    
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
                        return (
                            f.get("stringValue")
                            or f.get("integerValue")
                            or f.get("doubleValue")
                            or f.get("booleanValue")
                            or f.get("timestampValue")
                        )
                    
                    violation = {
                        "id": doc_id,
                        "type": get_val(fields.get("type")),
                        "parking_id": get_val(fields.get("parking_id")),
                        "parking_name": get_val(fields.get("parking_name")),
                        "plate_number": get_val(fields.get("plate_number")),
                        "violation_reason": get_val(fields.get("violation_reason")),
                        "booking_status": get_val(fields.get("booking_status")),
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
        print("ðŸ§ª TESTING: Saving test violation to Firebase...")
        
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
                "message": "âœ… Test violation saved to Firebase successfully!",
                "collection": "parking-camera-violation"
            }
        else:
            return {
                "success": False,
                "message": "âŒ Failed to save test violation to Firebase"
            }
            
    except Exception as e:
        return {
            "success": False,
            "message": f"âŒ Error: {str(e)}"
        }


# ==================== STARTUP ====================

@app.on_event("startup")
async def startup_event():
    """Start background tasks"""
    asyncio.create_task(process_webcam_frames())
    print("Webcam frame processor started")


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
    
    print("\n" + "=" * 60)
    print("CityFlux USB Webcam Detection Server v2.0")
    print("with ANPR (Automatic Number Plate Recognition)")
    print("=" * 60)
    print(f"Vehicle Detection: {'YOLOv8' if parking_ai.use_yolo else 'OpenCV Fallback'}")
    print(f"ANPR Engine: {'Active (PaddleOCR + EasyOCR)' if (ANPR_AVAILABLE and anpr_pipeline) else 'Disabled'}")
    if not ANPR_AVAILABLE:
        print("Install: pip install paddlepaddle paddleocr")
    print(f"Local IP: {ip}")
    print("=" * 60)
    
    # Enumerate webcams at startup
    print("\nScanning for USB webcams...")
    devices = webcam_manager.enumerate_devices()
    
    print("\nWEBCAM CONTROL PANEL:")
    print(f"   http://{ip}:8001/webcam")
    print("\nANPR API ENDPOINTS:")
    print("   GET /api/detected-plates - Recent plate detections")
    print("   GET /api/anpr-stats      - ANPR statistics")
    print("\nAPI DOCS:")
    print(f"   http://localhost:8001/docs")
    print("\n" + "=" * 60)
    print("Press Ctrl+C to stop the server")
    print("=" * 60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
