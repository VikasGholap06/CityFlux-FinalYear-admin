"use client";

import { useEffect, useState } from "react";
import { onAuthStateChanged } from "firebase/auth";
import { auth } from "../../services/firebase";
import { useRouter } from "next/navigation";

import Sidebar from "../components/Sidebar";
import AlertBroadcaster from "../components/AlertBroadcaster";
import AIChat from "../components/AIChat";
import ViolationsList from "../components/ViolationsList";
import { usePersistentState } from "../components/usePersistentState";

export default function AlertsPage(){

const [loading, setLoading] = useState(true);
const [activeTab, setActiveTab] = usePersistentState("alerts.activeTab", "violations");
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
    <div className="flex items-center justify-center min-h-screen bg-[#f8fafc]">
      <div className="text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-[#1e40af] border-t-transparent mx-auto"></div>
        <p className="mt-4 text-[#1e40af] font-semibold">Loading...</p>
      </div>
    </div>
  );
}

return(

<div className="flex min-h-screen bg-[#f8fafc]">

<Sidebar/>

<div className="flex-1 p-6">

{/* Header */}
<div className="mb-6 p-5 bg-white rounded-lg border border-[#e5e7eb]">
  <div className="flex items-center gap-3">
    <div className="w-1 h-10 bg-red-500 rounded-full"></div>
    <div>
      <h1 className="text-xl font-bold text-[#1e40af] flex items-center gap-2">
        उल्लंघन आणि सूचना • Violations & Alerts
        <span className="px-2 py-0.5 bg-red-100 text-red-700 text-xs font-semibold rounded">
          AI Powered
        </span>
      </h1>
      <p className="text-sm text-gray-500">
        Automatic parking violations detected by AI camera system and emergency alert broadcasting
      </p>
    </div>
  </div>
</div>

{/* Tabs */}
<div className="flex gap-2 mb-5">
  <button
    onClick={() => setActiveTab("violations")}
    className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all border ${
      activeTab === "violations"
        ? "bg-red-500 text-white border-red-500"
        : "bg-white text-gray-700 border-[#e5e7eb] hover:bg-gray-50"
    }`}
  >
    🚫 Parking Violations
  </button>
  <button
    onClick={() => setActiveTab("broadcast")}
    className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all border ${
      activeTab === "broadcast"
        ? "bg-[#1e40af] text-white border-[#1e40af]"
        : "bg-white text-gray-700 border-[#e5e7eb] hover:bg-gray-50"
    }`}
  >
    📢 Alert Broadcasting
  </button>
</div>

<div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
  {activeTab === "violations" ? (
    <ViolationsList />
  ) : (
    <AlertBroadcaster />
  )}
</div>

</div>

<AIChat/>

</div>

)

}
