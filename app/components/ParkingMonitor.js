"use client";

import { useEffect, useState } from "react";
import { collection, onSnapshot } from "firebase/firestore";
import { db } from "../../services/firebase";
import { Car, ParkingCircle, RefreshCw } from "lucide-react";

export default function ParkingMonitor(){

  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Listen to Firestore parking collection (same as everywhere else)
    const unsubscribe = onSnapshot(collection(db, "parking"), (snapshot) => {
      const data = snapshot.docs.map(doc => ({
        id: doc.id,
        ...doc.data()
      }));
      setParkingAreas(data);
      setLoading(false);
    });

    return () => unsubscribe();
  }, []);

  // Calculate totals
  const totalSlots = parkingAreas.reduce((sum, area) => sum + (area.totalSlots || 0), 0);
  const totalAvailable = parkingAreas.reduce((sum, area) => sum + (area.availableSlots || 0), 0);
  const totalOccupied = totalSlots - totalAvailable;
  const overallOccupancy = totalSlots > 0 ? Math.round((totalOccupied / totalSlots) * 100) : 0;

  return(
    <div className="bg-white p-6 rounded-xl shadow-lg">
      <div className="flex items-center gap-3 mb-4">
        <ParkingCircle className="w-6 h-6 text-blue-600" />
        <h2 className="text-xl font-bold text-gray-800">
          Live Parking Status
        </h2>
        {loading && <RefreshCw className="w-4 h-4 animate-spin text-gray-400" />}
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-3 gap-3 mb-4 p-3 bg-gray-50 rounded-lg">
        <div className="text-center">
          <p className="text-2xl font-bold text-blue-600">{totalSlots}</p>
          <p className="text-xs text-gray-500">Total</p>
        </div>
        <div className="text-center">
          <p className="text-2xl font-bold text-green-600">{totalAvailable}</p>
          <p className="text-xs text-gray-500">Available</p>
        </div>
        <div className="text-center">
          <p className="text-2xl font-bold text-orange-600">{overallOccupancy}%</p>
          <p className="text-xs text-gray-500">Occupancy</p>
        </div>
      </div>

      {parkingAreas.length === 0 && !loading && (
        <p className="text-gray-500 text-center py-4">No parking areas added yet</p>
      )}

      <div className="space-y-2 max-h-64 overflow-y-auto">
        {parkingAreas.map((area) => {
          const occupancy = area.totalSlots > 0 
            ? Math.round(((area.totalSlots - area.availableSlots) / area.totalSlots) * 100)
            : 0;

          const statusColor =
            area.availableSlots === 0
              ? "text-red-500 bg-red-50"
              : area.availableSlots < 10
              ? "text-yellow-600 bg-yellow-50"
              : "text-green-600 bg-green-50";

          return(
            <div key={area.id} 
              className="flex justify-between items-center py-2 px-3 rounded-lg hover:bg-gray-50 transition border border-gray-100"
            >
              <div className="flex items-center gap-2">
                <Car className="w-4 h-4 text-gray-400" />
                <div>
                  <span className="font-medium text-gray-800">{area.address}</span>
                  {area.isLegal === false && (
                    <span className="ml-2 px-1.5 py-0.5 text-xs bg-red-100 text-red-600 rounded">
                      Illegal
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-3">
                <div className="text-right">
                  <span className={`px-2 py-1 rounded-full text-sm font-semibold ${statusColor}`}>
                    {area.availableSlots}/{area.totalSlots}
                  </span>
                </div>
                <div className="w-16 bg-gray-200 rounded-full h-2">
                  <div 
                    className={`h-2 rounded-full ${
                      occupancy > 80 ? 'bg-red-500' : occupancy > 50 ? 'bg-yellow-500' : 'bg-green-500'
                    }`}
                    style={{ width: `${occupancy}%` }}
                  ></div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  )
}