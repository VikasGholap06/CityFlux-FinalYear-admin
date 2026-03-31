"use client";

import { useEffect, useState } from "react";
import { collection, onSnapshot } from "firebase/firestore";
import { db } from "../../services/firebase";
import { Car, ParkingCircle, RefreshCw, MapPin, TrendingUp, AlertTriangle } from "lucide-react";

export default function ParkingMonitor(){

  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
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

  const getOccupancyColor = (occupancy) => {
    if (occupancy > 80) return { bg: "from-red-500 to-red-600", bar: "bg-red-500", text: "text-red-600" };
    if (occupancy > 50) return { bg: "from-amber-500 to-orange-500", bar: "bg-amber-500", text: "text-amber-600" };
    return { bg: "from-emerald-500 to-green-500", bar: "bg-green-500", text: "text-green-600" };
  };

  const overallColors = getOccupancyColor(overallOccupancy);

  return(
    <div className="space-y-4">
      
      {/* Summary Stats - Enhanced */}
      <div className="grid grid-cols-3 gap-3">
        <div className="p-4 bg-gradient-to-br from-[#1e40af] to-[#3b82f6] rounded-xl text-center shadow-lg">
          <p className="text-2xl font-extrabold text-white" style={{textShadow: '1px 1px 3px rgba(0,0,0,0.3)'}}>{totalSlots}</p>
          <p className="text-[10px] text-white font-bold mt-1">TOTAL SLOTS</p>
        </div>
        <div className="p-4 bg-gradient-to-br from-emerald-500 to-green-500 rounded-xl text-center shadow-lg">
          <p className="text-2xl font-extrabold text-white" style={{textShadow: '1px 1px 3px rgba(0,0,0,0.3)'}}>{totalAvailable}</p>
          <p className="text-[10px] text-white font-bold mt-1">AVAILABLE</p>
        </div>
        <div className={`p-4 bg-gradient-to-br ${overallColors.bg} rounded-xl text-center shadow-lg`}>
          <p className="text-2xl font-extrabold text-white" style={{textShadow: '1px 1px 3px rgba(0,0,0,0.3)'}}>{overallOccupancy}%</p>
          <p className="text-[10px] text-white font-bold mt-1">OCCUPANCY</p>
        </div>
      </div>

      {/* Occupancy Progress Bar */}
      <div className="p-3 bg-blue-100 rounded-xl border border-blue-300">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-bold text-[#0f172a]">City-wide Occupancy</span>
          <span className={`text-xs font-extrabold ${overallColors.text}`}>{overallOccupancy}%</span>
        </div>
        <div className="h-3 bg-gray-200 rounded-full overflow-hidden">
          <div 
            className={`h-full ${overallColors.bar} rounded-full transition-all duration-500`}
            style={{ width: `${overallOccupancy}%` }}
          ></div>
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-4">
          <RefreshCw className="w-5 h-5 animate-spin text-[#1e40af]" />
          <span className="ml-2 text-sm text-[#0f172a] font-bold">Loading...</span>
        </div>
      )}

      {parkingAreas.length === 0 && !loading && (
        <div className="flex flex-col items-center justify-center py-6 text-[#1e40af]">
          <ParkingCircle className="w-12 h-12 mb-2" />
          <p className="font-bold text-[#0f172a]">No parking areas configured</p>
          <p className="text-xs text-[#1e40af] font-bold">Add parking areas from the Parking section</p>
        </div>
      )}

      {/* Parking Areas List */}
      <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
        {parkingAreas.map((area) => {
          const occupancy = area.totalSlots > 0 
            ? Math.round(((area.totalSlots - area.availableSlots) / area.totalSlots) * 100)
            : 0;
          const colors = getOccupancyColor(occupancy);

          const statusBadge = area.availableSlots === 0
            ? { text: "FULL", bg: "bg-red-600" }
            : area.availableSlots < 10
            ? { text: "LIMITED", bg: "bg-amber-600" }
            : { text: "AVAILABLE", bg: "bg-green-600" };

          return(
            <div 
              key={area.id} 
              className="p-3 bg-white rounded-xl border border-gray-200 hover:border-gray-300 
              hover:shadow-lg transition-all duration-300 cursor-pointer"
            >
              <div className="flex justify-between items-start mb-2">
                <div className="flex items-center gap-2">
                  <div className={`w-9 h-9 bg-gradient-to-br ${colors.bg} rounded-lg flex items-center justify-center`}>
                    <Car className="w-4 h-4 text-white" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-[#0f172a] text-sm">{area.address}</span>
                      {area.isLegal === false && (
                        <span className="px-1.5 py-0.5 bg-red-100 text-red-700 rounded text-[9px] font-bold flex items-center gap-0.5">
                          <AlertTriangle className="w-3 h-3" /> Illegal
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-[#1e40af] font-bold">
                      {area.availableSlots} of {area.totalSlots} slots free
                    </p>
                  </div>
                </div>
                <span className={`px-2 py-1 ${statusBadge.bg} rounded-lg text-[9px] font-bold text-white`}>
                  {statusBadge.text}
                </span>
              </div>
              
              {/* Mini progress bar */}
              <div className="h-1.5 bg-gray-200 rounded-full overflow-hidden">
                <div 
                  className={`h-full ${colors.bar} rounded-full transition-all`}
                  style={{ width: `${occupancy}%` }}
                ></div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Live indicator */}
      <div className="flex items-center justify-center gap-2 py-2 bg-emerald-600 rounded-lg">
        <span className="w-2 h-2 bg-white rounded-full animate-pulse"></span>
        <span className="text-xs font-bold text-white">Live Parking Data</span>
      </div>

    </div>
  )
}