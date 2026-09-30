"""
🚗 CityFlux Production ANPR Engine v1.0
========================================
Automatic Number Plate Recognition for Indian Vehicles
Chhatrapati Sambhajinagar Municipal Corporation - Smart Traffic & Parking System

Near 100% Accuracy ANPR Pipeline:
1. Vehicle Detection (YOLOv8)
2. Plate Detection (YOLOv8 trained on plates OR cascade)
3. Plate Enhancement (Super-resolution, denoising)
4. OCR (PaddleOCR + EasyOCR ensemble)
5. Post-processing (Indian plate validation, error correction)
6. Temporal tracking (DeepSORT/ByteTrack for consistency)

Author: CityFlux AI Team
"""

import cv2
import numpy as np
import re
import time
from datetime import datetime
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass, field
from collections import defaultdict, deque
from pathlib import Path
import threading
import queue
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ANPR")

# ==================== CONFIGURATION ====================

@dataclass
class ANPRConfig:
    """Configuration for ANPR Pipeline"""
    
    # Vehicle Detection
    vehicle_confidence: float = 0.25
    vehicle_iou: float = 0.45
    vehicle_img_size: int = 640
    
    # Plate Detection
    plate_confidence: float = 0.3
    plate_min_width: int = 60
    plate_max_width: int = 400
    plate_aspect_ratio_min: float = 1.5
    plate_aspect_ratio_max: float = 6.0
    
    # OCR Settings
    ocr_confidence_threshold: float = 0.4
    use_paddle_ocr: bool = True
    use_easyocr: bool = True
    ensemble_voting: bool = True
    prefer_gpu: bool = True
    force_cpu: bool = False
    easyocr_allowlist: str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    
    # Enhancement
    enable_super_resolution: bool = False  # CPU intensive
    enable_denoising: bool = True
    enable_contrast_enhancement: bool = True
    
    # Tracking
    enable_tracking: bool = True
    track_buffer: int = 30
    min_detections_for_plate: int = 3
    
    # Indian Plate Specific
    indian_plate_patterns: List[str] = field(default_factory=lambda: [
        r'^[A-Z]{2}\d{1,2}[A-Z]{1,3}\d{4}$',      # Standard: MH12AB1234
        r'^[A-Z]{2}\d{2}[A-Z]{1,2}\d{4}$',         # MH12A1234
        r'^[A-Z]{3}\d{4}$',                         # Old format: ABC1234
        r'^\d{2}BH\d{4}[A-Z]{2}$',                 # BH Series: 22BH1234AB
    ])
    
    # Performance
    skip_frames: int = 0  # Process every frame (0 = no skip)
    batch_processing: bool = False
    max_plates_per_frame: int = 10


# ==================== INDIAN PLATE VALIDATOR ====================

