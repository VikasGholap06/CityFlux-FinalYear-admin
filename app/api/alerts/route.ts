import { NextRequest, NextResponse } from "next/server";
import { initializeApp, getApps } from "firebase/app";
import { getFirestore, collection, addDoc, getDocs, orderBy, query, limit } from "firebase/firestore";

// Firebase config (same as client)
const firebaseConfig = {
  apiKey: "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
  authDomain: "cityflux-1adab.firebaseapp.com",
  databaseURL: "https://cityflux-1adab-default-rtdb.firebaseio.com",
  projectId: "cityflux-1adab",
  storageBucket: "cityflux-1adab.firebasestorage.app",
  messagingSenderId: "738657526468",
  appId: "1:738657526468:web:aea89b584dcb4460d49f91"
};

// Initialize Firebase
const app = getApps().length === 0 ? initializeApp(firebaseConfig) : getApps()[0];
const db = getFirestore(app);

export async function POST(request: NextRequest) {
  try {
    const { title, message, priority, target, location } = await request.json();

    if (!title || !message || !priority || !target) {
      return NextResponse.json(
        { error: "Missing required fields: title, message, priority, target" },
        { status: 400 }
      );
    }

    const alertData = {
      title,
      message,
      priority,
      target,
      location: location || null,
      createdAt: new Date().toISOString(),
      status: "sent",
      sentBy: "Admin Dashboard"
    };

    // Save to Firebase Firestore
    const alertRef = await addDoc(collection(db, "alerts"), alertData);

    console.log(`🚨 Alert saved to Firebase with ID: ${alertRef.id}`);

    return NextResponse.json({
      success: true,
      alertId: alertRef.id,
      message: `Alert broadcasted to ${target} and saved to Firebase`,
      data: { id: alertRef.id, ...alertData },
    });
  } catch (error: any) {
    console.error("Alert API Error:", error);
    return NextResponse.json(
      { error: error.message || "Failed to send alert", success: false },
      { status: 500 }
    );
  }
}

export async function GET() {
  try {
    // Fetch alerts from Firebase Firestore
    const alertsQuery = query(
      collection(db, "alerts"),
      orderBy("createdAt", "desc"),
      limit(50)
    );
    
    const snapshot = await getDocs(alertsQuery);
    const alerts = snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data()
    }));

    return NextResponse.json({ 
      success: true, 
      alerts,
      source: "Firebase Firestore"
    });
  } catch (error: any) {
    console.error("Get Alerts Error:", error);
    return NextResponse.json(
      { error: error.message || "Failed to fetch alerts", success: false },
      { status: 500 }
    );
  }
}
