# 📸 Evidence Photo Example - Parking Camera Violation

## What the Evidence Photo Looks Like

When a parking violation is captured, the evidence photo includes:

### 1. **Header Overlay (Top 80px)**
```
┌───────────────────────────────────────────────────────┐
│ 🚨 PARKING VIOLATION - 5 OVER CAPACITY               │ ← Red text
│    2026-04-07 16:05:00                               │ ← White text
├───────────────────────────────────────────────────────┤
```

### 2. **Red Markers on Every Vehicle**

```
┌───────────────────────────────────────────────────────┐
│                                                       │
│        ┏━━━━━━━━━━━━┓                                │
│        ┃  CAR 95%   ┃  ← Red label (vehicle type)   │
│        ┣━━━━━━━━━━━━┫                                │
│        ┃            ┃                                 │
│        ┃     ⦿      ┃  ← Red center marker           │
│        ┃            ┃                                 │
│        ┃            ┃                                 │
│        ┗━━━━━━━━━━━━┛  ← Red bounding box (3px)     │
│                                                       │
│   ┏━━━━━━━━━━━━┓       ┏━━━━━━━━━━━━┓              │
│   ┃ TRUCK 89%  ┃       ┃  CAR 92%   ┃              │
│   ┣━━━━━━━━━━━━┫       ┣━━━━━━━━━━━━┫              │
│   ┃            ┃       ┃            ┃              │
│   ┃     ⦿      ┃       ┃     ⦿      ┃              │
│   ┃            ┃       ┃            ┃              │
│   ┗━━━━━━━━━━━━┛       ┗━━━━━━━━━━━━┛              │
│                                                       │
└───────────────────────────────────────────────────────┘
```

## Visual Elements Breakdown

### **Red Bounding Boxes**
- **Color:** RGB(0, 0, 255) - Pure Red
- **Thickness:** 3 pixels
- **Purpose:** Highlight vehicle boundaries

### **Red Labels**
- **Background:** Red filled rectangle
- **Text:** White, shows vehicle type + confidence
- **Position:** Top-left corner of bounding box
- **Example:** "CAR 95%", "TRUCK 89%", "MOTORCYCLE 87%"

### **Red Center Markers**
- **Outer Circle:** White outline (12px radius)
- **Inner Circle:** Red filled (8px radius)
- **Purpose:** Mark exact vehicle center point

### **Header Information**
- **Background:** Semi-transparent black overlay
- **Line 1:** "PARKING VIOLATION - X OVER CAPACITY" (Red, Bold, 1.2x)
- **Line 2:** "YYYY-MM-DD HH:MM:SS" (White, 0.7x)

## Real Example

Imagine a parking area with **5 slots** but **8 vehicles** detected:

```
═══════════════════════════════════════════════════════
  🚨 PARKING VIOLATION - 3 OVER CAPACITY
     2026-04-07 16:05:23
───────────────────────────────────────────────────────

     [CAR 1]          [CAR 2]          [CAR 3]
       ⦿                ⦿                ⦿
     
     [CAR 4]          [CAR 5]          [TRUCK 1]
       ⦿                ⦿                ⦿
     
     [CAR 6]          [CAR 7]
       ⦿                ⦿

═══════════════════════════════════════════════════════
```

Each vehicle has:
- ✅ Red box around it
- ✅ Red label showing type and confidence
- ✅ Red center marker

## Code Details

### Drawing Red Boxes:
```python
# Red bounding box (BGR format: Blue, Green, Red)
cv2.rectangle(evidence_frame, (x1, y1), (x2, y2), (0, 0, 255), 3)
```

### Drawing Labels:
```python
label = f"{vehicle_class.upper()} {confidence:.0%}"

# Red label background
cv2.rectangle(evidence_frame, (...), (0, 0, 255), -1)

# White label text
cv2.putText(evidence_frame, label, (...), (255, 255, 255), 2)
```

### Drawing Center Markers:
```python
center_x = (x1 + x2) // 2
center_y = (y1 + y2) // 2

# Red filled circle
cv2.circle(evidence_frame, (center_x, center_y), 8, (0, 0, 255), -1)

# White outline circle
cv2.circle(evidence_frame, (center_x, center_y), 12, (255, 255, 255), 2)
```

### Adding Header:
```python
# Violation text (Red)
violation_text = f"PARKING VIOLATION - {over_count} OVER CAPACITY"
cv2.putText(evidence_frame, violation_text, (20, 40), 
            cv2.FONT_HERSHEY_BOLD, 1.2, (0, 0, 255), 3)

# Timestamp (White)
timestamp_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
cv2.putText(evidence_frame, timestamp_text, (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
```

## Firebase Storage

The marked evidence photo is stored as:

```javascript
{
  "evidence_image": "data:image/jpeg;base64,/9j/4AAQSkZJRgABA..."
}
```

**Image Format:**
- Type: JPEG
- Quality: 90% (high quality for evidence)
- Encoding: Base64 string
- Size: ~100-500KB (depending on resolution)

## Viewing the Evidence

### In Firebase Console:
1. Go to Firestore Database
2. Open `parking-camera-violation` collection
3. Click on a violation document
4. Copy the `evidence_image` field
5. Paste in browser address bar to view

### In Dashboard (Future):
```jsx
<img 
  src={violation.evidence_image} 
  alt="Violation Evidence"
  className="w-full h-auto"
/>
```

## Why Red Markers?

### Benefits:
1. ✅ **High Contrast** - Red stands out on any background
2. ✅ **Universal Signal** - Red = warning/violation
3. ✅ **Easy to Count** - Each red box = 1 vehicle
4. ✅ **Professional Look** - Clear, official evidence
5. ✅ **Legal Proof** - Shows exact vehicles at exact time

### Example Use Cases:
- **Court Evidence** - Show exact vehicles in violation
- **Police Review** - Quick visual verification
- **Statistics** - Count vehicles in archived photos
- **Dispute Resolution** - Clear proof of violation

## Color Scheme

| Element | Color | RGB | Purpose |
|---------|-------|-----|---------|
| Bounding Box | Red | (0, 0, 255) | Vehicle outline |
| Label Background | Red | (0, 0, 255) | Highlight info |
| Label Text | White | (255, 255, 255) | Readability |
| Center Marker | Red | (0, 0, 255) | Exact position |
| Marker Border | White | (255, 255, 255) | Visibility |
| Header BG | Black | (0, 0, 0) | Contrast |
| Violation Text | Red | (0, 0, 255) | Alert |
| Timestamp | White | (255, 255, 255) | Info |

## Testing

### Verify Red Markers:
1. Trigger a violation
2. Check terminal for: `✅ Violation saved to Firebase`
3. Open Firebase Console
4. View the evidence image
5. You should see:
   - Red boxes around all vehicles
   - Red labels on each vehicle
   - Red dots at centers
   - Violation header at top

### Example Terminal Output:
```
📹 Parking stream active
✅ Detection: 8 vehicles, -3 available (160% occupancy)
⚠️ Violation detected: 3 vehicles over capacity
⏰ Grace period started (60s remaining)
⏰ WARNING: Evidence will be captured in 30 seconds!
🚨 Capturing violation evidence with red markers...
✅ Violation saved to Firebase: Chhatrapati Sambhajinagar Central Parking (3 over)
```

## Summary

✅ **Every violation evidence photo includes:**
1. Red boxes around detected vehicles
2. Red labels with vehicle type and confidence
3. Red center markers for precise location
4. Violation header with count
5. Timestamp overlay
6. High-quality JPEG (90%)
7. Base64 encoding for Firebase storage

**The evidence is now crystal clear and professional! 🎯**
