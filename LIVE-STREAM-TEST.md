# Live Stream Testing Guide

## How the Stream System Works

```
Webcam → webcam_server.py → Processing → Frame Storage → MJPEG Stream → Dashboard
```

### Step-by-Step Process:

1. **Start webcam via control panel** (http://localhost:8001/webcam)
   - Select webcam device
   - Select parking area (e.g., "MG Road Parking")
   - Click "Start Parking Mode"

2. **Server processes frames**:
   - Detects vehicles using YOLO + ANPR
   - Stores frames in `latest_frames[parking_id]`
   - Broadcasts WebSocket updates

3. **Dashboard receives updates**:
   - WebSocket sets `cameraConnected: true`
   - Displays MJPEG stream at `/stream/{parking_id}`
   - Shows live vehicle count

## Testing Steps

### 1. Start the Server
```bash
cd python-server
python webcam_server.py
```

You should see:
```
🎥 CityFlux Webcam Detection Server
✅ ANPR Engine loaded successfully!
✅ ANPR Pipeline initialized for traffic mode
INFO:     Uvicorn running on http://0.0.0.0:8001
```

### 2. Open Webcam Control Panel
```
http://localhost:8001/webcam
```

### 3. Start a Camera

**For Parking Mode:**
1. Click "Refresh Devices" to find your webcam
2. Select your webcam from the dropdown
3. Select a parking area (e.g., "MG Road Parking")
4. Click "Start Parking Mode"

**Watch the terminal output:**
```
✅ Camera parking_abc123 started (Device 0, Mode: parking)
🔥 Fetching from: https://firestore.googleapis.com/...
📹 Parking stream active: MG Road Parking (abc123), Vehicles: 5
📹 Parking stream active: MG Road Parking (abc123), Vehicles: 5
```

### 4. Check Dashboard
```
http://localhost:3000
```

Go to **Parking → Camera Monitor**

**You should see:**
- Green "Connected" badge on the camera card
- "LIVE" badge (red, pulsing)
- Live video stream showing your webcam
- Vehicle count updating in real-time

### 5. Check Network Tab (F12)

**Stream Request:**
- URL: `http://localhost:8001/stream/abc123` (where abc123 is your parking ID)
- Type: `multipart/x-mixed-replace`
- Status: 200 (streaming)

**WebSocket:**
- URL: `ws://localhost:8001/ws/webcam-dashboard`
- Status: 101 Switching Protocols (connected)
- Messages: Should see JSON updates every frame

## Troubleshooting

### Issue: "Waiting for camera..."

**Check:**
1. Is the webcam started in the control panel?
2. Check terminal for errors
3. Verify parking area ID matches

**Terminal Output:**
```bash
📺 Stream requested for parking camera: abc123
📺 Available frames: ['abc123']
⏳ Waiting for frames from camera abc123...
```

If you see "Available frames: []" → Camera not started

### Issue: No vehicles detected

**Check:**
1. Is your webcam pointing at something with vehicles?
2. Try a test video with cars
3. Check YOLO model is loaded (should see at startup)

### Issue: WebSocket not connecting

**Check:**
1. Port 8001 is not blocked by firewall
2. WEBCAM_SERVER_URL is set correctly in `.env.local`:
   ```
   NEXT_PUBLIC_WEBCAM_SERVER=http://localhost:8001
   ```
3. Check browser console for WebSocket errors

### Issue: Stream shows black/blank

**Check:**
1. Webcam permissions granted in browser
2. Webcam not in use by another application
3. Try a different webcam device index

## Debug Commands

**Check active cameras:**
```bash
curl http://localhost:8001/api/status
```

**Check active streams:**
```bash
curl http://localhost:8001/api/active-cameras
```

**Test MJPEG stream directly:**
```
http://localhost:8001/stream/YOUR_PARKING_ID
```
(Should show raw video stream in browser)

**Check WebSocket messages:**
Open browser console and run:
```javascript
const ws = new WebSocket('ws://localhost:8001/ws/webcam-dashboard');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

## Expected Terminal Output

```
🎥 Webcam frame processor started
📍 Fetching parking areas...
🔥 Fetching from: https://firestore.googleapis.com/...
🔥 Response status: 200
🔥 Found 3 documents
  ✓ MG Road Parking (20 slots)
  ✓ Station Road (30 slots)
📍 Found 3 parking areas

[User starts camera]
✅ Camera parking_abc123 started (Device 0, Mode: parking)

[Dashboard requests stream]
📺 Stream requested for parking camera: abc123
📺 Available frames: ['abc123']
✅ Streaming parking camera abc123

[Every ~1 second]
📹 Parking stream active: MG Road Parking (abc123), Vehicles: 5
```

## Common Fixes

### 1. Restart Everything
```bash
# Stop webcam server (Ctrl+C)
# Stop Next.js (Ctrl+C in other terminal)

# Start webcam server
cd python-server
python webcam_server.py

# Start Next.js (new terminal)
npm run dev
```

### 2. Clear Browser Cache
```
Ctrl + Shift + R (hard refresh)
```

### 3. Check Parking Areas Exist
```bash
curl http://localhost:8001/api/parking-areas
```

Should return parking areas, not empty array.

### 4. Stop All Cameras and Restart
In control panel, click "Stop Stream" for all cameras, then start fresh.
