"use client";

import { useEffect, useState } from "react";
import { onAuthStateChanged } from "firebase/auth";
import { auth } from "../../services/firebase";
import { useRouter } from "next/navigation";

import Sidebar from "../components/Sidebar";
import AlertBroadcaster from "../components/AlertBroadcaster";
import AIChat from "../components/AIChat";

export default function AlertsPage(){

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

return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">

<div className="mb-6">
  <h1 className="text-2xl font-bold text-gray-800">
    🚨 Emergency Alert Broadcasting
  </h1>
  <p className="text-gray-500">
    Send push notifications to citizens and traffic police via Firebase Cloud Messaging
  </p>
</div>

<AlertBroadcaster/>

</div>

<AIChat/>

</div>

)

}