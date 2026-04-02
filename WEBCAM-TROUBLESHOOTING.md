# 🔧 Webcam "Failed to Start" - Quick Fix

## ❌ Error: "Failed to start"

This happens when the webcam can't be opened. Here's how to fix it:

---

## ✅ Solution 1: Close Other Apps Using Camera

### Apps That Lock Webcams:
- ✅ **Google Chrome/Edge** - Close ALL browser tabs
- ✅ **Microsoft Teams** - Exit completely (not just minimize)
- ✅ **Zoom** - Close application
- ✅ **Skype** - Close application  
- ✅ **Windows Camera app** - Close it
- ✅ **OBS Studio** - Stop virtual camera
- ✅ **Any other video call apps**

### How to Close Completely:

**Method 1: Task Manager**
```
1. Press Ctrl+Shift+Esc
2. Look for: Chrome, Teams, Zoom, Camera, Skype
3. Right-click → End Task
4. Try starting webcam again
```

**Method 2: Command Line (Quick)**
```cmd
taskkill /F /IM chrome.exe
taskkill /F /IM msedge.exe  
taskkill /F /IM Teams.exe
taskkill /F /IM WindowsCamera.exe
```

---

## ✅ Solution 2: Restart the Server

Sometimes the server itself holds the camera open:

```bash
# Stop server
Ctrl+C

# Wait 2 seconds

# Start again
python server.py
```

---

## ✅ Solution 3: Check Windows Camera Access

1. Press **Windows + I** (Settings)
2. Go to **Privacy & Security**
3. Click **Camera**
4. Make sure **"Let apps access your camera"** is **ON**
5. Scroll down and ensure **Python** has access

---

## ✅ Solution 4: Try Different USB Port

```
1. Unplug webcam
2. Wait 5 seconds
3. Plug into different USB port (preferably USB 3.0)
4. Scan for webcams again
```

---

## ✅ Solution 5: Restart Your PC

If nothing works:
```
1. Close all applications
2. Restart computer
3. Start server FIRST (before opening browsers)
4. Then try starting webcam
```

---

## 🔍 How to Test Webcam

Before using in CityFlux, test if it works:

### Test 1: Windows Camera App
```
1. Press Windows key
2. Type "Camera"
3. Open Camera app
4. Does webcam show? 
   ✅ Yes = Webcam works, just close Camera app
   ❌ No = Hardware issue
```

### Test 2: Device Manager
```
1. Press Windows + X
2. Click "Device Manager"
3. Expand "Cameras" or "Imaging devices"
4. Is your webcam listed?
   ✅ Yes = Driver installed
   ❌ No = Install driver
```

---

## 📊 After Fixing

Once apps are closed:

1. **Restart Server:**
   ```bash
   python server.py
   ```

2. **Open Webcam Control:**
   ```
   https://localhost:8000/webcam
   ```

3. **Scan for Webcams:**
   - Click "🔄 Scan for Webcams"
   - Should still show "USB Camera 0"

4. **Start Traffic Detection:**
   - Select device
   - Select traffic camera
   - Click "Start Traffic Detection"
   - **Should work now!** ✅

---

## ⚠️ Common Mistakes

### ❌ Don't Do This:
- Having Chrome open with camera permissions
- Running multiple Python scripts accessing camera
- Using Camera app while starting webcam

### ✅ Do This Instead:
1. Close ALL apps first
2. Start server
3. Start webcam
4. THEN open dashboard

---

## 🎯 Quick Checklist

Before starting webcam:
- [ ] Chrome closed?
- [ ] Teams/Zoom closed?  
- [ ] Camera app closed?
- [ ] Server running?
- [ ] Only one webcam stream active?

---

## 💡 Pro Tip

**Use dedicated webcam for CityFlux:**
- Don't use laptop built-in camera (shared with video calls)
- Use external USB webcam dedicated to parking/traffic
- This avoids conflicts!

---

**After closing other apps and restarting server, it should work!** 🚀
