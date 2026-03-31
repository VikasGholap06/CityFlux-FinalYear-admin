"use client";

import { useEffect, useState } from "react";
import { listenParkingAreas, deleteParkingArea } from "../../services/parkingService";
import { 
  MapPin, Trash2, Edit, RefreshCw, CheckCircle, XCircle, Navigation,
  Car, Bike, Truck, Bus, IndianRupee, Clock, Zap
} from "lucide-react";

// Vehicle type icons
const VEHICLE_ICONS = {
  bike: Bike,
  car: Car,
  auto: Car,
  truck: Truck,
  bus: Bus
};

const VEHICLE_LABELS = {
  bike: "Bike",
  car: "Car",
  auto: "Auto",
  truck: "Truck",
  bus: "Bus"
};

export default function ParkingAreasList() {
  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleteLoading, setDeleteLoading] = useState(null);
  const [filter, setFilter] = useState("all"); // all, free, paid

  // Real-time listener
  useEffect(() => {
    setLoading(true);
    const unsubscribe = listenParkingAreas((areas) => {
      setParkingAreas(areas);
      setLoading(false);
      setError("");
    });

    return () => unsubscribe && unsubscribe();
  }, []);

  const handleDelete = async (parkingId, address) => {
    if (!confirm(`Are you sure you want to delete "${address}"?`)) {
      return;
    }

    try {
      setDeleteLoading(parkingId);
      await deleteParkingArea(parkingId);
    } catch (err) {
      alert("Failed to delete parking area");
      console.error(err);
    } finally {
      setDeleteLoading(null);
    }
  };

  // Filter parking areas
  const filteredAreas = parkingAreas.filter(area => {
    if (filter === "all") return true;
    return area.parkingType === filter;
  });

  // Stats
  const freeCount = parkingAreas.filter(a => a.parkingType === "free").length;
  const paidCount = parkingAreas.filter(a => a.parkingType === "paid").length;

  return (
    <div className="bg-white p-6 rounded-xl shadow-lg border border-gray-100">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <MapPin className="w-6 h-6 text-[#1e40af]" />
          <h2 className="text-2xl font-extrabold text-[#1e40af]">All Parking Areas</h2>
          <span className="px-3 py-1 bg-blue-100 text-[#1e40af] text-sm font-bold rounded-full">
            {parkingAreas.length}
          </span>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-600 font-semibold">
          <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
          Live Updates
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex gap-2 mb-4">
        <button
          onClick={() => setFilter("all")}
          className={`px-4 py-2 rounded-xl font-bold text-sm transition ${
            filter === "all"
              ? "bg-[#1e40af] text-white shadow-lg shadow-blue-500/30"
              : "bg-gray-100 text-gray-700 hover:bg-gray-200"
          }`}
        >
          All ({parkingAreas.length})
        </button>
        <button
          onClick={() => setFilter("free")}
          className={`px-4 py-2 rounded-xl font-bold text-sm transition flex items-center gap-2 ${
            filter === "free"
              ? "bg-green-600 text-white shadow-lg shadow-green-500/30"
              : "bg-gray-100 text-gray-700 hover:bg-gray-200"
          }`}
        >
          <Zap className="w-4 h-4" />
          Free ({freeCount})
        </button>
        <button
          onClick={() => setFilter("paid")}
          className={`px-4 py-2 rounded-xl font-bold text-sm transition flex items-center gap-2 ${
            filter === "paid"
              ? "bg-purple-600 text-white shadow-lg shadow-purple-500/30"
              : "bg-gray-100 text-gray-700 hover:bg-gray-200"
          }`}
        >
          <IndianRupee className="w-4 h-4" />
          Paid ({paidCount})
        </button>
      </div>

      {error && (
        <div className="mb-4 p-4 bg-red-50 text-red-800 rounded-xl border-2 border-red-200 flex items-center gap-2 font-semibold">
          <XCircle className="w-5 h-5" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex justify-center items-center py-12">
          <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : filteredAreas.length === 0 ? (
        <div className="text-center py-12 text-gray-500">
          <MapPin className="w-12 h-12 mx-auto mb-3 opacity-50" />
          <p className="text-lg">No parking areas found</p>
          <p className="text-sm">
            {filter !== "all" 
              ? `No ${filter} parking areas. Try changing the filter.`
              : "Add your first parking area using the form above"
            }
          </p>
        </div>
      ) : (
        <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
          {filteredAreas.map((area) => {
            const availabilityPercentage = ((area.availableSlots / area.totalSlots) * 100).toFixed(0);
            const isAvailable = area.availableSlots > 0;
            const isPaid = area.parkingType === "paid";

            return (
              <div
                key={area.id}
                className={`border-2 rounded-xl p-4 hover:shadow-md transition-all ${
                  isPaid ? "border-purple-200 bg-purple-50/30" : "border-green-200 bg-green-50/30"
                }`}
              >
                <div className="flex justify-between items-start mb-3">
                  <div className="flex-1">
                    <div className="flex items-start gap-2 mb-2">
                      <MapPin className="w-5 h-5 text-blue-600 mt-1 flex-shrink-0" />
                      <h3 className="text-lg font-semibold text-gray-800">
                        {area.address}
                      </h3>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 ml-7">
                      {/* Parking Type Badge */}
                      {isPaid ? (
                        <span className="px-3 py-1 bg-purple-100 text-purple-700 text-xs font-medium rounded-full flex items-center gap-1">
                          <IndianRupee className="w-3 h-3" />
                          ₹{area.ratePerHour}/hr
                        </span>
                      ) : (
                        <span className="px-3 py-1 bg-green-100 text-green-700 text-xs font-medium rounded-full flex items-center gap-1">
                          <Zap className="w-3 h-3" />
                          Free
                        </span>
                      )}

                      {/* Legal Status */}
                      {area.isLegal ? (
                        <span className="px-2 py-1 bg-blue-100 text-blue-700 text-xs font-medium rounded-full flex items-center gap-1">
                          <CheckCircle className="w-3 h-3" />
                          Legal
                        </span>
                      ) : (
                        <span className="px-2 py-1 bg-red-100 text-red-700 text-xs font-medium rounded-full flex items-center gap-1">
                          <XCircle className="w-3 h-3" />
                          Illegal
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex gap-2">
                    <button
                      onClick={() => handleDelete(area.id, area.address)}
                      disabled={deleteLoading === area.id}
                      className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition disabled:opacity-50"
                      title="Delete parking area"
                    >
                      {deleteLoading === area.id ? (
                        <div className="w-5 h-5 border-2 border-red-600 border-t-transparent rounded-full animate-spin"></div>
                      ) : (
                        <Trash2 className="w-5 h-5" />
                      )}
                    </button>
                  </div>
                </div>

                {/* Vehicle Types */}
                <div className="ml-7 mb-3">
                  <p className="text-xs text-gray-500 mb-2">Allowed Vehicles:</p>
                  <div className="flex flex-wrap gap-2">
                    {(area.vehicleTypes || ["car"]).map((type) => {
                      const IconComponent = VEHICLE_ICONS[type] || Car;
                      return (
                        <span
                          key={type}
                          className="px-2 py-1 bg-gray-100 text-gray-700 text-xs rounded-lg flex items-center gap-1"
                        >
                          <IconComponent className="w-3 h-3" />
                          {VEHICLE_LABELS[type] || type}
                        </span>
                      );
                    })}
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-4 ml-7">
                  <div className="bg-white p-3 rounded-lg border">
                    <p className="text-xs text-gray-500 mb-1">Total Slots</p>
                    <p className="text-xl font-bold text-gray-800">{area.totalSlots}</p>
                  </div>
                  <div className="bg-white p-3 rounded-lg border">
                    <p className="text-xs text-gray-500 mb-1">Available</p>
                    <p className={`text-xl font-bold ${
                      isAvailable ? 'text-green-600' : 'text-red-600'
                    }`}>
                      {area.availableSlots}
                    </p>
                  </div>
                  <div className="bg-white p-3 rounded-lg border">
                    <p className="text-xs text-gray-500 mb-1">Occupied</p>
                    <p className="text-xl font-bold text-orange-600">
                      {area.totalSlots - area.availableSlots}
                    </p>
                  </div>
                </div>

                {/* Duration Info */}
                <div className="ml-7 mt-3 flex items-center gap-4 text-xs text-gray-500">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    Min: {area.minDuration || 30} min
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    Max: {(area.maxDuration || 480) >= 60 ? `${(area.maxDuration || 480) / 60}h` : `${area.maxDuration}min`}
                  </span>
                </div>

                {/* Availability Bar */}
                <div className="ml-7 mt-3">
                  <div className="flex items-center justify-between text-xs text-gray-600 mb-1">
                    <span>Occupancy</span>
                    <span className="font-semibold">{100 - availabilityPercentage}%</span>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full transition-all ${
                        availabilityPercentage > 50
                          ? 'bg-green-500'
                          : availabilityPercentage > 20
                          ? 'bg-yellow-500'
                          : 'bg-red-500'
                      }`}
                      style={{ width: `${100 - availabilityPercentage}%` }}
                    ></div>
                  </div>
                </div>

                {/* Location Coordinates */}
                {area.location && area.location.length === 2 && (
                  <div className="ml-7 mt-3 flex items-center gap-2 text-xs text-gray-500">
                    <Navigation className="w-3 h-3" />
                    <span>
                      {area.location[0].toFixed(4)}, {area.location[1].toFixed(4)}
                    </span>
                    <a
                      href={`https://maps.google.com/?q=${area.location[0]},${area.location[1]}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-600 hover:underline"
                    >
                      View on Map ↗
                    </a>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Summary Stats */}
      {parkingAreas.length > 0 && (
        <div className="mt-4 pt-4 border-t border-gray-200">
          <div className="grid grid-cols-4 gap-4 text-center">
            <div>
              <p className="text-2xl font-bold text-gray-800">{parkingAreas.length}</p>
              <p className="text-xs text-gray-500">Total Areas</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-green-600">
                {parkingAreas.reduce((sum, a) => sum + a.availableSlots, 0)}
              </p>
              <p className="text-xs text-gray-500">Available Slots</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-orange-600">
                {parkingAreas.reduce((sum, a) => sum + (a.totalSlots - a.availableSlots), 0)}
              </p>
              <p className="text-xs text-gray-500">Occupied Slots</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-blue-600">
                {parkingAreas.reduce((sum, a) => sum + a.totalSlots, 0)}
              </p>
              <p className="text-xs text-gray-500">Total Slots</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
