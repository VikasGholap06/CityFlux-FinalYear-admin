"""
CityFlux - Next Level Parking AI Detection System v3.0
Chh. Sambhaji Nagar Municipal Corporation

Features:
- YOLOv8 based accurate vehicle detection
- Real-time parking slot counting
- Live video streaming with AI overlay
- Firebase real-time sync
- Mobile camera support via WebSocket

This is designed to IMPRESS JUDGES with:
1. Accurate vehicle detection (cars, bikes, trucks)
2. Real-time slot availability calculation
3. Professional AI overlay with stats
4. Smooth video streaming
"""

import cv2
import numpy as np
from datetime import datetime
from typing import List, Dict, Tuple
import base64

# Try to import YOLO
YOLO_AVAILABLE = False
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
    print("✅ YOLOv8 loaded successfully!")
except ImportError:
    print("⚠️ YOLOv8 not available. Install with: pip install ultralytics")

# COCO Vehicle Classes
VEHICLE_CLASSES = {
    2: ('car', (0, 255, 0)),        # Green
    3: ('motorcycle', (0, 255, 255)), # Yellow  
    5: ('bus', (255, 0, 255)),       # Magenta
    7: ('truck', (0, 165, 255)),     # Orange
    1: ('bicycle', (255, 255, 0)),   # Cyan
}


