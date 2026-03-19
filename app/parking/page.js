"use client";

import Sidebar from "../components/Sidebar";
import ParkingMonitor from "../components/ParkingMonitor";
import AddParkingArea from "../components/AddParkingArea";
import ParkingAreasList from "../components/ParkingAreasList";

export default function ParkingPage() {
  return (
    <div className="flex min-h-screen bg-gray-100">
      <Sidebar />

      <div className="flex-1 p-10">
        <h1 className="text-3xl font-bold mb-6 text-gray-800">
          🅿 Parking Management
        </h1>

        <div className="space-y-6">
          {/* Top Section: Add New & Live Status */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Add New Parking Area Section */}
            <div>
              <AddParkingArea />
            </div>

            {/* Live Parking Status Section */}
            <div>
              <ParkingMonitor />
            </div>
          </div>

          {/* Bottom Section: All Parking Areas from Database */}
          <div>
            <ParkingAreasList />
          </div>
        </div>
      </div>
    </div>
  );
}