"use client";

import { useEffect, useState } from "react";
import { onAuthStateChanged } from "firebase/auth";
import { auth } from "../../services/firebase";
import { useRouter } from "next/navigation";

import Sidebar from "../components/Sidebar";
import AlertBroadcaster from "../components/AlertBroadcaster";
import AIChat from "../components/AIChat";
import ViolationsList from "../components/ViolationsList";

export default function AlertsPage(){

const [loading, setLoading] = useState(true);
const [activeTab, setActiveTab] = useState("violations"); // "violations" or "broadcast"
const router = useRouter();

useEffect(() => {
  const unsubscribe = onAuthStateChanged(auth, (user) => {
    if (!user) {
      router.push("/admin/login");
    } else {
      setLoading(false);
    }
  });
  return () => unsubscribe();
}, [router]);

if (loading) {
  return (
    <div className="flex items-center justify-center min-h-screen bg-gray-100">
      <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
    </div>
  );
}

return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">

<div className="mb-6">
  <h1 className="text-2xl font-bold text-gray-800 flex items-center gap-3">
    🚨 Violations & Alerts
    <span className="px-3 py-1 bg-red-100 text-red-600 text-sm font-medium rounded-full">
      AI Powered
    </span>
  </h1>
  <p className="text-gray-500">
    Automatic parking violations detected by AI camera system and emergency alert broadcasting
  </p>
</div>

{/* Tabs */}
<div className="flex gap-2 mb-6">
  <button
    onClick={() => setActiveTab("violations")}
    className={`px-4 py-2 rounded-lg font-medium transition ${
      activeTab === "violations"
        ? "bg-red-500 text-white"
        : "bg-white text-gray-600 hover:bg-gray-100 border"
    }`}
  >
    🚫 Parking Violations
  </button>
  <button
    onClick={() => setActiveTab("broadcast")}
    className={`px-4 py-2 rounded-lg font-medium transition ${
      activeTab === "broadcast"
        ? "bg-blue-500 text-white"
        : "bg-white text-gray-600 hover:bg-gray-100 border"
    }`}
  >
    📢 Alert Broadcasting
  </button>
</div>

{activeTab === "violations" ? (
  <ViolationsList />
) : (
  <AlertBroadcaster />
)}

</div>

<AIChat/>

</div>

)

}