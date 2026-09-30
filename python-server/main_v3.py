"""
CityFlux - Next Level Real-Time Parking Surveillance System v3.0
Chhatrapati Sambhajinagar Municipal Corporation

FEATURES:
=========
1. YOLOv8 AI Vehicle Detection (Cars, Bikes, Trucks, Buses)
2. Real-Time Slot Counting (Detects vehicles → calculates available slots)
3. Live Video Streaming to Dashboard with AI Overlay
4. Firebase Real-Time Database Sync
5. Mobile Camera Support via WebSocket
6. Professional Stats Overlay

TO RUN:
=======
1. pip install fastapi uvicorn opencv-python numpy ultralytics websockets python-multipart cryptography
2. python main.py --https
3. Open https://localhost:8000/camera/connect in browser
4. Dashboard: http://localhost:3000/cameras

DESIGNED TO IMPRESS JUDGES! 🏆
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, HTMLResponse, JSONResponse
import cv2
import numpy as np
import asyncio
import json
from datetime import datetime
from typing import Dict, List, Set
import base64
import os
import time

# Import our AI detector
from parking_ai import get_detector, ParkingAIDetector

app = FastAPI(
    title="CityFlux Parking AI Server",
    description="Next-Level Real-Time Parking Surveillance with YOLOv8",
    version="3.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== GLOBAL STATE ====================

# Parking lots data
parking_lots: Dict[str, dict] = {}

# Mobile cameras connections
mobile_cameras: Dict[str, dict] = {}

# Dashboard WebSocket clients
dashboard_clients: Set[WebSocket] = set()

# Latest processed frames
latest_frames: Dict[str, bytes] = {}

# Latest stats
latest_stats: Dict[str, dict] = {}

# AI Detector
detector: ParkingAIDetector = None


# ==================== FIREBASE (Optional) ====================

firebase_initialized = False
firestore_db = None

try:
    import firebase_admin
    from firebase_admin import credentials, firestore
    
    # Try to initialize Firebase
    cred_path = os.environ.get('FIREBASE_CREDENTIALS', 'firebase-credentials.json')
    if os.path.exists(cred_path):
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
        firestore_db = firestore.client()
        firebase_initialized = True
        print("✅ Firebase connected")
except Exception as e:
    print(f"⚠️ Firebase not connected: {e}")
    print("   Running in demo mode")


# ==================== INITIALIZATION ====================

def create_slots(total: int) -> List[dict]:
    """Create slot data structure"""
    return [{"id": i+1, "occupied": False, "vehicle_type": None, "confidence": 0} 
            for i in range(total)]


def load_parking_from_firebase():
    """Load parking areas from Firebase"""
    global parking_lots
    
    if firestore_db:
        try:
            docs = firestore_db.collection('parking').stream()
            for doc in docs:
                data = doc.to_dict()
                total_slots = data.get('totalSlots', 20)
                
                parking_lots[doc.id] = {
                    "id": doc.id,
                    "name": data.get('address', 'Unknown Parking'),
                    "total_slots": total_slots,
                    "available_slots": data.get('availableSlots', total_slots),
                    "slots": create_slots(total_slots),
                    "camera_connected": False,
                    "last_update": None,
                    "parking_type": data.get('parkingType', 'free'),
                    "vehicle_types": data.get('vehicleTypes', ['car', 'bike']),
                }
            print(f"✅ Loaded {len(parking_lots)} parking areas from Firebase")
        except Exception as e:
            print(f"❌ Firebase load error: {e}")
    
    # Demo data if no Firebase
    if not parking_lots:
        demo_data = [
            {"id": "DEMO001", "name": "Kranti Chowk Parking", "slots": 15},
            {"id": "DEMO002", "name": "Jalna Road Parking", "slots": 20},
            {"id": "DEMO003", "name": "Railway Station Parking", "slots": 25},
        ]
        for p in demo_data:
            parking_lots[p["id"]] = {
                "id": p["id"],
                "name": p["name"],
                "total_slots": p["slots"],
                "available_slots": p["slots"],
                "slots": create_slots(p["slots"]),
                "camera_connected": False,
                "last_update": None,
                "parking_type": "free",
                "vehicle_types": ["car", "bike"],
            }
        print(f"⚠️ Using demo data: {len(parking_lots)} parking areas")


async def update_firebase(parking_id: str, available: int, occupied: int):
    """Update Firebase with parking stats"""
    if not firebase_initialized or not firestore_db:
        return
    
    try:
        doc_ref = firestore_db.collection('parking').document(parking_id)
        doc_ref.update({
            'availableSlots': available,
            'lastUpdated': firestore.SERVER_TIMESTAMP,
            'cameraStatus': 'active',
            'aiDetectionActive': True
        })
    except Exception as e:
        print(f"Firebase update error: {e}")


# ==================== WEBSOCKET HANDLERS ====================

async def broadcast_to_dashboard(parking_id: str, data: dict):
    """Broadcast update to all dashboard clients"""
    if not dashboard_clients:
        return
    
    message = {
        "type": "parking_update",
        "parking_id": parking_id,
        "data": data
    }
    
    dead_clients = set()
    for client in dashboard_clients:
        try:
            await client.send_json(message)
        except:
            dead_clients.add(client)
    
    # Remove dead clients
    for client in dead_clients:
        dashboard_clients.discard(client)


@app.websocket("/ws/dashboard")
async def dashboard_websocket(websocket: WebSocket):
    """Dashboard WebSocket for real-time updates"""
    await websocket.accept()
    dashboard_clients.add(websocket)
    print(f"📊 Dashboard connected. Total clients: {len(dashboard_clients)}")
    
    try:
        # Send initial data
        await websocket.send_json({
            "type": "init",
            "parking_lots": [
                {
                    "id": pid,
                    "name": lot["name"],
                    "total_slots": lot["total_slots"],
                    "available_slots": lot["available_slots"],
                    "camera_connected": lot["camera_connected"],
                }
                for pid, lot in parking_lots.items()
            ]
        })
        
        # Keep connection alive
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_json(), timeout=30)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
                
    except WebSocketDisconnect:
        pass
    finally:
        dashboard_clients.discard(websocket)
        print(f"📊 Dashboard disconnected. Remaining: {len(dashboard_clients)}")


@app.websocket("/ws/camera/{parking_id}")
async def camera_websocket(websocket: WebSocket, parking_id: str):
    """WebSocket for mobile camera streaming"""
    await websocket.accept()
    
    if parking_id not in parking_lots:
        await websocket.send_json({"error": "Parking not found", "available": list(parking_lots.keys())})
        await websocket.close()
        return
    
    lot = parking_lots[parking_id]
    lot["camera_connected"] = True
    
    mobile_cameras[parking_id] = {
        "websocket": websocket,
        "connected_at": datetime.now().isoformat(),
        "frames_processed": 0
    }
    
    print(f"📹 Camera connected: {lot['name']}")
    
    # Get AI detector
    ai_detector = get_detector()
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data.get("type") == "frame":
                # Extract image data
                image_data = data.get("image", "")
                if image_data.startswith("data:image"):
                    image_data = image_data.split(",")[1]
                
                try:
                    # Decode image
                    img_bytes = base64.b64decode(image_data)
                    nparr = np.frombuffer(img_bytes, np.uint8)
                    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    
                    if frame is None:
                        continue
                    
                    # Process with AI
                    stats, annotated, jpeg_bytes = ai_detector.process_frame(
                        frame, 
                        total_slots=lot["total_slots"],
                        parking_name=lot["name"]
                    )
                    
                    mobile_cameras[parking_id]["frames_processed"] += 1
                    
                    # Update parking lot data
                    lot["available_slots"] = stats["available"]
                    lot["last_update"] = stats["timestamp"]
                    
                    # Update slots
                    detections = stats["detections"]
                    for i, slot in enumerate(lot["slots"]):
                        if i < len(detections):
                            det = detections[i]
                            slot["occupied"] = True
                            slot["vehicle_type"] = det["type"]
                            slot["confidence"] = det["confidence"]
                        else:
                            slot["occupied"] = False
                            slot["vehicle_type"] = None
                            slot["confidence"] = 0
                    
                    # Store processed frame
                    processed_b64 = base64.b64encode(jpeg_bytes).decode('utf-8')
                    latest_frames[parking_id] = jpeg_bytes
                    latest_stats[parking_id] = stats
                    
                    # Update Firebase
                    await update_firebase(parking_id, stats["available"], stats["occupied"])
                    
                    # Send result back to camera app
                    await websocket.send_json({
                        "type": "detection_result",
                        "stats": {
                            "vehicle_count": stats["vehicle_count"],
                            "occupied": stats["occupied"],
                            "available": stats["available"],
                            "total_slots": stats["total_slots"],
                            "occupancy_rate": stats["occupancy_rate"],
                            "vehicle_counts": stats["vehicle_counts"],
                            "ai_method": stats["ai_method"],
                        }
                    })
                    
                    # Broadcast to dashboard
                    await broadcast_to_dashboard(parking_id, {
                        "name": lot["name"],
                        "vehicle_count": stats["vehicle_count"],
                        "occupied": stats["occupied"],
                        "available": stats["available"],
                        "total_slots": stats["total_slots"],
                        "occupancy_rate": stats["occupancy_rate"],
                        "vehicle_counts": stats["vehicle_counts"],
                        "ai_method": stats["ai_method"],
                        "slots": [
                            {"id": s["id"], "occupied": s["occupied"], 
                             "vehicle_type": s["vehicle_type"]}
                            for s in lot["slots"]
                        ],
                        "processed_frame": f"data:image/jpeg;base64,{processed_b64}",
                        "timestamp": stats["timestamp"]
                    })
                    
                except Exception as e:
                    print(f"Frame processing error: {e}")
                    
    except WebSocketDisconnect:
        print(f"📹 Camera disconnected: {lot['name']}")
    except Exception as e:
        print(f"Camera WebSocket error: {e}")
    finally:
        lot["camera_connected"] = False
        if parking_id in mobile_cameras:
            del mobile_cameras[parking_id]


# ==================== API ENDPOINTS ====================

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "CityFlux Parking AI Server",
        "version": "3.0.0",
        "features": [
            "YOLOv8 Vehicle Detection",
            "Real-Time Slot Counting",
            "Live Video Streaming",
            "Firebase Sync"
        ],
        "endpoints": {
            "camera_page": "/camera/connect",
            "api_docs": "/docs",
            "parking_list": "/api/parking"
        }
    }


@app.get("/api/parking")
async def get_parking_list():
    """Get all parking areas"""
    return {
        "parking_areas": [
            {
                "id": pid,
                "name": lot["name"],
                "total_slots": lot["total_slots"],
                "available_slots": lot["available_slots"],
                "camera_connected": lot["camera_connected"],
                "last_update": lot["last_update"],
                "parking_type": lot["parking_type"],
            }
            for pid, lot in parking_lots.items()
        ]
    }


@app.get("/api/parking/{parking_id}")
async def get_parking_detail(parking_id: str):
    """Get parking area details"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    lot = parking_lots[parking_id]
    stats = latest_stats.get(parking_id, {})
    
    return {
        **lot,
        "latest_stats": stats
    }


