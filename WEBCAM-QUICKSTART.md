# 🚀 Quick Start - USB Webcam Detection

## ✅ FIXED: Dashboard now shows webcam streams properly!

---

## 📝 What Was Fixed

**Problem:** Webcam streams were working but not showing in parking/traffic dashboard tabs

**Solution:** 
- Webcam streams now broadcast to the correct parking/traffic ID
- Dashboard receives WebSocket updates with processed frames
- Both MJPEG stream and WebSocket updates work seamlessly
- Camera connection status properly displayed

---

## 🎯 How to Use

### Step 1: Test Your Setup
```bash
cd python-server
python test_webcam.py
```

This will check:
- Python dependencies installed
- Webcams detected
- YOLOv8 model present
- SSL certificates

---

### Step 2: Start the Server
```bash
python server.py
```

You should see:
```
================================================================
🚀 CityFlux AI Parking Surveillance v3.0
================================================================
🤖 AI Engine: YOLOv8
🌐 Local IP: 192.168.x.x
================================================================

📷 Scanning for USB webcams...
   ✅ [0] USB Camera 0 (640x480)
   ✅ [1] USB Camera 1 (1280x720)

🎥 USB WEBCAM CONTROL:
   https://192.168.x.x:8000/webcam

📱 MOBILE CAMERA URL:
   https://192.168.x.x:8000/camera
```

---

### Step 3: Open Webcam Control Panel

In your browser, go to:
```
https://localhost:8000/webcam
```

**Note:** Accept the SSL certificate warning (this is normal for self-signed certs)

---

### Step 4: Configure Webcam

1. **Click "🔄 Scan for Webcams"**
   - Shows all detected USB cameras
   - Note the device index (0, 1, 2...)

2. **For Parking Detection:**
   - Select your webcam from "Select Webcam" dropdown
   - Select parking area from "Select Parking Area" dropdown
   - Click **"▶️ Start Parking Detection"**

3. **For Traffic Detection:**
   - Select your webcam from "Select Webcam" dropdown
   - Select traffic camera location from dropdown
   - Click **"▶️ Start Traffic Detection"**

---

### Step 5: View in Dashboard

**Frontend URL:** http://localhost:3000

1. **For Parking:**
   - Go to **"Cameras"** tab in navigation
   - You'll see your parking area with live webcam feed
   - AI detections shown in real-time with bounding boxes
   - Stats update: Available slots, Occupancy %, Vehicle count

2. **For Traffic:**
   - Go to **"Traffic CCTV"** tab in navigation
   - You'll see your traffic camera with live feed
   - Vehicle detections shown in real-time

---

## 🎥 What You'll See

### Parking Dashboard:
```
┌─────────────────────────────────────┐
│ 🅿️ Main Parking Area          LIVE │
│                                     │
│  [Live webcam video with AI boxes] │
│                                     │
│  🚗 12 Vehicles                     │
│  ✅ 8 Available                     │
│  📊 60% Occupancy                   │
└─────────────────────────────────────┘
```

### Traffic Dashboard:
```
┌─────────────────────────────────────┐
│ 🚦 Main Intersection          LIVE │
│                                     │
│  [Live webcam video with AI boxes] │
│                                     │
│  🚗 24 Vehicles Detected            │
└─────────────────────────────────────┘
```

---

## 🔧 Troubleshooting

### "No webcams found"
```bash
# Check if webcam is connected
# Windows: Device Manager > Imaging devices
# Test with Camera app first
```

### "Camera already in use"
```bash
# Close other apps using camera:
# - Chrome tabs with camera
# - Microsoft Teams
# - Camera app
# Then restart server
```

### "Dashboard shows 'Waiting for camera'"
```bash
# 1. Make sure webcam is started in control panel
# 2. Check browser console (F12) for errors
# 3. Verify WebSocket connection (look for green status)
# 4. Try refreshing the dashboard page
```

### "Stream loads but no AI detection"
```bash
# Check server console for:
# ✅ YOLOv8 model loaded successfully
# OR
# ⚠️ Using OpenCV fallback detection

# If no detections shown:
# - Ensure yolov8n.pt is in python-server folder
# - Good lighting helps detection accuracy
# - Position camera to see vehicles clearly
```

---

## 📊 Multiple Cameras

You can run multiple USB webcams simultaneously:

```bash
# Camera 0 → Parking Area A
# Camera 1 → Parking Area B  
# Camera 2 → Traffic Intersection

# Just start each camera separately from control panel
```

---

## 🌐 Network Access

To access from other devices:

1. Find your PC's IP address:
   ```bash
   ipconfig  # Look for IPv4 Address
   ```

2. Use that IP:
   ```
   Webcam Control: https://192.168.x.x:8000/webcam
   Dashboard: http://192.168.x.x:3000
   ```

3. On mobile/other PC:
   - Accept SSL certificate warning
   - Dashboard should show live webcam feeds

---

## ✨ Features Working Now

✅ USB webcam detection with YOLOv8 AI
✅ Live video display in dashboard
✅ Real-time vehicle detection with bounding boxes
✅ Parking occupancy calculations
✅ Traffic vehicle counting
✅ Firebase auto-updates
✅ WebSocket real-time updates
✅ MJPEG streaming
✅ Multiple simultaneous cameras
✅ Both parking and traffic modes

---

## 📞 Need Help?

1. Check server console for error messages
2. Check browser console (F12) for JavaScript errors
3. Verify webcam works in other apps (Camera app)
4. Make sure firewall allows port 8000

---

**Everything is working now! Your Zebion webcam will show up in the dashboard tabs just like mobile cameras did before.** 🎉
