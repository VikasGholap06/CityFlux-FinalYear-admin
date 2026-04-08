# 🎥 Live Webcam Streaming - Quick Start Guide

## Overview

The CityFlux system uses two separate servers:
- **Main API Server (port 8000)**: `main.py` - handles Firebase, parking data, etc.
- **Webcam Server (port 8001)**: `webcam_server.py` - handles live video, ANPR, detection

## Quick Start

### Step 1: Start the Webcam Server
```bash
cd python-server
python webcam_server.py
```

### Step 2: Start the Next.js Frontend
```bash
npm run dev
```

### Step 3: Open the Webcam Control Panel
Visit: **http://localhost:8001/webcam**

This page allows you to:
- Select your webcam
- Choose parking or traffic mode
- Start/stop streaming

### Step 4: View Live Streams on Dashboard
- **Parking Cameras**: Go to Parking → Camera Monitor
- **Traffic Cameras**: Go to Traffic → Traffic Cameras

## How It Works

```
┌─────────────────┐    MJPEG      ┌──────────────────┐
│   Your Webcam   │───────────────│  Webcam Server   │
│   (Browser)     │    Stream     │  (Port 8001)     │
└─────────────────┘               └────────┬─────────┘
                                           │
       ┌───────────────────────────────────┤
       │                                   │
       ▼                                   ▼
┌──────────────────┐              ┌──────────────────┐
│  MJPEG Stream    │              │   WebSocket      │
│  /stream/{id}    │              │  /ws/webcam-     │
│  /traffic-       │              │    dashboard     │
│    stream/{id}   │              │                  │
└────────┬─────────┘              └────────┬─────────┘
         │                                 │
         ▼                                 ▼
┌─────────────────────────────────────────────────────┐
│               Next.js Dashboard                      │
│   - CameraMonitor.js (parking cameras)              │
│   - TrafficCameraMonitor.js (traffic cameras)       │
└─────────────────────────────────────────────────────┘
```

## Server URLs

| Component | URL |
|-----------|-----|
| Webcam Control Panel | http://localhost:8001/webcam |
| Parking Stream | http://localhost:8001/stream/{parking_id} |
| Traffic Stream | http://localhost:8001/traffic-stream/{camera_id} |
| WebSocket | ws://localhost:8001/ws/webcam-dashboard |
| Server Status | http://localhost:8001/api/status |
| Detected Plates | http://localhost:8001/api/detected-plates |

## Environment Variables

The frontend uses these environment variables (set in `.env.local`):

```env
# Main FastAPI server
NEXT_PUBLIC_CAMERA_SERVER=http://localhost:8000

# Webcam/ANPR server
NEXT_PUBLIC_WEBCAM_SERVER=http://localhost:8001
```

## Troubleshooting

### "Stream unavailable" or blank video
1. Check webcam server is running: `python webcam_server.py`
2. Check browser console for errors
3. Verify webcam is connected via http://localhost:8001/webcam

### WebSocket disconnected
1. The server automatically reconnects every 3 seconds
2. Check server logs for errors
3. Make sure no firewall is blocking port 8001

### ANPR not detecting plates
1. Ensure proper lighting
2. Plates should be clearly visible
3. Check server logs for OCR errors
4. Try installing PaddleOCR: `pip install paddlepaddle paddleocr`

### Cross-Origin (CORS) errors
The webcam_server.py has CORS enabled for all origins. If you still have issues:
1. Make sure you're using http:// not https:// for localhost
2. Check if your browser is blocking mixed content

## Testing the Stream

1. Open two browser tabs:
   - Tab 1: http://localhost:8001/webcam (webcam source)
   - Tab 2: http://localhost:3000 (Next.js dashboard)

2. In Tab 1:
   - Select your webcam
   - Choose a parking area or "traffic" mode
   - Click "Start"

3. In Tab 2:
   - Navigate to Parking → Camera Monitor (or Traffic → Traffic Cameras)
   - You should see the live video stream!

## ANPR Features

When ANPR is active, you'll see:
- Vehicle bounding boxes (blue)
- Number plate bounding boxes (yellow)
- Extracted plate text with confidence
- Recent plates displayed in the UI

The system uses ensemble OCR (EasyOCR + PaddleOCR) for maximum accuracy on Indian plates.
