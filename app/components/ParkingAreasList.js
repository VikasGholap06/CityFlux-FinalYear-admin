"use client";

import { useEffect, useState } from "react";
import { getAllParkingAreas, deleteParkingArea } from "../../services/parkingService";
import { MapPin, Trash2, Edit, RefreshCw, CheckCircle, XCircle, Navigation } from "lucide-react";

export default function ParkingAreasList() {
  const [parkingAreas, setParkingAreas] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleteLoading, setDeleteLoading] = useState(null);

  const fetchParkingAreas = async () => {
    try {
      setLoading(true);
      setError("");
      const areas = await getAllParkingAreas();
      setParkingAreas(areas);
    } catch (err) {
      setError("Failed to load parking areas");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchParkingAreas();
  }, []);

  const handleDelete = async (parkingId, address) => {
    if (!confirm(`Are you sure you want to delete "${address}"?`)) {
      return;
    }

    try {
      setDeleteLoading(parkingId);
      await deleteParkingArea(parkingId);
      setParkingAreas(prev => prev.filter(area => area.id !== parkingId));
    } catch (err) {
      alert("Failed to delete parking area");
      console.error(err);
    } finally {
      setDeleteLoading(null);
    }
  };

  return (
    <div className="bg-white p-6 rounded-xl shadow-lg">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <MapPin className="w-6 h-6 text-blue-600" />
          <h2 className="text-2xl font-bold text-gray-800">All Parking Areas</h2>
        </div>
        <button
          onClick={fetchParkingAreas}
          disabled={loading}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="mb-4 p-4 bg-red-50 text-red-800 rounded-lg border border-red-200 flex items-center gap-2">
          <XCircle className="w-5 h-5" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex justify-center items-center py-12">
          <div className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : parkingAreas.length === 0 ? (
        <div className="text-center py-12 text-gray-500">
          <MapPin className="w-12 h-12 mx-auto mb-3 opacity-50" />
          <p className="text-lg">No parking areas added yet</p>
          <p className="text-sm">Add your first parking area using the form above</p>
        </div>
      ) : (
        <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
          {parkingAreas.map((area) => {
            const availabilityPercentage = ((area.availableSlots / area.totalSlots) * 100).toFixed(0);
            const isAvailable = area.availableSlots > 0;

            return (
              <div
                key={area.id}
                className="border border-gray-200 rounded-lg p-4 hover:shadow-md transition-all"
              >
                <div className="flex justify-between items-start mb-3">
                  <div className="flex-1">
                    <div className="flex items-start gap-2 mb-2">
                      <MapPin className="w-5 h-5 text-blue-600 mt-1 flex-shrink-0" />
                      <h3 className="text-lg font-semibold text-gray-800">
                        {area.address}
                      </h3>
                    </div>

                    <div className="flex items-center gap-2 ml-7">
                      {area.isLegal ? (
                        <span className="px-2 py-1 bg-green-100 text-green-700 text-xs font-medium rounded-full flex items-center gap-1">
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

                <div className="grid grid-cols-2 gap-4 ml-7">
                  <div>
                    <p className="text-sm text-gray-500 mb-1">Total Slots</p>
                    <p className="text-xl font-bold text-gray-800">{area.totalSlots}</p>
                  </div>
                  <div>
                    <p className="text-sm text-gray-500 mb-1">Available</p>
                    <p className={`text-xl font-bold ${
                      isAvailable ? 'text-green-600' : 'text-red-600'
                    }`}>
                      {area.availableSlots}
                    </p>
                  </div>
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
                      style={{ width: `${availabilityPercentage}%` }}
                    ></div>
                  </div>
                </div>

                {/* Location Coordinates */}
                {area.location && area.location.length === 2 && (
                  <div className="ml-7 mt-3 flex items-center gap-2 text-sm text-gray-600">
                    <Navigation className="w-4 h-4" />
                    <span>
                      Lat: {area.location[0].toFixed(4)}, Lng: {area.location[1].toFixed(4)}
                    </span>
                  </div>
                )}

                {/* Created Date */}
                {area.createdAt && (
                  <div className="ml-7 mt-2 text-xs text-gray-400">
                    Added: {new Date(area.createdAt).toLocaleDateString('en-US', {
                      year: 'numeric',
                      month: 'short',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit'
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Total Count */}
      {parkingAreas.length > 0 && (
        <div className="mt-4 pt-4 border-t border-gray-200 text-center text-sm text-gray-600">
          Total: <span className="font-semibold text-gray-800">{parkingAreas.length}</span> parking area{parkingAreas.length !== 1 ? 's' : ''}
        </div>
      )}
    </div>
  );
}
