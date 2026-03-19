"use client";

import { useEffect, useState } from "react";
import { ref, onValue } from "firebase/database";
import { realtimeDb } from "../../services/firebase";
import { listenParkingAreas } from "../../services/parkingService";

export default function ParkingMonitor(){

  const [parking,setParking] = useState({});
  const [areas, setAreas] = useState({});

  useEffect(()=>{

    const parkingRef = ref(realtimeDb,"parking_live");

    const unsubscribeLive = onValue(parkingRef,(snapshot)=>{

      const data = snapshot.val() || {};

      setParking(data);

    });

    const unsubscribeAreas = listenParkingAreas(setAreas);

    return ()=>{
      unsubscribeLive();
      unsubscribeAreas();
    };

  },[]);

  const spots = Object.entries(parking);
  const areaEntries = Object.entries(areas);

  return(

    <div className="flex flex-col gap-6">

      {/* Live Sensor Status */}
      <div className="bg-white p-6 rounded-xl shadow">

        <h2 className="text-xl font-bold mb-4">
          Parking Live Status
        </h2>

        {spots.length === 0 && (
          <p className="text-gray-500">No live sensor data</p>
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

            <div key={parkingId} className="flex justify-between py-2 border-b last:border-0">

              <span className="font-medium">{parkingId}</span>

              <span className={color}>
                {slots} slots available
              </span>

            </div>

          );

        })}

      </div>

      {/* Managed Parking Areas */}
      <div className="bg-white p-6 rounded-xl shadow">

        <h2 className="text-xl font-bold mb-4">
          Managed Parking Areas
        </h2>

        {areaEntries.length === 0 && (
          <p className="text-gray-500">No parking areas added yet</p>
        )}

        {areaEntries.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="bg-gray-50 text-gray-600 uppercase text-xs">
                  <th className="px-4 py-2 rounded-tl-lg">Name</th>
                  <th className="px-4 py-2">Location</th>
                  <th className="px-4 py-2 text-center">Total Slots</th>
                  <th className="px-4 py-2 text-center rounded-tr-lg">Available</th>
                </tr>
              </thead>
              <tbody>
                {areaEntries.map(([id, area]) => {

                  const availabilityPct = area.totalSlots > 0
                    ? Math.round((area.availableSlots / area.totalSlots) * 100)
                    : 0;

                  const statusColor =
                    area.availableSlots === 0
                      ? "text-red-500"
                      : area.availableSlots < area.totalSlots * 0.2
                      ? "text-yellow-500"
                      : "text-green-600";

                  return (
                    <tr key={id} className="border-b last:border-0 hover:bg-gray-50">
                      <td className="px-4 py-3 font-medium">{area.name}</td>
                      <td className="px-4 py-3 text-gray-500">{area.location}</td>
                      <td className="px-4 py-3 text-center">{area.totalSlots}</td>
                      <td className={`px-4 py-3 text-center font-semibold ${statusColor}`}>
                        {area.availableSlots}
                        <span className="text-gray-400 font-normal ml-1">({availabilityPct}%)</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

      </div>

    </div>
  )
}