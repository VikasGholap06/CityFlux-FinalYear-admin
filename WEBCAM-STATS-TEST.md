# Quick Test Guide - Live Stats Update

## 🚀 Quick Start

1. **Start the Server:**
   ```bash
   cd python-server
   python webcam_server.py
   ```

2. **Open Webcam Control Panel:**
   ```
   http://localhost:8001/webcam
   ```

3. **Start Camera:**
   - Select your webcam from dropdown
   - Choose parking area (e.g., "Chhatrapati Sambhajinagar Central Parking")
   - Click "Start Parking Mode"

4. **Watch the Magic! ✨**

## 📊 What You'll See

### Stats Box (Top of Video):
```
┌──────────────────────────────────────────────────┐
│  ┌────────────┬────────────┬────────────┐       │
│  │     5      │     15     │    25%     │       │
│  │  Vehicles  │ Available  │ Occupancy  │       │
│  └────────────┴────────────┴────────────┘       │
└──────────────────────────────────────────────────┘
```

**These numbers will:**
- ✅ **Update automatically** every frame (~30 FPS)
- ✅ **Pulse and glow** when changed
- ✅ **Change color** based on occupancy:
  - Green (0-70%) = OK
  - Orange (70-90%) = Getting full
  - Red (90%+) = Almost full

### Activity Log (Bottom):
```
✅ Loaded 3 parking areas
✅ Found 1 webcam(s)
✅ Dashboard connected
📊 Vehicles: 5, Available: 15, Occupancy: 25%
```

Updates in real-time with color-coded messages!

## 🧪 Test Scenarios

### Test 1: Normal Operation
**Expected:**
- Vehicle count updates smoothly (0 → 1 → 2 → 3...)
- Available slots decrease (20 → 19 → 18...)
- Occupancy increases (0% → 5% → 10%...)
- Stats **pulse** on each update
- Occupancy stays **green**

### Test 2: High Occupancy (70-90%)
**Expected:**
- Occupancy turns **ORANGE**
- Numbers still pulse
- Activity log shows normal updates

### Test 3: Over Capacity (Violation)
**Expected:**
- Occupancy turns **RED**
- Activity log shows:
  ```
  ⚠️ VIOLATION: 2 vehicles over capacity! (60s remaining)
  ⚠️ VIOLATION: 2 vehicles over capacity! (45s remaining)
  ⚠️ VIOLATION: 2 vehicles over capacity! (30s remaining)
  ⚠️ WARNING: Evidence will be captured in 30 seconds!
  🚨 VIOLATION CAPTURED: 2 extra vehicles captured!
  ```
- After 60 seconds → Evidence saved to Firebase
- Stats continue updating with animation

### Test 4: Return to Normal
**Expected:**
- When vehicles decrease below capacity:
  ```
  ✅ Parking within capacity
  ```
- Occupancy color changes back to green/orange
- Stats pulse continues

## 🎨 Visual Features

### Stats Card:
- **Gradient background** (green-cyan)
- **Glowing border** 
- **Hover effect** (cards lift up)
- **Shadow effects** on text

### Numbers:
- **Large font** (2.5em = ~40px)
- **Bold weight**
- **Glowing text-shadow**

### Animation:
- **Pulse effect** (0.5s duration)
- Numbers **grow 10%** larger
- Color shifts to **cyan** during pulse
- Smooth transition

## 🔍 Debugging

### Check WebSocket Connection:
Open browser console (F12) and look for:
```javascript
✅ WebSocket message: {
  type: "parking_update",
  vehicle_count: 5,
  available: 15,
  occupied: 5,
  total_slots: 20,
  occupancy_rate: 25,
  is_violation: false
}
```

### Check Server Terminal:
Should see:
```
📺 Stream started for parking mode: chhatrapati-sambhajinagar-central-parking
📹 Parking stream active
✅ Detection: 5 vehicles, 15 available (25% occupancy)
```

### No Updates?
1. Check WebSocket connected: `log('Dashboard connected', 'success')`
2. Check parking area selected (has `totalSlots`)
3. Check camera is actually detecting vehicles
4. Check console for errors

## ✅ Success Criteria

**You know it's working when:**
- ✅ Numbers pulse and glow when updating
- ✅ Occupancy changes color (green/orange/red)
- ✅ Activity log shows real-time updates
- ✅ Console shows WebSocket messages
- ✅ Stats match what you see in video

## 🎯 Expected Performance

- **Update frequency:** ~30 FPS (every 33ms)
- **Animation duration:** 500ms per pulse
- **WebSocket latency:** <50ms
- **Visual smoothness:** Buttery smooth ✨

## 📝 Notes

- Stats only update when camera is running
- Parking mode required for "Available Slots"
- Traffic mode shows vehicle count only
- Violation tracking requires parking area with `totalSlots`

---

**Enjoy your real-time, animated stats dashboard! 🎉**
