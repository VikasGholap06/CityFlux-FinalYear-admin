import { NextRequest, NextResponse } from "next/server";
import { initializeApp, getApps } from "firebase/app";
import {
  getFirestore,
  addDoc,
  collection,
  doc,
  updateDoc,
  serverTimestamp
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

const app = getApps().find((a) => a.name === "violations-notify-api") || initializeApp(firebaseConfig, "violations-notify-api");
const db = getFirestore(app);

function buildViolationMessage({
  vehicleNumber,
  parkingAreaName,
  fineAmount,
  dueAt
}: {
  vehicleNumber: string;
  parkingAreaName: string;
  fineAmount: number;
  dueAt?: string | null;
}) {
  const dueText = dueAt ? ` Pay by ${new Date(dueAt).toLocaleString()}.` : "";
  return `Parking violation issued for vehicle ${vehicleNumber} at ${parkingAreaName}. Fine: INR ${fineAmount}.${dueText} - CityFlux Admin`;
}

async function sendSmsWithProvider(phone: string, message: string) {
  const providerUrl = process.env.SMS_PROVIDER_URL;
  const providerApiKey = process.env.SMS_PROVIDER_API_KEY;
  const senderId = process.env.SMS_SENDER_ID || "CITYFX";

  if (!providerUrl || !providerApiKey) {
    return {
      ok: false,
      provider: "none",
      response: "SMS provider is not configured. Set SMS_PROVIDER_URL and SMS_PROVIDER_API_KEY."
    };
  }

  const response = await fetch(providerUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${providerApiKey}`
    },
    body: JSON.stringify({
      phone,
      message,
      senderId
    })
  });

  const responseText = await response.text();
  return {
    ok: response.ok,
    provider: "custom-http",
    response: responseText.slice(0, 800)
  };
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const violationId = String(body?.violationId || "");
    const phone = String(body?.phone || "");
    const vehicleNumber = String(body?.vehicleNumber || "").toUpperCase();
    const parkingAreaName = String(body?.parkingAreaName || "Parking Zone");
    const fineAmount = Number(body?.fineAmount || 0);
    const dueAt = body?.dueAt ? String(body.dueAt) : null;
    const channel = String(body?.channel || "sms");

    if (!violationId || !phone || !vehicleNumber || !fineAmount) {
      return NextResponse.json(
        { success: false, error: "Missing required fields: violationId, phone, vehicleNumber, fineAmount" },
        { status: 400 }
      );
    }

    const message = buildViolationMessage({
      vehicleNumber,
      parkingAreaName,
      fineAmount,
      dueAt
    });

    const delivery = await sendSmsWithProvider(phone, message);

    await addDoc(collection(db, "violation_notifications"), {
      violationId,
      channel,
      phone,
      message,
      provider: delivery.provider,
      status: delivery.ok ? "sent" : "failed",
      providerResponse: delivery.response,
      createdAt: serverTimestamp()
    });

    await updateDoc(doc(db, "parking_violations", violationId), {
      notificationStatus: delivery.ok ? "sent" : "failed",
      notificationAttempts: Number(body?.attempts || 0) + 1,
      notificationLastAttemptAt: serverTimestamp(),
      notificationLastResponse: delivery.response.slice(0, 500),
      updatedAt: serverTimestamp()
    });

    return NextResponse.json({
      success: delivery.ok,
      message: delivery.ok ? "Violation SMS sent" : "Violation created but SMS failed",
      provider: delivery.provider
    });
  } catch (error: any) {
    return NextResponse.json(
      { success: false, error: error?.message || "Failed to send violation notification" },
      { status: 500 }
    );
  }
}
