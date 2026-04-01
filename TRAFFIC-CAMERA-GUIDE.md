# 🚦 Traffic Camera System - User Guide

Complete guide for setting up and using the Traffic Camera Live Streaming system in CityFlux Admin Dashboard.

## 📋 Overview

The Traffic Camera system allows you to:
- Add traffic cameras to Firebase database
- Select camera locations on a map
- Connect mobile phone cameras for live streaming
- View real-time traffic feeds on the admin dashboard
- Monitor multiple traffic cameras simultaneously

## 🚀 Setup Instructions

### 1. Start the Python Server

The Python server handles camera streaming and WebSocket connections.

```bash
# Navigate to python-server directory
cd python-server

# Start the server
python server.py
```

**Expected Output:**
```
🚀 CityFlux AI Server v3.0 starting...
🌐 Server URL: https://192.168.x.x:8000
📱 Mobile Camera (Parking): https://192.168.x.x:8000/camera
📱 Mobile Camera (Traffic): https://192.168.x.x:8000/traffic
```

### 2. Start the Next.js Admin Dashboard

```bash
# In project root directory
npm run dev
```

Access dashboard at: `http://localhost:3000`

### 3. Deploy Firebase Rules

Make sure your Firebase security rules allow traffic camera access:

```bash
firebase deploy --only firestore:rules
```

## 📱 How to Use Traffic Cameras

### Step 1: Add Traffic Cameras in Dashboard

1. Open the admin dashboard
2. Navigate to **Traffic CCTV** tab in the sidebar
3. Click **"Add Camera"** button
4. Fill in camera details:
   - **Camera Name**: e.g., "Main Intersection"
   - **Location**: e.g., "Downtown Junction"
   - **Description**: Optional details
5. **Select location on map**:
   - Search for location using search box
   - Click on search results to set coordinates
   - OR manually enter latitude/longitude
6. Click **"Save Camera"**

### Step 2: Connect Mobile Phone to Stream

#### On Your Mobile Phone:

1. **Connect to Same WiFi** as the PC running Python server

2. **Open Mobile Browser** (Chrome, Safari, Firefox)

3. **Navigate to Traffic Camera URL**:
   ```
   https://<YOUR_PC_IP>:8000/traffic
   ```
   
   **Example:**
   ```
   https://192.168.1.100:8000/traffic
   ```

4. **Accept SSL Certificate Warning**:
   - Tap "Advanced"
   - Tap "Proceed" or "Accept Risk"
   - This is safe - it's your local server

5. **Select Traffic Camera**:
   - Dropdown will show all cameras from Firebase
   - Select the camera you want to stream from

6. **Grant Camera Permission**:
   - Tap "Start Camera"
   - Allow browser to access camera when prompted

7. **Start Streaming**:
   - Camera will connect automatically
   - You'll see "🔴 LIVE" indicator
   - Feed starts broadcasting to dashboard

### Step 3: View Live Feed on Dashboard

#### On Admin Dashboard:

1. Navigate to **Traffic CCTV** tab
2. You'll see all added cameras in a grid
3. **Connected cameras** show:
   - 🔴 **LIVE** badge (red, pulsing)
   - Real-time video stream
   - Green "Connected" status indicator
4. Click on any camera card to view fullscreen

## 📊 Dashboard Features

### Stats Overview

- **Total Cameras**: Number of cameras added
- **Active Cameras**: Cameras currently streaming
- **Server Status**: WebSocket connection status (Green = Connected)

### Camera Cards

Each camera card shows:
- Live video feed (when connected)
- Camera name and location
- Coordinates (latitude, longitude)
- Connection status
- Edit and Delete buttons

### Fullscreen View

Click any camera to open fullscreen modal:
- Large view of live stream
- Camera details
- Close with X button

## 🔧 Troubleshooting

### Camera Not Showing in Mobile Dropdown

**Solution:**
1. Check Firebase rules are deployed
2. Refresh mobile page
3. Check browser console for errors
4. Verify camera was saved to Firebase (check in dashboard)

### "Connection Error" on Mobile

**Solution:**
1. Verify mobile is on same WiFi as PC
2. Check Python server is running
3. Try using PC's local IP address
4. Disable any VPN or firewall blocking port 8000

### Stream Not Showing in Dashboard

**Solution:**
1. Check WebSocket connection (should show "Connected" in green)
2. Verify mobile camera is actually streaming (check LIVE indicator)
3. Refresh dashboard page
4. Check browser console for errors

### SSL Certificate Warning

**Normal:** The Python server uses self-signed certificate for HTTPS/WSS
**Solution:** Accept the certificate warning - it's safe for local network

### Firebase Permission Denied

**Solution:**
1. Make sure you're logged in to admin dashboard
2. Deploy firestore rules: `firebase deploy --only firestore:rules`
3. Check firestore.rules has traffic-cameras collection defined

## 📂 System Architecture

```
┌─────────────┐
│   Mobile    │ ──── Camera Feed ────► 
│   Phone     │                        │
└─────────────┘                        │
                                       ▼
                              ┌──────────────┐
                              │   Python     │
                              │   Server     │
                              │  (port 8000) │
                              └──────────────┘
                                       │
                                       │ WebSocket
                                       ▼
┌─────────────┐              ┌──────────────┐
│   Admin     │ ◄────────────┤   Firebase   │
│  Dashboard  │              │   Firestore  │
│(localhost:3000)            └──────────────┘
└─────────────┘
```

### Data Flow:

1. **Mobile** → Sends video frames via WebSocket to Python Server
2. **Python Server** → Stores frames, broadcasts to dashboard via WebSocket
3. **Dashboard** → Receives frames, displays live stream
4. **Firebase** → Stores camera metadata (name, location, coordinates)

## 🎯 URL Quick Reference

| Purpose | URL |
|---------|-----|
| Python Server Home | `https://<PC_IP>:8000` |
| Mobile Parking Camera | `https://<PC_IP>:8000/camera` |
| Mobile Traffic Camera | `https://<PC_IP>:8000/traffic` |
| Admin Dashboard | `http://localhost:3000` |
| Traffic CCTV Page | `http://localhost:3000/traffic-cctv` |
| API Documentation | `https://<PC_IP>:8000/docs` |

## ⚡ Tips for Best Performance

1. **Good WiFi Connection**: Ensure stable WiFi for smooth streaming
2. **Multiple Cameras**: System supports unlimited simultaneous cameras
3. **Mobile Browser**: Chrome/Safari recommended for best compatibility
4. **Keep Screen Active**: Prevent phone from sleeping during streaming
5. **Rear Camera**: Use environment-facing camera for better quality

## 🔒 Security Notes

- Server uses HTTPS/WSS for secure communication
- Self-signed certificate for local network only
- Firebase rules restrict write access to admins only
- All traffic cameras visible to authenticated users

## 📞 Support

If you encounter issues:
1. Check server logs in terminal
2. Check browser console (F12)
3. Verify network connectivity
4. Restart Python server if needed
5. Clear browser cache and reload

---

**Version:** 3.0  
**Last Updated:** 2024  
**System:** CityFlux Admin Dashboard - Traffic Camera Module
