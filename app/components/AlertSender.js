"use client";

import { useState } from "react";

export default function AlertSender(){

  const [message,setMessage] = useState("");

  const sendAlert = ()=>{
    alert("Alert Sent: " + message)
  }

  return(

    <div className="bg-white p-6 rounded-xl shadow-sm">

      <h2 className="text-xl font-bold mb-4 text-[#1e40af]">
        Broadcast Alert
      </h2>

      <input
        className="border-2 border-gray-200 p-3 w-full mb-4 rounded-xl focus:border-blue-500 focus:ring-2 focus:ring-blue-200 outline-none transition font-medium text-gray-800 placeholder:text-gray-400"
        placeholder="Enter alert message"
        onChange={(e)=>setMessage(e.target.value)}
      />

      <button className="glow-btn w-full">
        Send Alert
      </button>

    </div>

  )
}