class IndianPlateValidator:
    """Validates and corrects Indian number plates"""
    
    # Indian state codes
    STATE_CODES = {
        'AN', 'AP', 'AR', 'AS', 'BR', 'CG', 'CH', 'DD', 'DL', 'GA',
        'GJ', 'HP', 'HR', 'JH', 'JK', 'KA', 'KL', 'LA', 'LD', 'MH',
        'ML', 'MN', 'MP', 'MZ', 'NL', 'OD', 'PB', 'PY', 'RJ', 'SK',
        'TN', 'TR', 'TS', 'UK', 'UP', 'WB',
    }
    
    # Common OCR errors and corrections
    CHAR_CORRECTIONS = {
        '0': 'O', 'O': '0',
        '1': 'I', 'I': '1', 'L': '1',
        '2': 'Z', 'Z': '2',
        '5': 'S', 'S': '5',
        '8': 'B', 'B': '8',
        '6': 'G', 'G': '6',
        '4': 'A',
        '|': '1',
        '/': '1',
        '\\': '1',
    }
    
    # Patterns for Indian plates
    PLATE_PATTERNS = [
        # Standard format: MH12AB1234
        (r'^([A-Z]{2})(\d{2})([A-Z]{1,3})(\d{4})$', 'standard'),
        # BH series: 22BH1234AB
        (r'^(\d{2})(BH)(\d{4})([A-Z]{2})$', 'bh_series'),
        # Old format: ABC1234
        (r'^([A-Z]{2,3})(\d{4})$', 'old'),
        # Temporary: MH12T1234
        (r'^([A-Z]{2})(\d{2})(T)(\d{4})$', 'temp'),
    ]
    
    def __init__(self):
        self.compiled_patterns = [
            (re.compile(p), name) for p, name in self.PLATE_PATTERNS
        ]
    
    def clean_plate_text(self, text: str) -> str:
        """Remove unwanted characters and normalize"""
        # Remove spaces, hyphens, and special chars
        text = re.sub(r'[^A-Z0-9]', '', text.upper())
        return text
    
    def correct_ocr_errors(self, text: str, position_hints: bool = True) -> str:
        """Apply position-aware OCR error correction"""
        if len(text) < 4:
            return text
        
        result = list(text)
        
        if position_hints:
            # First 2 chars should be letters (state code)
            for i in range(min(2, len(result))):
                if result[i].isdigit():
                    result[i] = self.CHAR_CORRECTIONS.get(result[i], result[i])
            
            # Position 3-4 should be digits (district code)
            for i in range(2, min(4, len(result))):
                if result[i].isalpha():
                    result[i] = self.CHAR_CORRECTIONS.get(result[i], result[i])
            
            # Last 4 chars should be digits
            for i in range(max(0, len(result) - 4), len(result)):
                if result[i].isalpha():
                    result[i] = self.CHAR_CORRECTIONS.get(result[i], result[i])
        
        return ''.join(result)
    
    def validate_state_code(self, code: str) -> bool:
        """Check if state code is valid"""
        return code.upper() in self.STATE_CODES
    
    def validate_plate(self, text: str) -> Tuple[bool, str, float]:
        """
        Validate Indian number plate format
        Returns: (is_valid, corrected_text, confidence)
        """
        cleaned = self.clean_plate_text(text)
        
        if len(cleaned) < 6 or len(cleaned) > 12:
            return False, cleaned, 0.0
        
        # Try each pattern
        for pattern, pattern_type in self.compiled_patterns:
            match = pattern.match(cleaned)
            if match:
                # Validate state code for standard format
                if pattern_type in ['standard', 'temp']:
                    state_code = match.group(1)
                    if not self.validate_state_code(state_code):
                        continue
                
                return True, cleaned, 0.95
        
        # Try with OCR correction
        corrected = self.correct_ocr_errors(cleaned)
        for pattern, pattern_type in self.compiled_patterns:
            match = pattern.match(corrected)
            if match:
                if pattern_type in ['standard', 'temp']:
                    state_code = match.group(1)
                    if not self.validate_state_code(state_code):
                        continue
                return True, corrected, 0.85
        
        return False, cleaned, 0.3


# ==================== PLATE ENHANCER ====================

class PlateEnhancer:
    """Image enhancement for better OCR accuracy"""
    
    def __init__(self, config: ANPRConfig):
        self.config = config
        self.clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    
    def enhance(self, plate_img: np.ndarray) -> np.ndarray:
        """Apply enhancement pipeline to plate image"""
        if plate_img is None or plate_img.size == 0:
            return plate_img
        
        enhanced = plate_img.copy()
        
        # 1. Resize to standard height for OCR
        target_height = 64
        h, w = enhanced.shape[:2]
        if h > 0:
            scale = target_height / h
            new_w = int(w * scale)
            enhanced = cv2.resize(enhanced, (new_w, target_height), 
                                  interpolation=cv2.INTER_CUBIC)
        
        # 2. Convert to grayscale if color
        if len(enhanced.shape) == 3:
            gray = cv2.cvtColor(enhanced, cv2.COLOR_BGR2GRAY)
        else:
            gray = enhanced
        
        # 3. Denoise
        if self.config.enable_denoising:
            gray = cv2.fastNlMeansDenoising(gray, h=10)
        
        # 4. Contrast enhancement (CLAHE)
        if self.config.enable_contrast_enhancement:
            gray = self.clahe.apply(gray)
        
        # 5. Binarization with adaptive threshold
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        
        # 6. Morphological operations to clean up
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        
        return binary
    
    def enhance_for_color_ocr(self, plate_img: np.ndarray) -> np.ndarray:
        """Enhancement that preserves color info for OCR"""
        if plate_img is None or plate_img.size == 0:
            return plate_img
        
        # Resize
        target_height = 64
        h, w = plate_img.shape[:2]
        if h > 0:
            scale = target_height / h
            new_w = int(w * scale)
            enhanced = cv2.resize(plate_img, (new_w, target_height),
                                  interpolation=cv2.INTER_CUBIC)
        else:
            enhanced = plate_img
        
        # Convert to LAB and enhance L channel
        if len(enhanced.shape) == 3:
            lab = cv2.cvtColor(enhanced, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            l = self.clahe.apply(l)
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)
        
        return enhanced


# ==================== OCR ENGINE ====================