@app.get("/stream/{parking_id}")
async def video_stream(parking_id: str):
    """MJPEG video stream"""
    if parking_id not in parking_lots:
        raise HTTPException(status_code=404, detail="Parking not found")
    
    async def generate():
        while True:
            if parking_id in latest_frames:
                frame = latest_frames[parking_id]
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            else:
                # Placeholder
                placeholder = create_placeholder_frame(parking_lots[parking_id])
                _, buffer = cv2.imencode('.jpg', placeholder)
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            await asyncio.sleep(0.1)
    
    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


def create_placeholder_frame(lot: dict) -> np.ndarray:
    """Create placeholder frame when no camera connected"""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[:] = (30, 30, 40)
    
    # Title
    cv2.putText(frame, "WAITING FOR CAMERA", (150, 200),
               cv2.FONT_HERSHEY_SIMPLEX, 1, (100, 100, 100), 2)
    cv2.putText(frame, lot["name"], (200, 250),
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (80, 80, 80), 1)
    cv2.putText(frame, f"Slots: {lot['total_slots']}", (260, 290),
               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 80), 1)
    
    # Blinking dot
    if int(time.time()) % 2 == 0:
        cv2.circle(frame, (320, 350), 10, (0, 0, 200), -1)
    
    return frame


# ==================== MOBILE CAMERA PAGE ====================

