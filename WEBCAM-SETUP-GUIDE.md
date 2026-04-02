# 🎥 CityFlux USB Webcam Detection Guide

## Zebion Webcam / CCTV Setup for Traffic & Parking Detection

This guide explains how to use USB webcams (like Zebion) instead of mobile phone cameras for vehicle detection.

---

## 🚀 Quick Start

### Option 1: Using Main Server (Recommended)
```bash
cd python-server
python server.py
```

Then open: **https://localhost:8000/webcam**

### Option 2: Dedicated Webcam Server
```bash
cd python-server
start_webcam_server.bat
```
Or:
```bash
python webcam_server.py
```

Then open: **http://localhost:8001/webcam**

---

## 📷 Prerequisites

1. **Zebion USB Webcam** (or any USB webcam/CCTV connected via USB capture card)
2. **Python 3.8+** installed
3. **Dependencies installed**:
   ```bash
   pip install ultralytics opencv-python fastapi uvicorn httpx numpy
   ```

---

## 🖥️ Webcam Control Panel Features

### Access the Control Panel
- **Main Server**: https://YOUR_IP:8000/webcam
- **Dedicated Server**: http://YOUR_IP:8001/webcam

### Available Functions

1. **🔄 Scan for Webcams**
   - Detects all connected USB camera devices
   - Shows device index and resolution

2. **🅿️ Parking Detection**
   - Select webcam device
   - Select parking area from Firebase
   - Start detection with YOLOv8 AI
   - Real-time occupancy updates

3. **🚦 Traffic Detection**
   - Select webcam device
   - Select traffic camera location
   - Start vehicle counting
   - Live stream with AI overlay

---

## 🔧 How It Works

```
USB Webcam → OpenCV VideoCapture → YOLOv8 Detection → Dashboard
     ↓              ↓                    ↓              ↓
  640x480      Frame Capture      Vehicle Count    Firebase Update
```

### Detection Flow:
1. Server captures frames from USB webcam using OpenCV
2. YOLOv8 AI detects vehicles (cars, bikes, trucks, buses)
3. Overlay is drawn on frame with detection boxes
4. MJPEG stream sent to dashboard
5. Firebase updated with parking status

---

## 📡 API Endpoints

### Webcam Management

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/webcams` | GET | List all USB webcam devices |
| `/api/active-webcams` | GET | List running webcam streams |
| `/api/start-webcam` | POST | Start webcam detection |
| `/api/stop-webcam` | POST | Stop webcam stream |
| `/webcam-stream/{id}` | GET | MJPEG video stream |

### Start Webcam Example
```
POST /api/start-webcam?device_index=0&mode=parking&target_id=parking_123&target_name=Main%20Parking&total_slots=20
```

---

## 🎯 Vehicle Detection

### Supported Vehicle Types:
- 🚗 **Car** (1 parking slot)
- 🏍️ **Motorcycle** (0.5 slots)
- 🚲 **Bicycle** (0.25 slots)
- 🚌 **Bus** (2 slots)
- 🚛 **Truck** (2 slots)

### Detection Confidence:
- YOLOv8 threshold: 0.2 (20%)
- Higher sensitivity for better detection

---

## 🔌 Connecting Zebion/CCTV Camera

### USB Webcam (Direct)
1. Connect webcam via USB
2. Run server
3. Scan for devices
4. Device appears as "USB Camera 0" etc.

### CCTV via USB Capture Card
1. Connect CCTV output to capture card
2. Connect capture card via USB
3. Same process as above

### IP Camera via Virtual Webcam
1. Use OBS Studio or similar
2. Add IP camera as source
3. Start Virtual Camera
4. Virtual cam appears in device list

---

## 🛠️ Troubleshooting

### "No webcams found"
- Check USB connection
- Try different USB port
- Restart the server
- Check Windows Device Manager

### "Camera in use"
- Close other apps using camera (Chrome, Teams, etc.)
- Restart server
- Restart computer if needed

### "Detection not working"
- Ensure yolov8n.pt is in python-server folder
- Check if ultralytics is installed
- Server falls back to OpenCV if YOLOv8 fails

### Low FPS
- Reduce resolution if needed
- Close other applications
- Check CPU usage

---

## 📊 Dashboard Integration

The webcam streams integrate with the existing CityFlux dashboard:

1. **Parking Dashboard** - Shows real-time occupancy from webcam
2. **Traffic Dashboard** - Shows traffic flow from webcam
3. **Firebase** - Auto-updates parking status

---

## 🌐 URLs Summary

| Function | URL |
|----------|-----|
| Webcam Control | https://IP:8000/webcam |
| Mobile Parking Camera | https://IP:8000/camera |
| Mobile Traffic Camera | https://IP:8000/traffic |
| API Documentation | https://IP:8000/docs |
| Dashboard WebSocket | wss://IP:8000/ws/dashboard |

---

## 💡 Tips

1. **Best Position**: Mount webcam high, pointing down at parking/road
2. **Lighting**: Good lighting improves detection accuracy
3. **Resolution**: 640x480 is sufficient for detection
4. **Multiple Cameras**: Use multiple webcams for different areas

---

## 🔒 Security Note

- The server runs on HTTPS for mobile camera support
- Accept self-signed certificate warning in browser
- For production, use proper SSL certificates

---

## 📞 Support

If you face any issues:
1. Check the server console for error messages
2. Check browser console (F12) for JavaScript errors
3. Verify webcam works in other apps (Camera app)
