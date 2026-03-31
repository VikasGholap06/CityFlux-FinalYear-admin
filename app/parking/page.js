"use client";

import Sidebar from "../components/Sidebar";
import ParkingMonitor from "../components/ParkingMonitor";
import AddParkingArea from "../components/AddParkingArea";
import ParkingAreasList from "../components/ParkingAreasList";

export default function ParkingPage() {
  return (
    <div className="flex min-h-screen bg-[#f8fafc]">
      <Sidebar />

      <div className="flex-1 p-6">
        {/* Header */}
        <div className="mb-6 p-5 bg-white rounded-lg border border-[#e5e7eb]">
          <div className="flex items-center gap-3">
            <div className="w-1 h-10 bg-[#1e40af] rounded-full"></div>
            <div>
              <h1 className="text-xl font-bold text-[#1e40af]">
                पार्किंग व्यवस्थापन • Parking Management
              </h1>
              <p className="text-sm text-gray-500">
                Manage parking areas and monitor live status
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-5">
          {/* Top Section: Add New & Live Status */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
              <h2 className="text-sm font-semibold text-[#1e40af] mb-4">Add New Parking Area</h2>
              <AddParkingArea />
            </div>

            <div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
              <h2 className="text-sm font-semibold text-[#1e40af] mb-4">Live Parking Status</h2>
              <ParkingMonitor />
            </div>
          </div>

          {/* Bottom Section: All Parking Areas */}
          <div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
            <h2 className="text-sm font-semibold text-[#1e40af] mb-4">All Parking Areas</h2>
            <ParkingAreasList />
          </div>
        </div>
      </div>
    </div>
  );
}