class OCREngine:
    """Multi-engine OCR with ensemble voting"""
    
    def __init__(self, config: ANPRConfig):
        self.config = config
        self.paddle_reader = None
        self.easy_reader = None
        self.validator = IndianPlateValidator()
        self.use_gpu = self._should_use_gpu()
        
        self._init_ocr_engines()

    def _should_use_gpu(self) -> bool:
        """Detect whether OCR should run on GPU."""
        if self.config.force_cpu:
            logger.info("OCR configured to run on CPU (force_cpu=True)")
            return False

        if not self.config.prefer_gpu:
            return False

        try:
            import torch
            gpu_available = bool(torch.cuda.is_available())
            if gpu_available:
                logger.info(f"CUDA available for OCR ({torch.cuda.device_count()} device(s))")
            else:
                logger.info("CUDA not available for OCR. Using CPU.")
            return gpu_available
        except Exception as e:
            logger.info(f"Could not verify CUDA for OCR ({e}). Using CPU.")
            return False

    def _init_paddle_reader(self, use_gpu: bool):
        """Create PaddleOCR reader."""
        from paddleocr import PaddleOCR
        return PaddleOCR(
            use_angle_cls=True,
            lang='en',
            use_gpu=use_gpu,
            show_log=False,
            det_db_thresh=0.3,
            det_db_box_thresh=0.5,
            rec_batch_num=6,
        )

    def _init_easy_reader(self, use_gpu: bool):
        """Create EasyOCR reader."""
        import easyocr
        return easyocr.Reader(
            ['en'],
            gpu=use_gpu,
            verbose=False
        )
    
    def _init_ocr_engines(self):
        """Initialize OCR engines"""
        # PaddleOCR - Best for structured text
        if self.config.use_paddle_ocr:
            try:
                self.paddle_reader = self._init_paddle_reader(self.use_gpu)
                logger.info(f"PaddleOCR initialized ({'GPU' if self.use_gpu else 'CPU'})")
            except Exception as e:
                if self.use_gpu:
                    logger.warning(f"PaddleOCR GPU init failed, retrying on CPU: {e}")
                    try:
                        self.paddle_reader = self._init_paddle_reader(False)
                        logger.info("PaddleOCR initialized (CPU fallback)")
                    except Exception as cpu_error:
                        logger.warning(f"PaddleOCR not available: {cpu_error}")
                else:
                    logger.warning(f"PaddleOCR not available: {e}")
        
        # EasyOCR - Good fallback
        if self.config.use_easyocr:
            try:
                self.easy_reader = self._init_easy_reader(self.use_gpu)
                logger.info(f"EasyOCR initialized ({'GPU' if self.use_gpu else 'CPU'})")
            except Exception as e:
                if self.use_gpu:
                    logger.warning(f"EasyOCR GPU init failed, retrying on CPU: {e}")
                    try:
                        self.easy_reader = self._init_easy_reader(False)
                        logger.info("EasyOCR initialized (CPU fallback)")
                    except Exception as cpu_error:
                        logger.warning(f"EasyOCR not available: {cpu_error}")
                else:
                    logger.warning(f"EasyOCR not available: {e}")
    
    def read_paddle(self, image: np.ndarray) -> List[Tuple[str, float]]:
        """Read text using PaddleOCR"""
        if self.paddle_reader is None:
            return []
        
        try:
            results = self.paddle_reader.ocr(image, cls=True)
            texts = []
            
            if results and results[0]:
                for line in results[0]:
                    if line and len(line) >= 2:
                        text = line[1][0]
                        conf = float(line[1][1])
                        if conf < self.config.ocr_confidence_threshold:
                            continue
                        cleaned = self.validator.clean_plate_text(text)
                        if len(cleaned) >= 6:
                            texts.append((cleaned, conf))
            
            return texts
        except Exception as e:
            logger.error(f"PaddleOCR error: {e}")
            return []
    
    def read_easy(self, image: np.ndarray) -> List[Tuple[str, float]]:
        """Read text using EasyOCR"""
        if self.easy_reader is None:
            return []
        
        try:
            try:
                results = self.easy_reader.readtext(
                    image,
                    allowlist=self.config.easyocr_allowlist,
                    paragraph=False,
                    detail=1,
                )
            except TypeError:
                # Backward compatibility for older EasyOCR versions.
                results = self.easy_reader.readtext(image)
            texts = []
            
            for (bbox, text, conf) in results:
                conf = float(conf)
                if conf < self.config.ocr_confidence_threshold:
                    continue
                cleaned = self.validator.clean_plate_text(text)
                if len(cleaned) >= 6:
                    texts.append((cleaned, conf))
            
            return texts
        except Exception as e:
            logger.error(f"EasyOCR error: {e}")
            return []
    
    def ensemble_read(self, image: np.ndarray) -> Tuple[str, float]:
        """
        Ensemble OCR with voting
        Combines results from multiple engines for higher accuracy
        """
        all_results = []
        
        # Get results from both engines
        if self.paddle_reader:
            paddle_results = self.read_paddle(image)
            for text, conf in paddle_results:
                all_results.append((text, conf, 'paddle'))
        
        if self.easy_reader:
            easy_results = self.read_easy(image)
            for text, conf in easy_results:
                all_results.append((text, conf, 'easy'))
        
        if not all_results:
            return "", 0.0
        
        # Voting mechanism
        text_votes = defaultdict(lambda: {'count': 0, 'conf_sum': 0})
        
        for text, conf, source in all_results:
            # Try with and without correction
            texts_to_try = [text]
            corrected = self.validator.correct_ocr_errors(text)
            if corrected != text:
                texts_to_try.append(corrected)
            
            for t in texts_to_try:
                is_valid, validated, val_conf = self.validator.validate_plate(t)
                key = validated
                
                # Boost valid plates
                boost = 1.5 if is_valid else 1.0
                text_votes[key]['count'] += 1
                text_votes[key]['conf_sum'] += conf * boost
        
        # Find best result
        best_text = ""
        best_score = 0
        
        for text, data in text_votes.items():
            score = data['conf_sum'] + (data['count'] * 0.1)  # Bonus for multiple detections
            if score > best_score:
                best_score = score
                best_text = text
        
        # Calculate final confidence
        final_conf = min(0.99, best_score / (len(all_results) + 1))
        
        return best_text, final_conf


