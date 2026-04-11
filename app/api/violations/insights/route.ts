import { NextRequest, NextResponse } from "next/server";
import { initializeApp, getApps } from "firebase/app";
import { getFirestore, collection, getDocs, limit, query, orderBy } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
  authDomain: "cityflux-1adab.firebaseapp.com",
  databaseURL: "https://cityflux-1adab-default-rtdb.firebaseio.com",
  projectId: "cityflux-1adab",
  storageBucket: "cityflux-1adab.firebasestorage.app",
  messagingSenderId: "738657526468",
  appId: "1:738657526468:web:aea89b584dcb4460d49f91"
};

const app = getApps().find((a) => a.name === "violations-insights-api") || initializeApp(firebaseConfig, "violations-insights-api");
const db = getFirestore(app);

export async function GET(_request: NextRequest) {
  try {
    const q = query(collection(db, "parking_violations"), orderBy("timestamp", "desc"), limit(500));
    const snapshot = await getDocs(q);
    const rows = snapshot.docs.map((d) => d.data() as any);

    const repeatOffenders: Record<string, number> = {};
    const zoneHeatmap: Record<string, number> = {};
    const appealCandidates: any[] = [];

    rows.forEach((row) => {
      const plate = String(row.normalizedPlate || row.vehicleNumber || row.vehicleInfo || "").toUpperCase();
      const zone = String(row.parkingAreaName || row.address || row.parkingAreaId || "Unknown");

      if (plate) repeatOffenders[plate] = (repeatOffenders[plate] || 0) + 1;
      zoneHeatmap[zone] = (zoneHeatmap[zone] || 0) + 1;

      if (row.status === "Active" && Number(row.fineAmount || 0) >= 1000) {
        appealCandidates.push({
          vehicleNumber: plate,
          zone,
          fineAmount: Number(row.fineAmount || 0),
          violationType: row.violationType || "unknown"
        });
      }
    });

    return NextResponse.json({
      success: true,
      repeatOffenders: Object.entries(repeatOffenders)
        .filter(([, count]) => count >= 2)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 20)
        .map(([vehicleNumber, count]) => ({ vehicleNumber, count })),
      zoneHeatmap: Object.entries(zoneHeatmap)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 30)
        .map(([zone, count]) => ({ zone, count })),
      appealCandidates: appealCandidates.slice(0, 30)
    });
  } catch (error: any) {
    return NextResponse.json(
      { success: false, error: error?.message || "Failed to generate violation insights" },
      { status: 500 }
    );
  }
}