@app.get("/camera/connect", response_class=HTMLResponse)
async def camera_connect_page():
    """Mobile camera connection page"""
    
    # Generate parking options
    parking_options = "\n".join([
        f'<option value="{pid}">{lot["name"]} ({lot["total_slots"]} slots)</option>'
        for pid, lot in parking_lots.items()
    ])
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>CityFlux - Parking Camera</title>
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
                min-height: 100vh;
                color: white;
            }}
            .container {{
                max-width: 100%;
                padding: 15px;
            }}
            h1 {{
                text-align: center;
                font-size: 1.5rem;
                margin-bottom: 20px;
                color: #00d4ff;
            }}
            .status {{
                text-align: center;
                padding: 12px;
                border-radius: 10px;
                margin-bottom: 15px;
                font-weight: bold;
            }}
            .status.connected {{ background: #22c55e; }}
            .status.disconnected {{ background: #ef4444; }}
            .status.connecting {{ background: #f59e0b; }}
            select, button {{
                width: 100%;
                padding: 15px;
                border-radius: 10px;
                font-size: 1rem;
                margin-bottom: 15px;
                border: none;
            }}
            select {{
                background: #2d3748;
                color: white;
            }}
            button {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                font-weight: bold;
                cursor: pointer;
            }}
            button:disabled {{
                background: #4a5568;
                cursor: not-allowed;
            }}
            .stop-btn {{
                background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
            }}
            #videoContainer {{
                position: relative;
                width: 100%;
                background: #000;
                border-radius: 15px;
                overflow: hidden;
                margin-bottom: 15px;
            }}
            #video {{
                width: 100%;
                display: block;
            }}
            #canvas {{ display: none; }}
            .stats-panel {{
                background: rgba(0,0,0,0.5);
                border-radius: 10px;
                padding: 15px;
                margin-bottom: 15px;
            }}
            .stats-row {{
                display: flex;
                justify-content: space-between;
                margin-bottom: 10px;
            }}
            .stat-item {{
                text-align: center;
            }}
            .stat-value {{
                font-size: 1.8rem;
                font-weight: bold;
            }}
            .stat-label {{
                font-size: 0.8rem;
                color: #9ca3af;
            }}
            .stat-green {{ color: #22c55e; }}
            .stat-red {{ color: #ef4444; }}
            .stat-blue {{ color: #3b82f6; }}
            .progress-bar {{
                width: 100%;
                height: 8px;
                background: #374151;
                border-radius: 4px;
                overflow: hidden;
            }}
            .progress-fill {{
                height: 100%;
                background: linear-gradient(90deg, #22c55e 0%, #ef4444 100%);
                transition: width 0.3s;
            }}
            .ai-badge {{
                display: inline-block;
                background: #8b5cf6;
                padding: 5px 12px;
                border-radius: 20px;
                font-size: 0.8rem;
                margin-bottom: 10px;
            }}
            .vehicle-counts {{
                display: flex;
                justify-content: space-around;
                margin-top: 10px;
            }}
            .vehicle-count {{
                text-align: center;
            }}
            .vehicle-icon {{ font-size: 1.5rem; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🚗 CityFlux Parking AI</h1>
            
            <div id="status" class="status disconnected">Disconnected</div>
            
            <span class="ai-badge" id="aiBadge">🤖 YOLOv8 AI</span>
            
            <select id="parkingSelect">
                <option value="">-- Select Parking Area --</option>
                {parking_options}
            </select>
            
            <div id="videoContainer">
                <video id="video" autoplay playsinline></video>
                <canvas id="canvas"></canvas>
            </div>
            
            <button id="startBtn" onclick="startCamera()">📹 Start Camera</button>
            <button id="stopBtn" class="stop-btn" onclick="stopCamera()" style="display:none;">⏹ Stop Camera</button>
            
            <div class="stats-panel">
                <div class="stats-row">
                    <div class="stat-item">
                        <div class="stat-value stat-blue" id="totalSlots">0</div>
                        <div class="stat-label">Total Slots</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value stat-green" id="available">0</div>
                        <div class="stat-label">Available</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value stat-red" id="occupied">0</div>
                        <div class="stat-label">Occupied</div>
                    </div>
                </div>
                
                <div class="progress-bar">
                    <div class="progress-fill" id="progressBar" style="width: 0%"></div>
                </div>
                <div style="text-align: center; margin-top: 5px;">
                    <span id="occupancyPct">0</span>% Full
                </div>
                
                <div class="vehicle-counts">
                    <div class="vehicle-count">
                        <div class="vehicle-icon">🚗</div>
                        <div id="carCount">0</div>
                    </div>
                    <div class="vehicle-count">
                        <div class="vehicle-icon">🏍️</div>
                        <div id="bikeCount">0</div>
                    </div>
                    <div class="vehicle-count">
                        <div class="vehicle-icon">🚛</div>
                        <div id="truckCount">0</div>
                    </div>
                </div>
            </div>
            
            <div style="text-align: center; color: #9ca3af; font-size: 0.8rem;">
                FPS: <span id="fps">0</span> | Frames: <span id="frameCount">0</span>
            </div>
        </div>
        
        <script>
            let ws = null;
            let video, canvas, ctx;
            let streaming = false;
            let frameCount = 0;
            let lastFpsTime = Date.now();
            let fpsCount = 0;
            
            function updateStatus(status, text) {{
                const el = document.getElementById('status');
                el.className = 'status ' + status;
                el.textContent = text;
            }}
            
            async function startCamera() {{
                const parkingId = document.getElementById('parkingSelect').value;
                if (!parkingId) {{
                    alert('Please select a parking area');
                    return;
                }}
                
                video = document.getElementById('video');
                canvas = document.getElementById('canvas');
                ctx = canvas.getContext('2d');
                
                updateStatus('connecting', 'Connecting...');
                
                try {{
                    // Request camera
                    const stream = await navigator.mediaDevices.getUserMedia({{
                        video: {{ 
                            facingMode: 'environment',
                            width: {{ ideal: 1280 }},
                            height: {{ ideal: 720 }}
                        }}
                    }});
                    
                    video.srcObject = stream;
                    await video.play();
                    
                    // Set canvas size
                    canvas.width = video.videoWidth || 640;
                    canvas.height = video.videoHeight || 480;
                    
                    // Connect WebSocket
                    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
                    ws = new WebSocket(protocol + '//' + location.host + '/ws/camera/' + parkingId);
                    
                    ws.onopen = () => {{
                        updateStatus('connected', 'Connected - AI Active');
                        streaming = true;
                        document.getElementById('startBtn').style.display = 'none';
                        document.getElementById('stopBtn').style.display = 'block';
                        sendFrames();
                    }};
                    
                    ws.onmessage = (e) => {{
                        const data = JSON.parse(e.data);
                        if (data.stats) {{
                            updateStats(data.stats);
                        }}
                    }};
                    
                    ws.onclose = () => {{
                        updateStatus('disconnected', 'Disconnected');
                        stopCamera();
                    }};
                    
                    ws.onerror = (e) => {{
                        console.error('WebSocket error:', e);
                        updateStatus('disconnected', 'Connection Error');
                    }};
                    
                }} catch (err) {{
                    console.error('Camera error:', err);
                    alert('Camera access error: ' + err.message);
                    updateStatus('disconnected', 'Camera Error');
                }}
            }}
            
            function sendFrames() {{
                if (!streaming || !ws || ws.readyState !== WebSocket.OPEN) return;
                
                try {{
                    ctx.drawImage(video, 0, 0);
                    const imageData = canvas.toDataURL('image/jpeg', 0.8);
                    
                    ws.send(JSON.stringify({{
                        type: 'frame',
                        image: imageData
                    }}));
                    
                    frameCount++;
                    fpsCount++;
                    document.getElementById('frameCount').textContent = frameCount;
                    
                    // Calculate FPS
                    const now = Date.now();
                    if (now - lastFpsTime >= 1000) {{
                        document.getElementById('fps').textContent = fpsCount;
                        fpsCount = 0;
                        lastFpsTime = now;
                    }}
                }} catch (e) {{
                    console.error('Send error:', e);
                }}
                
                // Next frame
                setTimeout(sendFrames, 100); // ~10 FPS
            }}
            
            function updateStats(stats) {{
                document.getElementById('totalSlots').textContent = stats.total_slots || 0;
                document.getElementById('available').textContent = stats.available || 0;
                document.getElementById('occupied').textContent = stats.occupied || 0;
                document.getElementById('occupancyPct').textContent = stats.occupancy_rate || 0;
                document.getElementById('progressBar').style.width = (stats.occupancy_rate || 0) + '%';
                
                if (stats.vehicle_counts) {{
                    document.getElementById('carCount').textContent = stats.vehicle_counts.car || 0;
                    document.getElementById('bikeCount').textContent = stats.vehicle_counts.bike || 0;
                    document.getElementById('truckCount').textContent = stats.vehicle_counts.truck || 0;
                }}
                
                // Update AI badge
                document.getElementById('aiBadge').textContent = 
                    '🤖 ' + (stats.ai_method === 'yolov8' ? 'YOLOv8 AI' : 'OpenCV AI');
            }}
            
            function stopCamera() {{
                streaming = false;
                if (ws) ws.close();
                if (video && video.srcObject) {{
                    video.srcObject.getTracks().forEach(t => t.stop());
                }}
                document.getElementById('startBtn').style.display = 'block';
                document.getElementById('stopBtn').style.display = 'none';
                updateStatus('disconnected', 'Stopped');
            }}
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html)


# ==================== STARTUP ====================

@app.on_event("startup")
async def startup():
    """Initialize on startup"""
    global detector
    
    print("=" * 60)
    print("🚀 CityFlux Parking AI Server v3.0")
    print("=" * 60)
    
    # Load parking data
    load_parking_from_firebase()
    
    # Initialize AI detector
    detector = get_detector()
    
    print(f"🔥 Firebase: {'Connected' if firebase_initialized else 'Demo Mode'}")
    print(f"🅿️ Parking Areas: {len(parking_lots)}")
    print(f"🤖 AI: {'YOLOv8' if detector.use_yolo else 'OpenCV Fallback'}")
    print(f"📹 Camera Page: http://localhost:8000/camera/connect")
    print(f"📊 API Docs: http://localhost:8000/docs")
    print("=" * 60)


# ==================== MAIN ====================

if __name__ == "__main__":
    import uvicorn
    import sys
    
    use_https = "--https" in sys.argv or "-s" in sys.argv
    
    if use_https:
        # Generate SSL cert
        try:
            from cryptography import x509
            from cryptography.x509.oid import NameOID
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.backends import default_backend
            from cryptography.hazmat.primitives.asymmetric import rsa
            from cryptography.hazmat.primitives import serialization
            import datetime
            import ipaddress
            
            key_file = "key.pem"
            cert_file = "cert.pem"
            
            if not os.path.exists(key_file):
                print("🔐 Generating SSL certificate...")
                
                key = rsa.generate_private_key(
                    public_exponent=65537, key_size=2048, backend=default_backend()
                )
                
                subject = issuer = x509.Name([
                    x509.NameAttribute(NameOID.COUNTRY_NAME, "IN"),
                    x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Maharashtra"),
                    x509.NameAttribute(NameOID.ORGANIZATION_NAME, "CityFlux"),
                    x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
                ])
                
                cert = (
                    x509.CertificateBuilder()
                    .subject_name(subject)
                    .issuer_name(issuer)
                    .public_key(key.public_key())
                    .serial_number(x509.random_serial_number())
                    .not_valid_before(datetime.datetime.utcnow())
                    .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
                    .sign(key, hashes.SHA256(), default_backend())
                )
                
                with open(key_file, "wb") as f:
                    f.write(key.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.TraditionalOpenSSL,
                        encryption_algorithm=serialization.NoEncryption()
                    ))
                
                with open(cert_file, "wb") as f:
                    f.write(cert.public_bytes(serialization.Encoding.PEM))
                
                print("✅ SSL certificate generated")
            
            print("🔒 HTTPS Mode Enabled")
            print("⚠️  On phone, click 'Advanced' → 'Proceed' for self-signed cert")
            uvicorn.run(app, host="0.0.0.0", port=8000, 
                       ssl_keyfile=key_file, ssl_certfile=cert_file)
            
        except Exception as e:
            print(f"❌ HTTPS setup failed: {e}")
            print("   Running HTTP mode instead")
            uvicorn.run(app, host="0.0.0.0", port=8000)
    else:
        print("🌐 HTTP Mode")
        print("💡 For mobile camera, use: python main.py --https")
        uvicorn.run(app, host="0.0.0.0", port=8000)
