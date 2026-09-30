# CityFlux - Real-Time Camera & AI Parking Detection Server
## Chhatrapati Sambhajinagar Municipal Corporation

## 🚀 Features
- **📱 Mobile Camera Streaming** - Use phone camera for live parking detection
- **🤖 AI Vehicle Detection** - OpenCV-based vehicle recognition
- **🔥 Real-time Firebase Updates** - Instant slot availability updates
- **📊 Individual Slot Tracking** - Track each parking slot separately
- **⚡ WebSocket Live Updates** - Push updates to dashboard instantly

## 📋 Requirements
- Python 3.9+
- OpenCV
- Firebase Admin SDK (optional)

## 🔧 Installation

```bash
# Navigate to python-server directory
cd python-server

# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

## 🏃 Running the Server

```bash
python main.py
```

Server will start at: **http://localhost:8000**

## 📱 Mobile Camera Setup (IMPORTANT!)

1. Start the Python server: `python main.py`
2. Open **http://localhost:8000/camera/connect** on your mobile phone
   - Make sure phone is on same WiFi as server
   - Use your computer's local IP (e.g., http://192.168.1.x:8000/camera/connect)
3. Select a parking area from dropdown
4. Click "Start Camera" and allow camera permission
5. Point camera at parking area
6. AI will detect vehicles and update Firebase in real-time!

## 🌐 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Server info |
| `/parking` | GET | All parking areas status |
| `/parking/{id}` | GET | Single parking detail with slots |
| `/parking/{id}/slots` | GET | Individual slot status |
| `/stream/{id}` | GET | MJPEG video stream |
| `/camera/connect` | GET | Mobile camera HTML page |
| `/ws/camera/{id}` | WS | Camera streaming WebSocket |
| `/ws/dashboard` | WS | Dashboard updates WebSocket |
| `/simulate/{id}/toggle` | POST | Toggle slot (testing) |
| `/simulate/{id}/random` | POST | Random activity (testing) |
| `/docs` | GET | Swagger API documentation |

## 🔥 Firebase Integration

For full Firebase integration, create a service account:

1. Go to Firebase Console → Project Settings → Service Accounts
2. Generate new private key
3. Save as `firebase-credentials.json` in python-server folder

Without credentials, server runs in simulation/demo mode.

## 🧪 Testing Without Mobile Camera

```bash
# Test API
curl http://localhost:8000/parking

# Simulate slot toggle (for demo)
curl -X POST http://localhost:8000/simulate/DEMO001/toggle

# Simulate random activity  
curl -X POST http://localhost:8000/simulate/DEMO001/random
```

## 📊 System Architecture

```
📱 Mobile Phone Camera
         │
         ▼ (WebSocket - video frames)
┌─────────────────────────┐
│   🐍 Python Server      │
│   ├─ OpenCV AI          │
│   ├─ Vehicle Detection  │
│   └─ Slot Analysis      │
└───────────┬─────────────┘
            │
    ┌───────┴───────┐
    ▼               ▼
🔥 Firebase      🖥 Dashboard
(Firestore)     (WebSocket)
    │               │
    ▼               ▼
📱 Citizen      👨‍💼 Admin Panel
   App          (Real-time Updates)
```

## 🎯 How AI Detection Works

1. **Frame Capture**: Mobile camera sends frames via WebSocket (~10 FPS)
2. **Vehicle Detection**: OpenCV Haar Cascades + Background Subtraction
3. **Slot Analysis**: Compare detected vehicles with parking slot count
4. **Firebase Update**: Update Firestore `availableSlots` field
5. **Dashboard Push**: WebSocket broadcast to all connected admin dashboards

## 🛠 Troubleshooting

### Camera not connecting?
- Check if phone and server are on same WiFi network
- Use computer's local IP (ipconfig/ifconfig), not localhost
- Allow camera permissions in mobile browser

### Firebase not updating?
- Check `firebase-credentials.json` exists in python-server folder
- Verify Firebase project permissions
- Check console for error messages

### Server not starting?
- Make sure port 8000 is not in use
- Install all dependencies: `pip install -r requirements.txt`

## 🔗 Links

- **API Docs**: http://localhost:8000/docs
- **Mobile Camera**: http://localhost:8000/camera/connect
- **Dashboard**: http://localhost:3000/cameras
