"""
Quick Test Script for Webcam Integration
Run this to verify the changes are correct
"""

import sys

print("🧪 Testing USB Webcam Integration...")
print("-" * 60)

# Test 1: Check imports
try:
    import cv2
    print("✅ OpenCV imported successfully")
except:
    print("❌ OpenCV not installed: pip install opencv-python")
    sys.exit(1)

try:
    from fastapi import FastAPI
    print("✅ FastAPI imported successfully")
except:
    print("❌ FastAPI not installed: pip install fastapi uvicorn")
    sys.exit(1)

try:
    from ultralytics import YOLO
    print("✅ YOLOv8 imported successfully")
except:
    print("⚠️ YOLOv8 not installed (will use OpenCV fallback): pip install ultralytics")

# Test 2: Check for webcams
print("\n📷 Scanning for USB webcams...")
found_cameras = []

for i in range(6):
    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
    if cap.isOpened():
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        found_cameras.append(f"Camera {i}: {width}x{height}")
        cap.release()
    else:
        cap.release()

if found_cameras:
    print(f"✅ Found {len(found_cameras)} webcam(s):")
    for cam in found_cameras:
        print(f"   - {cam}")
else:
    print("❌ No USB webcams detected")
    print("   Please connect a webcam and try again")

# Test 3: Check if YOLOv8 model exists
import os
from pathlib import Path

model_path = Path(__file__).parent / "yolov8n.pt"
if model_path.exists():
    print(f"\n✅ YOLOv8 model found: {model_path}")
else:
    print(f"\n⚠️ YOLOv8 model not found at: {model_path}")
    print("   Will download automatically on first run")

# Test 4: Check if SSL certificates exist
cert_path = Path(__file__).parent / "cert.pem"
key_path = Path(__file__).parent / "key.pem"

if cert_path.exists() and key_path.exists():
    print("\n✅ SSL certificates found (HTTPS enabled)")
else:
    print("\n⚠️ SSL certificates not found")
    print("   Will be generated automatically")

print("\n" + "=" * 60)
print("🚀 Ready to run server!")
print("=" * 60)
print("\nRun command:")
print("   python server.py")
print("\nThen open:")
print("   https://localhost:8000/webcam")
print("=" * 60)
