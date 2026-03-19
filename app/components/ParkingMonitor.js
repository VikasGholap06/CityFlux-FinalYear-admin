"use client";

import { useEffect, useState } from "react";
import { ref, onValue } from "firebase/database";
import { realtimeDb } from "../../services/firebase";

export default function ParkingMonitor(){

  const [parking,setParking] = useState({});

  useEffect(()=>{

    const parkingRef = ref(realtimeDb,"parking_live");

    const unsubscribe = onValue(parkingRef,(snapshot)=>{

      const data = snapshot.val() || {};

      setParking(data);

    });

    return ()=>unsubscribe();

  },[]);

  const spots = Object.entries(parking);

  return(

    <div className="bg-white p-6 rounded-xl shadow">

      <h2 className="text-xl font-bold mb-4">
        Parking Live Status
      </h2>

      {spots.length === 0 && (
        <p className="text-gray-500">No parking data</p>
      )}

      {spots.map(([parkingId,spot])=>{

        const slots = spot.availableSlots;

        const color =
          slots === 0
            ? "text-red-500"
            : slots < 5
            ? "text-yellow-500"
            : "text-green-600";

        return(

          <div key={parkingId} className="flex justify-between py-2">

            <span>{parkingId}</span>

            <span className={color}>
              {slots} slots
            </span>

          </div>

        );

      })}

    </div>
  )
}