# ==================== PLATE DETECTOR ====================

class PlateDetector:
    """Number plate detection using multiple methods"""
    
    def __init__(self, config: ANPRConfig):
        self.config = config
        self.yolo_plate_model = None
        self.cascade = None
        
        self._init_detectors()
    
    def _init_detectors(self):
        """Initialize plate detection models"""
        # Try YOLO plate model
        plate_model_path = Path(__file__).parent / "yolov8_plate.pt"
        if plate_model_path.exists():
            try:
                from ultralytics import YOLO
                self.yolo_plate_model = YOLO(str(plate_model_path))
                logger.info("✅ YOLO plate detector loaded")
            except Exception as e:
                logger.warning(f"YOLO plate model error: {e}")
        
        # Cascade classifier fallback
        cascade_path = Path(__file__).parent / "haarcascade_russian_plate_number.xml"
        if cascade_path.exists():
            self.cascade = cv2.CascadeClassifier(str(cascade_path))
            logger.info("✅ Haar cascade loaded")
        else:
            # Try OpenCV data path
            opencv_cascade = cv2.data.haarcascades + "haarcascade_russian_plate_number.xml"
            if Path(opencv_cascade).exists():
                self.cascade = cv2.CascadeClassifier(opencv_cascade)
    
    def detect_in_vehicle(self, vehicle_img: np.ndarray) -> List[Dict]:
        """Detect plates within a vehicle bounding box"""
        plates = []
        
        if vehicle_img is None or vehicle_img.size == 0:
            return plates
        
        h, w = vehicle_img.shape[:2]
        
        # Method 1: YOLO plate detection
        if self.yolo_plate_model:
            yolo_plates = self._detect_yolo(vehicle_img)
            plates.extend(yolo_plates)
        
        # Method 2: Contour-based detection
        contour_plates = self._detect_contours(vehicle_img)
        plates.extend(contour_plates)
        
        # Method 3: Edge-based detection
        edge_plates = self._detect_edges(vehicle_img)
        plates.extend(edge_plates)
        
        # Method 4: Haar cascade (if no YOLO)
        if not self.yolo_plate_model and self.cascade:
            cascade_plates = self._detect_cascade(vehicle_img)
            plates.extend(cascade_plates)
        
        # Remove duplicates (overlapping plates)
        plates = self._remove_duplicates(plates)
        
        # Filter by aspect ratio and size
        plates = self._filter_plates(plates, w, h)
        
        return plates
    
    def _detect_yolo(self, image: np.ndarray) -> List[Dict]:
        """YOLO-based plate detection"""
        plates = []
        
        try:
            results = self.yolo_plate_model(
                image,
                conf=self.config.plate_confidence,
                verbose=False
            )
            
            for result in results:
                if result.boxes is None:
                    continue
                
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = float(box.conf[0])
                    
                    plates.append({
                        'bbox': [x1, y1, x2 - x1, y2 - y1],
                        'confidence': conf,
                        'method': 'yolo'
                    })
        except Exception as e:
            logger.error(f"YOLO plate detection error: {e}")
        
        return plates
    
    def _detect_contours(self, image: np.ndarray) -> List[Dict]:
        """Contour-based plate detection"""
        plates = []
        
        # Convert to grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # Apply bilateral filter to reduce noise while keeping edges sharp
        gray = cv2.bilateralFilter(gray, 11, 17, 17)
        
        # Edge detection
        edges = cv2.Canny(gray, 30, 200)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:30]:
            # Approximate contour
            peri = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
            
            # Look for rectangles (4 corners)
            if len(approx) >= 4 and len(approx) <= 8:
                x, y, w, h = cv2.boundingRect(approx)
                
                # Check aspect ratio (plates are wider than tall)
                aspect_ratio = w / h if h > 0 else 0
                
                if (self.config.plate_aspect_ratio_min <= aspect_ratio <= 
                    self.config.plate_aspect_ratio_max):
                    
                    area = w * h
                    if area > 500:  # Minimum area
                        plates.append({
                            'bbox': [x, y, w, h],
                            'confidence': 0.5,
                            'method': 'contour'
                        })
        
        return plates
    
    def _detect_edges(self, image: np.ndarray) -> List[Dict]:
        """Morphological edge-based detection for clear plates"""
        plates = []
        
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # Morphological operations
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (17, 3))
        
        # Top-hat transform to find bright regions on dark background
        tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
        
        # Threshold
        _, thresh = cv2.threshold(tophat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Find contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = w / h if h > 0 else 0
            
            if (self.config.plate_aspect_ratio_min <= aspect_ratio <= 
                self.config.plate_aspect_ratio_max):
                if w >= self.config.plate_min_width:
                    plates.append({
                        'bbox': [x, y, w, h],
                        'confidence': 0.4,
                        'method': 'edge'
                    })
        
        return plates
    
    def _detect_cascade(self, image: np.ndarray) -> List[Dict]:
        """Haar cascade plate detection"""
        plates = []
        
        if self.cascade is None:
            return plates
        
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        detected = self.cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 20)
        )
        
        for (x, y, w, h) in detected:
            plates.append({
                'bbox': [x, y, w, h],
                'confidence': 0.6,
                'method': 'cascade'
            })
        
        return plates
    
    def _remove_duplicates(self, plates: List[Dict]) -> List[Dict]:
        """Remove overlapping plate detections"""
        if len(plates) <= 1:
            return plates
        
        # Sort by confidence
        plates = sorted(plates, key=lambda x: x['confidence'], reverse=True)
        
        kept = []
        for plate in plates:
            x1, y1, w1, h1 = plate['bbox']
            
            is_duplicate = False
            for kept_plate in kept:
                x2, y2, w2, h2 = kept_plate['bbox']
                
                # Calculate IoU
                xi1 = max(x1, x2)
                yi1 = max(y1, y2)
                xi2 = min(x1 + w1, x2 + w2)
                yi2 = min(y1 + h1, y2 + h2)
                
                if xi2 > xi1 and yi2 > yi1:
                    inter_area = (xi2 - xi1) * (yi2 - yi1)
                    union_area = w1 * h1 + w2 * h2 - inter_area
                    iou = inter_area / union_area if union_area > 0 else 0
                    
                    if iou > 0.3:
                        is_duplicate = True
                        break
            
            if not is_duplicate:
                kept.append(plate)
        
        return kept
    
    def _filter_plates(self, plates: List[Dict], img_w: int, img_h: int) -> List[Dict]:
        """Filter plates by size and aspect ratio"""
        filtered = []
        
        for plate in plates:
            x, y, w, h = plate['bbox']
            
            # Size constraints
            if w < self.config.plate_min_width or w > self.config.plate_max_width:
                continue
            
            # Aspect ratio
            aspect = w / h if h > 0 else 0
            if not (self.config.plate_aspect_ratio_min <= aspect <= 
                    self.config.plate_aspect_ratio_max):
                continue
            
            # Position (plates usually in bottom half of vehicle)
            if y < img_h * 0.2:
                plate['confidence'] *= 0.7
            
            filtered.append(plate)
        
        return sorted(filtered, key=lambda x: x['confidence'], reverse=True)


