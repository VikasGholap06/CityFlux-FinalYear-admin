"use client";

import { useState } from "react";

export default function AlertSender(){

  const [message,setMessage] = useState("");

  const sendAlert = ()=>{
    alert("Alert Sent: " + message)
  }

  return(

    <div className="bg-white p-6 rounded-xl shadow">

      <h2 className="text-xl font-bold mb-4">
        Broadcast Alert
      </h2>

      <input
        className="border p-2 w-full mb-3"
        placeholder="Enter alert message"
        onChange={(e)=>setMessage(e.target.value)}
      />

      <button className="glow-btn">
Send Alert
</button>

    </div>

  )
}