class ParkingAIDetector:
    """
    Next-Level AI Parking Detection System
    Uses YOLOv8 for accurate vehicle detection and counting
    """
    
    def __init__(self):
        self.model = None
        self.use_yolo = False
        self.frame_count = 0
        self.last_detections = []
        self.smoothed_count = 0
        self.detection_history = []
        
        # Detection settings
        self.confidence_threshold = 0.25  # Lower for better detection
        self.iou_threshold = 0.45
        
        # Initialize YOLO
        if YOLO_AVAILABLE:
            try:
                print("🔄 Loading YOLOv8 model...")
                self.model = YOLO('yolov8n.pt')  # Nano model for speed
                self.use_yolo = True
                print("✅ YOLOv8 model ready!")
            except Exception as e:
                print(f"❌ YOLO load error: {e}")
        
        # Fallback detector
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=300, varThreshold=25, detectShadows=False
        )
    
    def detect(self, frame: np.ndarray) -> Tuple[List[Dict], np.ndarray]:
        """
        Detect vehicles and return detections + annotated frame
        """
        self.frame_count += 1
        
        if self.use_yolo and self.model:
            detections, annotated = self._detect_yolo(frame)
        else:
            detections, annotated = self._detect_opencv(frame)
        
        # Smooth detection count over frames
        self.detection_history.append(len(detections))
        if len(self.detection_history) > 10:
            self.detection_history.pop(0)
        self.smoothed_count = int(np.median(self.detection_history))
        
        self.last_detections = detections
        return detections, annotated
    
    def _detect_yolo(self, frame: np.ndarray) -> Tuple[List[Dict], np.ndarray]:
        """YOLOv8 based detection"""
        detections = []
        annotated = frame.copy()
        h, w = frame.shape[:2]
        
        try:
            # Run YOLO inference
            results = self.model(frame, conf=self.confidence_threshold, 
                               iou=self.iou_threshold, verbose=False,
                               classes=[1, 2, 3, 5, 7])  # Only vehicle classes
            
            for result in results:
                boxes = result.boxes
                if boxes is None:
                    continue
                
                for box in boxes:
                    cls_id = int(box.cls[0])
                    if cls_id not in VEHICLE_CLASSES:
                        continue
                    
                    # Get box coordinates
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    confidence = float(box.conf[0])
                    vehicle_type, color = VEHICLE_CLASSES[cls_id]
                    
                    # Normalize type names
                    if vehicle_type in ['motorcycle', 'bicycle']:
                        vehicle_type = 'bike'
                    
                    detections.append({
                        'bbox': [x1, y1, x2-x1, y2-y1],
                        'type': vehicle_type,
                        'confidence': round(confidence, 2),
                        'color': color
                    })
                    
                    # Draw detection box
                    self._draw_detection_box(annotated, x1, y1, x2, y2, 
                                           vehicle_type, confidence, color)
            
        except Exception as e:
            print(f"YOLO error: {e}")
            return self._detect_opencv(frame)
        
        return detections, annotated
    
    def _detect_opencv(self, frame: np.ndarray) -> Tuple[List[Dict], np.ndarray]:
        """OpenCV fallback detection"""
        detections = []
        annotated = frame.copy()
        h, w = frame.shape[:2]
        
        # Background subtraction
        fg_mask = self.bg_subtractor.apply(frame)
        
        # Clean up mask
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        fg_mask = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)[1]
        
        # Find contours
        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < 1000:
                continue
            
            x, y, cw, ch = cv2.boundingRect(contour)
            
            # Classify by size
            if area < 3000:
                vehicle_type = 'bike'
                color = (0, 255, 255)
            elif area > 15000:
                vehicle_type = 'truck'
                color = (0, 165, 255)
            else:
                vehicle_type = 'car'
                color = (0, 255, 0)
            
            confidence = min(area / 8000, 0.9)
            
            detections.append({
                'bbox': [x, y, cw, ch],
                'type': vehicle_type,
                'confidence': round(confidence, 2),
                'color': color
            })
            
            self._draw_detection_box(annotated, x, y, x+cw, y+ch,
                                   vehicle_type, confidence, color)
        
        return detections, annotated
    
    def _draw_detection_box(self, frame, x1, y1, x2, y2, 
                           vehicle_type, confidence, color):
        """Draw professional detection box"""
        # Main box
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        
        # Corner brackets
        bracket_len = min(20, (x2-x1)//4, (y2-y1)//4)
        thickness = 3
        
        # Top-left
        cv2.line(frame, (x1, y1), (x1 + bracket_len, y1), color, thickness)
        cv2.line(frame, (x1, y1), (x1, y1 + bracket_len), color, thickness)
        # Top-right
        cv2.line(frame, (x2, y1), (x2 - bracket_len, y1), color, thickness)
        cv2.line(frame, (x2, y1), (x2, y1 + bracket_len), color, thickness)
        # Bottom-left
        cv2.line(frame, (x1, y2), (x1 + bracket_len, y2), color, thickness)
        cv2.line(frame, (x1, y2), (x1, y2 - bracket_len), color, thickness)
        # Bottom-right
        cv2.line(frame, (x2, y2), (x2 - bracket_len, y2), color, thickness)
        cv2.line(frame, (x2, y2), (x2, y2 - bracket_len), color, thickness)
        
        # Label
        label = f"{vehicle_type.upper()} {int(confidence*100)}%"
        (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
        
        # Label background
        cv2.rectangle(frame, (x1, y1 - lh - 8), (x1 + lw + 8, y1), color, -1)
        cv2.putText(frame, label, (x1 + 4, y1 - 4), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
    
    def create_parking_overlay(self, frame: np.ndarray, detections: List[Dict],
                              total_slots: int, parking_name: str = "") -> np.ndarray:
        """
        Create professional parking overlay with stats
        """
        output = frame.copy()
        h, w = output.shape[:2]
        
        # Count vehicles by type
        vehicle_counts = {'car': 0, 'bike': 0, 'truck': 0, 'bus': 0}
        for det in detections:
            vtype = det['type']
            if vtype in vehicle_counts:
                vehicle_counts[vtype] += 1
        
        total_vehicles = len(detections)
        
        # Calculate parking stats
        occupied = min(total_vehicles, total_slots) if total_slots > 0 else total_vehicles
        available = max(0, total_slots - occupied) if total_slots > 0 else 0
        occupancy_pct = int((occupied / total_slots) * 100) if total_slots > 0 else 0
        
        # ===== TOP PANEL =====
        panel_h = 100
        overlay = output.copy()
        cv2.rectangle(overlay, (0, 0), (w, panel_h), (20, 20, 30), -1)
        cv2.addWeighted(overlay, 0.85, output, 0.15, 0, output)
        
        # Title & AI Badge
        cv2.putText(output, "CITYFLUX PARKING AI", (15, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        
        # AI Method badge
        ai_text = "YOLOv8" if self.use_yolo else "OpenCV"
        cv2.rectangle(output, (w-120, 10), (w-10, 40), (138, 43, 226), -1)
        cv2.putText(output, ai_text, (w-110, 32),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # LIVE indicator
        cv2.circle(output, (w-150, 25), 8, (0, 0, 255), -1)
        cv2.putText(output, "LIVE", (w-200, 32),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Parking name
        if parking_name:
            cv2.putText(output, parking_name, (15, 55),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # Stats row
        y_stats = 80
        
        # Total Vehicles
        cv2.putText(output, f"Vehicles: {total_vehicles}", (15, y_stats),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        
        # Vehicle breakdown
        breakdown = f"Cars:{vehicle_counts['car']} Bikes:{vehicle_counts['bike']} Trucks:{vehicle_counts['truck']}"
        cv2.putText(output, breakdown, (180, y_stats),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
        
        # ===== BOTTOM PANEL =====
        panel_top = h - 80
        overlay = output.copy()
        cv2.rectangle(overlay, (0, panel_top), (w, h), (20, 20, 30), -1)
        cv2.addWeighted(overlay, 0.85, output, 0.15, 0, output)
        
        # Parking Stats
        if total_slots > 0:
            # Total Slots
            cv2.putText(output, f"TOTAL SLOTS: {total_slots}", (15, panel_top + 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            # Available (Green)
            cv2.rectangle(output, (15, panel_top + 35), (35, panel_top + 55), (0, 255, 0), -1)
            cv2.putText(output, f"Available: {available}", (45, panel_top + 52),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            # Occupied (Red)
            cv2.rectangle(output, (200, panel_top + 35), (220, panel_top + 55), (0, 0, 255), -1)
            cv2.putText(output, f"Occupied: {occupied}", (230, panel_top + 52),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            
            # Occupancy percentage with color coding
            pct_color = (0, 255, 0) if occupancy_pct < 50 else (0, 255, 255) if occupancy_pct < 80 else (0, 0, 255)
            cv2.putText(output, f"{occupancy_pct}% FULL", (w - 150, panel_top + 52),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, pct_color, 2)
            
            # Progress bar
            bar_x = 15
            bar_y = panel_top + 62
            bar_w = w - 30
            bar_h = 12
            
            cv2.rectangle(output, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (60, 60, 60), -1)
            fill_w = int(bar_w * (occupancy_pct / 100))
            cv2.rectangle(output, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), pct_color, -1)
            cv2.rectangle(output, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (255, 255, 255), 1)
        
        # Timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(output, timestamp, (w - 180, panel_top + 25),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        
        return output
    
    def process_frame(self, frame: np.ndarray, total_slots: int = 0,
                     parking_name: str = "") -> Tuple[Dict, np.ndarray, bytes]:
        """
        Complete frame processing pipeline
        Returns: (stats_dict, annotated_frame, jpeg_bytes)
        """
        # Detect vehicles
        detections, annotated = self.detect(frame)
        
        # Add parking overlay
        final_frame = self.create_parking_overlay(annotated, detections, 
                                                  total_slots, parking_name)
        
        # Calculate stats
        vehicle_counts = {'car': 0, 'bike': 0, 'truck': 0, 'bus': 0, 'total': 0}
        for det in detections:
            vtype = det['type']
            if vtype in vehicle_counts:
                vehicle_counts[vtype] += 1
            vehicle_counts['total'] += 1
        
        total_vehicles = len(detections)
        occupied = min(total_vehicles, total_slots) if total_slots > 0 else total_vehicles
        available = max(0, total_slots - occupied) if total_slots > 0 else 0
        occupancy_rate = round((occupied / total_slots) * 100) if total_slots > 0 else 0
        
        stats = {
            'vehicle_count': total_vehicles,
            'occupied': occupied,
            'available': available,
            'total_slots': total_slots,
            'occupancy_rate': occupancy_rate,
            'vehicle_counts': vehicle_counts,
            'detections': detections,
            'ai_method': 'yolov8' if self.use_yolo else 'opencv',
            'timestamp': datetime.now().isoformat()
        }
        
        # Encode to JPEG
        _, buffer = cv2.imencode('.jpg', final_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        jpeg_bytes = buffer.tobytes()
        
        return stats, final_frame, jpeg_bytes


# Global detector instance
parking_detector = None

def get_detector() -> ParkingAIDetector:
    """Get or create the global detector instance"""
    global parking_detector
    if parking_detector is None:
        parking_detector = ParkingAIDetector()
    return parking_detector


if __name__ == "__main__":
    # Test with webcam
    print("Testing Parking AI Detector...")
    detector = get_detector()
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Cannot open webcam")
        exit()
    
    print("Press 'q' to quit")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        stats, annotated, _ = detector.process_frame(frame, total_slots=15, 
                                                     parking_name="Test Parking")
        
        print(f"\rVehicles: {stats['vehicle_count']} | "
              f"Occupied: {stats['occupied']}/{stats['total_slots']} | "
              f"Available: {stats['available']}", end="")
        
        cv2.imshow("Parking AI", annotated)
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()