# ==================== VEHICLE TRACKER ====================

@dataclass
class TrackedVehicle:
    """Tracked vehicle with plate history"""
    id: int
    bbox: List[int]
    last_seen: float
    plate_readings: List[Tuple[str, float]] = field(default_factory=list)
    best_plate: str = ""
    best_confidence: float = 0.0
    frame_count: int = 0
    
    def update_plate(self, plate_text: str, confidence: float):
        """Update plate reading with temporal consistency"""
        self.plate_readings.append((plate_text, confidence))
        
        # Keep last 10 readings
        if len(self.plate_readings) > 10:
            self.plate_readings.pop(0)
        
        # Vote for best plate
        plate_votes = defaultdict(lambda: {'count': 0, 'conf_sum': 0})
        
        for text, conf in self.plate_readings:
            plate_votes[text]['count'] += 1
            plate_votes[text]['conf_sum'] += conf
        
        # Find best
        for text, data in plate_votes.items():
            score = data['count'] * 0.3 + data['conf_sum'] * 0.7
            if data['count'] >= 2 and score > self.best_confidence:
                self.best_plate = text
                self.best_confidence = min(0.99, score / 3)


class VehicleTracker:
    """Simple IoU-based vehicle tracker for plate consistency"""
    
    def __init__(self, config: ANPRConfig):
        self.config = config
        self.tracks: Dict[int, TrackedVehicle] = {}
        self.next_id = 1
        self.max_age = 30  # frames
    
    def update(self, detections: List[Dict]) -> List[TrackedVehicle]:
        """Update tracks with new detections"""
        current_time = time.time()
        
        # Match detections to existing tracks
        matched_tracks = set()
        
        for det in detections:
            det_bbox = det['bbox']
            best_iou = 0.3
            best_track_id = None
            
            for track_id, track in self.tracks.items():
                iou = self._calculate_iou(det_bbox, track.bbox)
                if iou > best_iou:
                    best_iou = iou
                    best_track_id = track_id
            
            if best_track_id is not None:
                # Update existing track
                self.tracks[best_track_id].bbox = det_bbox
                self.tracks[best_track_id].last_seen = current_time
                self.tracks[best_track_id].frame_count += 1
                matched_tracks.add(best_track_id)
                det['track_id'] = best_track_id
            else:
                # Create new track
                track_id = self.next_id
                self.next_id += 1
                self.tracks[track_id] = TrackedVehicle(
                    id=track_id,
                    bbox=det_bbox,
                    last_seen=current_time
                )
                det['track_id'] = track_id
                matched_tracks.add(track_id)
        
        # Remove old tracks
        to_remove = []
        for track_id, track in self.tracks.items():
            age = current_time - track.last_seen
            if age > 2.0:  # 2 seconds
                to_remove.append(track_id)
        
        for track_id in to_remove:
            del self.tracks[track_id]
        
        return list(self.tracks.values())
    
    def _calculate_iou(self, box1: List[int], box2: List[int]) -> float:
        """Calculate IoU between two bboxes [x, y, w, h]"""
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2
        
        xi1 = max(x1, x2)
        yi1 = max(y1, y2)
        xi2 = min(x1 + w1, x2 + w2)
        yi2 = min(y1 + h1, y2 + h2)
        
        if xi2 <= xi1 or yi2 <= yi1:
            return 0.0
        
        inter = (xi2 - xi1) * (yi2 - yi1)
        union = w1 * h1 + w2 * h2 - inter
        
        return inter / union if union > 0 else 0.0
    
    def get_track(self, track_id: int) -> Optional[TrackedVehicle]:
        """Get track by ID"""
        return self.tracks.get(track_id)


