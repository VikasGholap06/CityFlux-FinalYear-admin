import { NextRequest, NextResponse } from "next/server";
import { initializeApp, getApps } from "firebase/app";
import {
  getFirestore,
  collection,
  getDocs,
  query,
  where,
  limit,
  orderBy
} from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
  authDomain: "cityflux-1adab.firebaseapp.com",
  databaseURL: "https://cityflux-1adab-default-rtdb.firebaseio.com",
  projectId: "cityflux-1adab",
  storageBucket: "cityflux-1adab.firebasestorage.app",
  messagingSenderId: "738657526468",
  appId: "1:738657526468:web:aea89b584dcb4460d49f91"
};

const app = getApps().find((a) => a.name === "violations-reminders-api") || initializeApp(firebaseConfig, "violations-reminders-api");
const db = getFirestore(app);

export async function GET(_request: NextRequest) {
  try {
    const q = query(
      collection(db, "parking_violations"),
      where("status", "==", "Active"),
      orderBy("timestamp", "desc"),
      limit(200)
    );
    const snapshot = await getDocs(q);
    const now = new Date();
    const candidates = snapshot.docs
      .map((d) => ({ id: d.id, ...d.data() }))
      .filter((v: any) => v?.ownerPhone && v?.dueAt)
      .filter((v: any) => new Date(v.dueAt).getTime() < now.getTime());

    return NextResponse.json({
      success: true,
      remindersReady: candidates.length,
      violations: candidates.map((v: any) => ({
        id: v.id,
        vehicleNumber: v.vehicleNumber || v.vehicleInfo || "",
        ownerPhone: v.ownerPhone,
        fineAmount: v.fineAmount || 0,
        dueAt: v.dueAt,
        parkingAreaName: v.parkingAreaName || v.address || ""
      }))
    });
  } catch (error: any) {
    return NextResponse.json(
      { success: false, error: error?.message || "Failed to generate reminders list" },
      { status: 500 }
    );
  }
}
