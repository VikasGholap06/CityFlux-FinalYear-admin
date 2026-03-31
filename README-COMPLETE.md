# 🏛️ CityFlux Admin - Smart City Command Center

**छत्रपती संभाजीनगर महानगरपालिका**  
*Chhatrapati Sambhajinagar Municipal Corporation*

A comprehensive Smart City Management System for real-time monitoring, citizen complaint management, traffic monitoring, parking management, and AI-powered assistance.

![Version](https://img.shields.io/badge/version-0.1.0-blue)
![Next.js](https://img.shields.io/badge/Next.js-16.2.0-black)
![Firebase](https://img.shields.io/badge/Firebase-12.10.0-orange)

---

## 📋 Table of Contents

1. [Features](#-features)
2. [Tech Stack](#-tech-stack)
3. [Installation](#-installation)
4. [Project Structure](#-project-structure)
5. [Functions & Components List](#-functions--components-list)
6. [API Services](#-api-services)
7. [Firebase Collections](#-firebase-collections)
8. [Usage Guide](#-usage-guide)
9. [UI Theme](#-ui-theme)

---

## ✨ Features

### 🔐 Authentication
- Admin login with Firebase Auth
- Role-based access control
- Session management

### 📊 Dashboard
- Real-time KPI cards (Total, Pending, In Progress, Resolved)
- Interactive charts and analytics
- Live data updates via Firestore listeners
- Professional government UI theme

### 🗺️ Smart City Map
- Interactive Leaflet map with OpenStreetMap
- Cluster markers for reports
- Color-coded by status (Orange/Blue/Green)
- Real-time location tracking

### 🚦 Traffic Monitoring
- Live traffic status on major roads
- HIGH/MEDIUM/LOW indicators
- Vehicle count per hour
- Trend analysis

### 🅿️ Parking Management
- Real-time parking availability
- Occupancy percentage tracking
- Legal/illegal marking
- City-wide overview

### 📍 Citizen Reports
- View all complaints
- Filter by status
- Update report status
- Search functionality
- Real-time sync

### 🤖 AI Assistant
- GPT-4 powered chatbot
- Context-aware responses
- Dashboard data integration
- Streaming responses

### 🚨 Alerts
- City-wide alert broadcast
- Emergency notifications
- Alert history
- Type classification

---

## 🛠️ Tech Stack

**Frontend:**
- Next.js 16.2.0 (Turbopack)
- React 19.2.3
- Tailwind CSS 4
- Lucide React (icons)
- Recharts 3.8.0 (charts)

**Backend:**
- Firebase 12.10.0
  - Authentication
  - Firestore Database
  - Storage
  - Cloud Messaging

**Mapping:**
- Leaflet 1.9.4
- React Leaflet 5.0.0
- React Leaflet Cluster 4.0.0

**AI:**
- OpenAI API 4.70.0 (GPT-4)

---

## 🚀 Installation

```bash
# Clone repository
git clone <repository-url>
cd cityflux-admin

# Install dependencies
npm install

# Setup environment variables
# Create .env.local with Firebase and OpenAI keys

# Run development server
npm run dev
```

**Environment Variables (.env.local):**
```env
NEXT_PUBLIC_FIREBASE_API_KEY=your_key
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=your_domain
NEXT_PUBLIC_FIREBASE_PROJECT_ID=your_project_id
NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET=your_bucket
NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID=your_sender_id
NEXT_PUBLIC_FIREBASE_APP_ID=your_app_id
OPENAI_API_KEY=your_openai_key
```

---

## 📁 Project Structure

```
cityflux-admin/
├── app/
│   ├── admin/login/page.js         # Admin login
│   ├── dashboard/page.js           # Main dashboard
│   ├── parking/page.js             # Parking management
│   ├── cameras/page.js             # CCTV cameras
│   ├── alerts/page.js              # Alert management
│   ├── reports/page.js             # Report management
│   ├── components/
│   │   ├── Sidebar.js              # Navigation
│   │   ├── CityMap.js              # Interactive map
│   │   ├── TrafficStatus.js        # Traffic widget
│   │   ├── ParkingMonitor.js       # Parking widget
│   │   ├── ReportsChart.js         # Analytics charts
│   │   ├── ReportsTable.js         # Reports table
│   │   ├── AlertSender.js          # Alert system
│   │   └── AIChat.js               # AI chatbot
│   ├── globals.css                 # Global styles
│   └── layout.tsx                  # Root layout
├── services/
│   ├── firebase.js                 # Firebase config
│   ├── reportService.js            # Report CRUD
│   ├── parkingService.js           # Parking CRUD
│   ├── alertService.js             # Alert service
│   └── aiService.js                # OpenAI integration
├── public/
│   └── logo.jpeg                   # Municipal logo
└── .env.local                      # Environment vars
```

---

## 🧩 Functions & Components List

### **1. Sidebar.js**
**Purpose:** Main navigation sidebar

**Functions:**
- Displays menu items with icons
- Highlights active route
- Shows tricolor strip
- System online indicator

**Menu Items:**
- Dashboard (नियंत्रण पटल)
- Parking (पार्किंग व्यवस्था)
- Live CCTV (थेट प्रसारण)
- Violations (उल्लंघन)
- Reports (तक्रारी)
- AI Assistant

---

### **2. CityMap.js**
**Purpose:** Interactive map for report visualization

**Functions:**
```javascript
// Get marker color by status
getMarkerColor(status) {
  return status === "Resolved" ? "green" 
       : status === "In Progress" ? "blue" 
       : "orange";
}

// Real-time report listener
listenReports((data) => {
  setReports(data.filter(r => r.location));
});
```

**Features:**
- OpenStreetMap tiles
- Marker clustering
- Color-coded markers
- Report popups
- Real-time updates

---

### **3. TrafficStatus.js**
**Purpose:** Traffic monitoring widget

**Functions:**
```javascript
// Get styling by traffic level
getLevelStyles(level) {
  const styles = {
    HIGH: { bg: "from-red-500 to-red-600", ... },
    MEDIUM: { bg: "from-amber-500 to-orange-500", ... },
    LOW: { bg: "from-green-500 to-emerald-500", ... }
  };
  return styles[level];
}

// Mock traffic data
const traffic = [
  { road: "NH-65", level: "HIGH", vehicles: 2450, trend: "up" },
  { road: "Station Road", level: "MEDIUM", vehicles: 1200, trend: "down" },
  ...
];
```

**Features:**
- 6 major roads monitoring
- Vehicle count per hour
- Trend indicators
- Traffic intensity bar
- Summary stats

---

### **4. ParkingMonitor.js**
**Purpose:** Parking availability monitoring

**Functions:**
```javascript
// Fetch parking areas
fetchParkingAreas() {
  const q = query(collection(db, "parkingAreas"));
  getDocs(q).then(snapshot => {
    const areas = snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data()
    }));
    setParkingAreas(areas);
  });
}

// Get occupancy color
getOccupancyColor(occupancy) {
  if (occupancy >= 80) return { bg: "from-red-500 to-red-600", ... };
  if (occupancy >= 50) return { bg: "from-amber-500 to-orange-500", ... };
  return { bg: "from-green-500 to-emerald-500", ... };
}

// Calculate totals
totalSlots = areas.reduce((sum, a) => sum + a.totalSlots, 0);
totalAvailable = areas.reduce((sum, a) => sum + a.availableSlots, 0);
overallOccupancy = ((totalSlots - totalAvailable) / totalSlots) * 100;
```

**Features:**
- City-wide parking stats
- Zone-wise availability
- Occupancy percentage
- Legal/illegal marking
- Real-time updates

---

### **5. ReportsChart.js**
**Purpose:** Interactive analytics dashboard

**Functions:**
```javascript
// Count by status
const pending = reports.filter(r => r.status === "Pending").length;
const progress = reports.filter(r => r.status === "In Progress").length;
const resolved = reports.filter(r => r.status === "Resolved").length;

// Category breakdown
const categoryData = reports.reduce((acc, report) => {
  const category = report.category || "Other";
  acc[category] = (acc[category] || 0) + 1;
  return acc;
}, {});

// Bar chart data
const barChartData = Object.entries(categoryData)
  .map(([name, value]) => ({ name, count: value }))
  .sort((a, b) => b.count - a.count)
  .slice(0, 6);

// Resolution rate
const resolutionRate = total > 0 ? Math.round((resolved / total) * 100) : 0;
```

**Features:**
- Overview tab: Pending/Progress/Resolved stats
- Categories tab: Bar chart by type
- Resolution rate indicator
- Hover effects
- Live analytics badge

---

### **6. ReportsTable.js**
**Purpose:** Report management table

**Functions:**
```javascript
// Filter reports
filterReports(status) {
  if (status === "All") return reports;
  return reports.filter(r => r.status === status);
}

// Update status
handleStatusChange(reportId, newStatus) {
  updateDoc(doc(db, "reports", reportId), {
    status: newStatus,
    updatedAt: new Date()
  });
}

// Format timestamp
formatDate(timestamp) {
  return timestamp?.toDate().toLocaleString('en-IN');
}
```

**Features:**
- List all reports
- Filter by status (All/Pending/Progress/Resolved)
- Search by description/address
- Update status dropdown
- Timestamp formatting
- Real-time sync

---

### **7. AlertSender.js**
**Purpose:** Alert broadcast system

**Functions:**
```javascript
// Send alert
sendAlert() {
  if (!title.trim() || !message.trim()) {
    alert("Please fill all fields");
    return;
  }
  
  addDoc(collection(db, "alerts"), {
    title,
    message,
    type: alertType, // emergency/info/warning
    sentBy: auth.currentUser.uid,
    sentAt: new Date(),
    status: "sent"
  });
  
  setTitle("");
  setMessage("");
  alert("Alert sent successfully!");
}

// Fetch alert history
listenAlerts((data) => {
  setAlerts(data);
});
```

**Features:**
- Alert type selection (Emergency/Info/Warning)
- Title and message input
- Send to Firestore
- Alert history display
- Timestamp tracking

---

### **8. AIChat.js**
**Purpose:** GPT-4 powered chatbot

**Functions:**
```javascript
// Send message
sendMessage() {
  const userMessage = { role: "user", content: input };
  setMessages(prev => [...prev, userMessage]);
  
  fetch("/api/ai", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message: input,
      context: {
        totalReports: reports.length,
        pendingReports: reports.filter(r => r.status === "Pending").length,
        ...dashboardStats
      }
    })
  }).then(response => {
    // Handle streaming response
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let aiResponse = "";
    
    reader.read().then(function processText({ done, value }) {
      if (done) return;
      aiResponse += decoder.decode(value);
      setMessages(prev => [...prev.slice(0, -1), {
        role: "assistant",
        content: aiResponse
      }]);
      return reader.read().then(processText);
    });
  });
}
```

**Features:**
- Streaming AI responses
- Context-aware replies
- Chat history
- Dashboard data integration
- Markdown rendering

---

## 🔌 API Services

### reportService.js
```javascript
// Real-time listener
export const listenReports = (callback) => {
  const q = query(collection(db, "reports"));
  return onSnapshot(q, (snapshot) => {
    const reports = snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data()
    }));
    callback(reports);
  });
};

// Get single report
export const getReportById = async (id) => {
  const docRef = doc(db, "reports", id);
  const docSnap = await getDoc(docRef);
  return docSnap.exists() ? { id: docSnap.id, ...docSnap.data() } : null;
};

// Update status
export const updateReportStatus = async (id, status) => {
  await updateDoc(doc(db, "reports", id), {
    status,
    updatedAt: new Date()
  });
};

// Delete report
export const deleteReport = async (id) => {
  await deleteDoc(doc(db, "reports", id));
};
```

### parkingService.js
```javascript
// Real-time listener
export const listenParkingAreas = (callback) => {
  const q = query(collection(db, "parkingAreas"));
  return onSnapshot(q, (snapshot) => {
    const areas = snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data()
    }));
    callback(areas);
  });
};

// Add parking area
export const addParkingArea = async (data) => {
  await addDoc(collection(db, "parkingAreas"), {
    ...data,
    createdAt: new Date()
  });
};

// Update parking area
export const updateParkingArea = async (id, data) => {
  await updateDoc(doc(db, "parkingAreas", id), {
    ...data,
    updatedAt: new Date()
  });
};
```

### alertService.js
```javascript
// Send alert
export const sendAlert = async (alertData) => {
  await addDoc(collection(db, "alerts"), {
    ...alertData,
    sentAt: new Date(),
    status: "sent"
  });
};

// Get alerts
export const getAlerts = async () => {
  const q = query(
    collection(db, "alerts"),
    orderBy("sentAt", "desc"),
    limit(10)
  );
  const snapshot = await getDocs(q);
  return snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
};
```

---

## 🗄️ Firebase Collections

### users
```javascript
{
  uid: "firebase_uid",
  email: "admin@cityflux.com",
  name: "Pathan huzaifkhan",
  role: "admin",
  createdAt: Timestamp
}
```

### reports
```javascript
{
  id: "auto_generated",
  category: "Traffic",
  description: "Road damaged",
  location: { lat: 19.876, lng: 75.343 },
  address: "Station Road",
  images: ["url1", "url2"],
  status: "Pending" | "In Progress" | "Resolved",
  userId: "user_id",
  userName: "User Name",
  createdAt: Timestamp,
  updatedAt: Timestamp
}
```

### parkingAreas
```javascript
{
  id: "auto_generated",
  address: "Station Road Parking",
  location: { lat: 19.876, lng: 75.343 },
  totalSlots: 100,
  availableSlots: 45,
  isLegal: true,
  createdAt: Timestamp
}
```

### alerts
```javascript
{
  id: "auto_generated",
  title: "Emergency Alert",
  message: "Heavy rain expected",
  type: "emergency" | "info" | "warning",
  sentBy: "admin_uid",
  sentAt: Timestamp
}
```

---

## 📱 Usage Guide

### Admin Login
1. Go to `/admin/login`
2. Enter email and password
3. System checks `role === "admin"`
4. Redirects to dashboard

### Managing Reports
1. View reports in Dashboard or Reports page
2. Filter by status (All/Pending/Progress/Resolved)
3. Search by description/address
4. Update status from dropdown
5. Changes sync in real-time

### Monitoring Traffic
1. Dashboard shows Traffic Status widget
2. View 6 major roads with congestion levels
3. HIGH (red), MEDIUM (yellow), LOW (green)
4. Vehicle count and trends

### Parking Management
1. Go to Parking page
2. View city-wide stats
3. Add new parking areas
4. Update available slots
5. Mark as legal/illegal

### Sending Alerts
1. Go to Alerts page
2. Select type (Emergency/Info/Warning)
3. Enter title and message
4. Click "Send Alert"
5. View alert history

### AI Assistant
1. Click AI Assistant in sidebar
2. Ask questions about city management
3. AI uses real dashboard data
4. Get insights and recommendations

---

## 🎨 UI Theme

### Colors
```css
/* Primary */
--primary-blue: #1e40af;
--primary-blue-light: #3b82f6;

/* Government Colors */
--saffron: #FF9933;
--green: #138808;
--white: #ffffff;

/* Dark Backgrounds */
--dark-blue: #0a1628;
--dark-blue-mid: #0d1d35;
```

### Typography
- **Font:** Inter, Arial, Helvetica
- **Weights:** 500 (medium), 600 (semibold), 700 (bold), 800 (extrabold)
- **Text Shadow:** For visibility on gradients

### Design Elements
- Tricolor strip (Orange-White-Green)
- Gradient cards
- Glass effect buttons
- Hover animations
- Professional government theme

---

## 📜 Scripts

```bash
npm run dev      # Development server
npm run build    # Production build
npm start        # Start production
npm run lint     # Run ESLint
npm run setup    # Setup project
```

---

## 📞 Support

**Email:** support@cityflux.com  
**Office:** Chhatrapati Sambhajinagar Municipal Corporation  
**Address:** Kranti Chowk, Aurangabad, Maharashtra 431001

---

## 🙏 Acknowledgments

- Maharashtra State Government
- Chhatrapati Sambhajinagar Municipal Corporation
- Smart Cities Mission, Government of India
- Open source contributors

---

**Made with ❤️ for Smart Chhatrapati Sambhajinagar**

*छत्रपती संभाजीनगर महानगरपालिका* 🇮🇳
