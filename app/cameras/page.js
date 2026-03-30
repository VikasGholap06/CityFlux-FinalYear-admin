"use client";

import { useState, useEffect } from "react";
import Sidebar from "../components/Sidebar";
import CameraMonitor from "../components/CameraMonitor";
import AIChat from "../components/AIChat";
import { auth } from "../../services/firebase";
import { onAuthStateChanged } from "firebase/auth";
import { useRouter } from "next/navigation";

export default function CamerasPage() {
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
      <div className="flex items-center justify-center min-h-screen bg-gray-100">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-gray-100">
      <Sidebar />
      
      <main className="flex-1 p-6">
        {/* Header */}
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-800">
            🅿 Parking Area Live Cameras
          </h1>
          <p className="text-gray-500">
            Live camera feeds from parking areas with AI-powered vehicle detection
          </p>
        </div>

        {/* Camera Monitor Component */}
        <CameraMonitor />

        {/* AI Chat */}
        <AIChat />
      </main>
    </div>
  );
}
