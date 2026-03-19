"use client";

import { useEffect, useState } from "react";
import { ref, onValue } from "firebase/database";
import { realtimeDb } from "../../services/firebase";
import { addParkingArea } from "../../services/parkingService";

export default function ParkingMonitor(){

  const [parking, setParking] = useState({});
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [location, setLocation] = useState("");
  const [totalSlots, setTotalSlots] = useState("");
  const [availableSlots, setAvailableSlots] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(()=>{

    const parkingRef = ref(realtimeDb,"parking_live");

    const unsubscribe = onValue(parkingRef,(snapshot)=>{

      const data = snapshot.val() || {};

      setParking(data);

    });

    return ()=>unsubscribe();

  },[]);

  async function handleAddParking(){

    if(!name || !totalSlots || !availableSlots){
      alert("Please fill all required fields");
      return;
    }

    const total = parseInt(totalSlots);
    const available = parseInt(availableSlots);

    if(isNaN(total) || isNaN(available) || total < 1 || available < 0){
      alert("Please enter valid slot numbers");
      return;
    }

    if(available > total){
      alert("Available slots cannot exceed total slots");
      return;
    }

    const parkingId = name.trim().toLowerCase().replace(/\s+/g,"_");

    if(parking[parkingId]){
      alert("A parking area with this name already exists. Please use a different name.");
      return;
    }

    try{

      setLoading(true);

      await addParkingArea(parkingId,{
        name: name.trim(),
        location: location.trim(),
        totalSlots: total,
        availableSlots: available
      });

      alert("Parking area added successfully");

      setName("");
      setLocation("");
      setTotalSlots("");
      setAvailableSlots("");
      setShowForm(false);

    }catch{
      alert("Failed to add parking area. Please try again.");
    }finally{
      setLoading(false);
    }

  }

  const spots = Object.entries(parking);

  return(

    <div className="bg-white p-6 rounded-xl shadow">

      <div className="flex justify-between items-center mb-4">

        <h2 className="text-xl font-bold">
          Parking Live Status
        </h2>

        <button
          onClick={()=>setShowForm(!showForm)}
          className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
        >
          {showForm ? "Cancel" : "+ Add Parking Area"}
        </button>

      </div>

      {showForm && (

        <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 mb-6">

          <h3 className="text-lg font-semibold mb-3">Add New Parking Area</h3>

          <input
            placeholder="Parking Area Name *"
            value={name}
            onChange={(e)=>setName(e.target.value)}
            className="w-full border p-2 mb-3 rounded"
          />

          <input
            placeholder="Location / Address"
            value={location}
            onChange={(e)=>setLocation(e.target.value)}
            className="w-full border p-2 mb-3 rounded"
          />

          <div className="flex gap-3">

            <input
              type="number"
              min="1"
              placeholder="Total Slots *"
              value={totalSlots}
              onChange={(e)=>setTotalSlots(e.target.value)}
              className="flex-1 border p-2 mb-3 rounded"
            />

            <input
              type="number"
              min="0"
              placeholder="Available Slots *"
              value={availableSlots}
              onChange={(e)=>setAvailableSlots(e.target.value)}
              className="flex-1 border p-2 mb-3 rounded"
            />

          </div>

          <button
            onClick={handleAddParking}
            disabled={loading}
            className="w-full bg-green-600 hover:bg-green-700 disabled:opacity-50 text-white p-2 rounded-lg font-medium transition-colors"
          >
            {loading ? "Adding..." : "Add Parking Area"}
          </button>

        </div>

      )}

      {spots.length === 0 && (
        <p className="text-gray-500">No parking data available</p>
      )}

      {spots.map(([parkingId,spot])=>{

        const slots = spot.availableSlots;
        const total = spot.totalSlots;

        const color =
          slots === 0
            ? "text-red-500"
            : slots < 5
            ? "text-yellow-500"
            : "text-green-600";

        return(

          <div key={parkingId} className="flex justify-between items-center border-b last:border-0 py-3">

            <div>
              <span className="font-medium">{spot.name || parkingId}</span>
              {spot.location && (
                <p className="text-sm text-gray-500">{spot.location}</p>
              )}
            </div>

            <div className="text-right">
              <span className={`font-semibold ${color}`}>
                {slots} slots available
              </span>
              {total !== null && total !== undefined && (
                <p className="text-sm text-gray-500">of {total} total</p>
              )}
            </div>

          </div>

        );

      })}

    </div>
  );
}