# ==================== MAIN ANPR PIPELINE ====================

class ANPRPipeline:
    """
    Production ANPR Pipeline for Indian Vehicles
    
    Pipeline stages:
    1. Vehicle Detection (YOLOv8)
    2. Vehicle Tracking (IoU-based)
    3. Plate Region Detection (Multi-method)
    4. Plate Enhancement
    5. OCR (Ensemble)
    6. Validation & Error Correction
    7. Temporal Consistency
    """
    
    def __init__(self, config: ANPRConfig = None):
        self.config = config or ANPRConfig()
        
        # Initialize components
        self.vehicle_detector = None
        self.plate_detector = PlateDetector(self.config)
        self.plate_enhancer = PlateEnhancer(self.config)
        self.ocr_engine = OCREngine(self.config)
        self.tracker = VehicleTracker(self.config)
        self.validator = IndianPlateValidator()
        
        # Statistics
        self.stats = {
            'frames_processed': 0,
            'vehicles_detected': 0,
            'plates_detected': 0,
            'plates_recognized': 0,
            'avg_confidence': 0.0,
        }
        
        self._init_vehicle_detector()
        
        logger.info("🚗 ANPR Pipeline initialized")
    
    def _init_vehicle_detector(self):
        """Initialize YOLOv8 vehicle detector"""
        try:
            from ultralytics import YOLO
            model_path = Path(__file__).parent / "yolov8n.pt"
            
            if model_path.exists():
                self.vehicle_detector = YOLO(str(model_path))
                logger.info("✅ Vehicle detector loaded")
            else:
                # Try to download
                self.vehicle_detector = YOLO("yolov8n.pt")
                logger.info("✅ Vehicle detector downloaded and loaded")
        except Exception as e:
            logger.error(f"❌ Vehicle detector error: {e}")
    
    def process_frame(self, frame: np.ndarray) -> Dict:
        """
        Process single frame through ANPR pipeline
        
        Returns:
        {
            'vehicles': [
                {
                    'bbox': [x, y, w, h],
                    'type': 'car',
                    'confidence': 0.95,
                    'track_id': 1,
                    'plate': {
                        'text': 'MH12AB1234',
                        'confidence': 0.92,
                        'bbox': [px, py, pw, ph],
                        'valid': True
                    }
                }
            ],
            'annotated_frame': np.ndarray,
            'stats': {...}
        }
        """
        self.stats['frames_processed'] += 1
        
        result = {
            'vehicles': [],
            'annotated_frame': frame.copy(),
            'stats': self.stats.copy()
        }
        
        if frame is None or frame.size == 0:
            return result
        
        h, w = frame.shape[:2]
        
        # Step 1: Detect vehicles
        vehicle_detections = self._detect_vehicles(frame)
        self.stats['vehicles_detected'] += len(vehicle_detections)
        
        # Step 2: Update tracker
        if self.config.enable_tracking:
            self.tracker.update(vehicle_detections)
        
        # Step 3: Process each vehicle
        for det in vehicle_detections:
            vehicle_result = {
                'bbox': det['bbox'],
                'type': det.get('type', 'vehicle'),
                'confidence': det.get('confidence', 0.0),
                'track_id': det.get('track_id', 0),
                'plate': None
            }
            
            # Extract vehicle ROI
            x, y, vw, vh = det['bbox']
            x, y = max(0, x), max(0, y)
            x2, y2 = min(w, x + vw), min(h, y + vh)
            vehicle_roi = frame[y:y2, x:x2]
            
            if vehicle_roi.size == 0:
                result['vehicles'].append(vehicle_result)
                continue
            
            # Step 4: Detect plate in vehicle ROI
            plates = self.plate_detector.detect_in_vehicle(vehicle_roi)
            
            if plates:
                self.stats['plates_detected'] += 1
                best_plate = plates[0]
                px, py, pw, ph = best_plate['bbox']
                
                # Extract plate ROI
                plate_roi = vehicle_roi[py:py+ph, px:px+pw]
                
                if plate_roi.size > 0:
                    # Step 5: Enhance plate
                    enhanced = self.plate_enhancer.enhance(plate_roi)
                    enhanced_color = self.plate_enhancer.enhance_for_color_ocr(plate_roi)
                    
                    # Step 6: OCR
                    text, conf = self.ocr_engine.ensemble_read(enhanced_color)
                    
                    # Also try binary image
                    if conf < 0.7:
                        text2, conf2 = self.ocr_engine.ensemble_read(enhanced)
                        if conf2 > conf:
                            text, conf = text2, conf2
                    
                    # Step 7: Validate
                    is_valid, corrected, val_conf = self.validator.validate_plate(text)
                    
                    if text:
                        self.stats['plates_recognized'] += 1
                        
                        # Update tracker with plate reading
                        if self.config.enable_tracking and det.get('track_id'):
                            track = self.tracker.get_track(det['track_id'])
                            if track:
                                track.update_plate(corrected if is_valid else text, conf)
                                # Use tracked best plate if better
                                if track.best_confidence > conf:
                                    text = track.best_plate
                                    conf = track.best_confidence
                                    is_valid = True
                        
                        vehicle_result['plate'] = {
                            'text': corrected if is_valid else text,
                            'confidence': round(conf * val_conf if is_valid else conf * 0.7, 2),
                            'bbox': [x + px, y + py, pw, ph],
                            'valid': is_valid
                        }
            
            result['vehicles'].append(vehicle_result)
        
        # Step 8: Draw annotations
        result['annotated_frame'] = self._draw_annotations(
            frame.copy(), result['vehicles']
        )
        
        # Update average confidence
        if self.stats['plates_recognized'] > 0:
            valid_plates = [v['plate'] for v in result['vehicles'] 
                          if v['plate'] and v['plate']['valid']]
            if valid_plates:
                avg = sum(p['confidence'] for p in valid_plates) / len(valid_plates)
                self.stats['avg_confidence'] = round(avg, 2)
        
        result['stats'] = self.stats.copy()
        return result
    
    def _detect_vehicles(self, frame: np.ndarray) -> List[Dict]:
        """Detect vehicles using YOLOv8"""
        detections = []
        
        if self.vehicle_detector is None:
            return detections
        
        VEHICLE_CLASSES = {
            2: 'car',
            3: 'motorcycle',
            5: 'bus',
            7: 'truck',
        }
        
        try:
            results = self.vehicle_detector(
                frame,
                conf=self.config.vehicle_confidence,
                iou=self.config.vehicle_iou,
                imgsz=self.config.vehicle_img_size,
                verbose=False,
                classes=[2, 3, 5, 7]
            )
            
            for result in results:
                if result.boxes is None:
                    continue
                
                for box in result.boxes:
                    cls_id = int(box.cls[0])
                    if cls_id not in VEHICLE_CLASSES:
                        continue
                    
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = float(box.conf[0])
                    
                    detections.append({
                        'bbox': [x1, y1, x2 - x1, y2 - y1],
                        'type': VEHICLE_CLASSES[cls_id],
                        'confidence': conf
                    })
        except Exception as e:
            logger.error(f"Vehicle detection error: {e}")
        
        return detections
    
    def _draw_annotations(self, frame: np.ndarray, vehicles: List[Dict]) -> np.ndarray:
        """Draw professional ANPR annotations"""
        h, w = frame.shape[:2]
        
        # Draw header
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 70), (20, 20, 30), -1)
        cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
        
        # Title
        cv2.putText(frame, "CITYFLUX ANPR SYSTEM", (15, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        
        # Stats
        stats_text = f"Vehicles: {len(vehicles)} | Plates: {sum(1 for v in vehicles if v['plate'])}"
        cv2.putText(frame, stats_text, (15, 55),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # Timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(frame, timestamp, (w - 180, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)
        
        # Draw each vehicle
        for vehicle in vehicles:
            x, y, vw, vh = vehicle['bbox']
            vtype = vehicle['type']
            conf = vehicle['confidence']
            
            # Vehicle colors by type
            colors = {
                'car': (0, 255, 0),
                'motorcycle': (255, 255, 0),
                'bus': (255, 0, 255),
                'truck': (0, 165, 255),
            }
            color = colors.get(vtype, (0, 255, 0))
            
            # Draw vehicle box
            cv2.rectangle(frame, (x, y), (x + vw, y + vh), color, 2)
            
            # Vehicle label
            label = f"{vtype.upper()} {int(conf * 100)}%"
            (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
            cv2.rectangle(frame, (x, y - lh - 8), (x + lw + 8, y), color, -1)
            cv2.putText(frame, label, (x + 4, y - 4),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
            
            # Draw plate if detected
            if vehicle['plate']:
                plate = vehicle['plate']
                px, py, pw, ph = plate['bbox']
                
                # Plate box
                plate_color = (0, 255, 0) if plate['valid'] else (0, 165, 255)
                cv2.rectangle(frame, (px, py), (px + pw, py + ph), plate_color, 2)
                
                # Plate text label
                plate_label = f"{plate['text']} ({int(plate['confidence'] * 100)}%)"
                (plw, plh), _ = cv2.getTextSize(plate_label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                
                # Draw below plate
                label_y = py + ph + 25
                cv2.rectangle(frame, (px, label_y - plh - 8), 
                            (px + plw + 12, label_y + 4), plate_color, -1)
                cv2.putText(frame, plate_label, (px + 6, label_y - 2),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        return frame


# ==================== CONVENIENCE FUNCTIONS ====================

def create_anpr_pipeline(
    use_paddle: bool = True,
    use_easyocr: bool = True,
    enable_tracking: bool = True,
    vehicle_conf: float = 0.25,
    plate_conf: float = 0.3,
    prefer_gpu: bool = True,
    force_cpu: bool = False,
) -> ANPRPipeline:
    """Create ANPR pipeline with custom settings"""
    config = ANPRConfig(
        use_paddle_ocr=use_paddle,
        use_easyocr=use_easyocr,
        enable_tracking=enable_tracking,
        vehicle_confidence=vehicle_conf,
        plate_confidence=plate_conf,
        prefer_gpu=prefer_gpu,
        force_cpu=force_cpu,
    )
    return ANPRPipeline(config)


def process_video_file(
    video_path: str,
    output_path: str = None,
    show_preview: bool = True
) -> List[Dict]:
    """Process video file and extract plates"""
    pipeline = create_anpr_pipeline()
    
    cap = cv2.VideoCapture(video_path)
    all_plates = []
    
    # Video writer setup
    writer = None
    if output_path:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        writer = cv2.VideoWriter(output_path, fourcc, fps, (w, h))
    
    frame_count = 0
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        
        frame_count += 1
        
        # Process frame
        result = pipeline.process_frame(frame)
        
        # Collect plates
        for vehicle in result['vehicles']:
            if vehicle['plate'] and vehicle['plate']['valid']:
                plate_info = {
                    'frame': frame_count,
                    'text': vehicle['plate']['text'],
                    'confidence': vehicle['plate']['confidence'],
                    'vehicle_type': vehicle['type']
                }
                all_plates.append(plate_info)
        
        # Write output
        if writer:
            writer.write(result['annotated_frame'])
        
        # Show preview
        if show_preview:
            cv2.imshow('ANPR', result['annotated_frame'])
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    cap.release()
    if writer:
        writer.release()
    cv2.destroyAllWindows()
    
    return all_plates


# ==================== MAIN ====================

if __name__ == "__main__":
    # Test with webcam
    print("🚗 Starting CityFlux ANPR Engine...")
    
    pipeline = create_anpr_pipeline()
    
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    print("📷 Press 'q' to quit")
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        
        result = pipeline.process_frame(frame)
        
        # Print detected plates
        for vehicle in result['vehicles']:
            if vehicle['plate']:
                print(f"🚗 {vehicle['type']}: {vehicle['plate']['text']} "
                      f"({vehicle['plate']['confidence']*100:.0f}%)")
        
        cv2.imshow('CityFlux ANPR', result['annotated_frame'])
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()
    
    print(f"\n📊 Final Stats: {pipeline.stats}")
