"use client";

import { useState, useEffect } from "react";
import Sidebar from "../components/Sidebar";
import TrafficCameraMonitor from "../components/TrafficCameraMonitor";
import AIChat from "../components/AIChat";
import { auth } from "../../services/firebase";
import { onAuthStateChanged } from "firebase/auth";
import { useRouter } from "next/navigation";

export default function TrafficCCTVPage() {
  const [loading, setLoading] = useState(true);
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
          <p className="mt-4 text-[#1e40af] font-semibold">Loading Traffic Cameras...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#f8fafc]">
      <Sidebar />
      
      <main className="flex-1 p-6">
        {/* Header */}
        <div className="mb-6 p-5 bg-white rounded-lg border border-[#e5e7eb]">
          <div className="flex items-center gap-3">
            <div className="w-1 h-10 bg-[#1e40af] rounded-full"></div>
            <div>
              <h1 className="text-xl font-bold text-[#1e40af] flex items-center gap-2">
                वाहतूक कॅमेरा • Traffic CCTV
                <span className="px-2 py-0.5 bg-red-100 text-red-700 text-xs font-semibold rounded animate-pulse">
                  LIVE
                </span>
              </h1>
              <p className="text-sm text-gray-500">
                Live traffic camera feeds with mobile camera connection
              </p>
            </div>
          </div>
        </div>

        {/* Traffic Camera Monitor */}
        <div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
          <TrafficCameraMonitor />
        </div>

        <AIChat />
      </main>
    </div>
  );
}
