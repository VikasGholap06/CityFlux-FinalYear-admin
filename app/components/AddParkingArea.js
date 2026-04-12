"use client";

import { useState, useEffect } from "react";
import { addParkingArea } from "../../services/parkingService";
import { 
  MapPin, CheckCircle2, XCircle, PlusCircle, Navigation, Map,
  Car, Bike, Truck, Bus, IndianRupee, Clock, Zap
} from "lucide-react";
import dynamic from "next/dynamic";

// Dynamic import for map component (no SSR)
const LocationPickerMap = dynamic(() => import("./GoogleLocationPicker"), {
  ssr: false,
  loading: () => (
    <div className="h-64 bg-gray-100 rounded-lg flex items-center justify-center">
      <div className="text-gray-500 flex items-center gap-2">
        <Map className="w-5 h-5 animate-pulse" />
        Loading map...
      </div>
    </div>
  )
});

// Vehicle types configuration
const VEHICLE_TYPES = [
  { id: "bike", label: "Bike/Scooter", icon: Bike, color: "blue" },
  { id: "car", label: "Car", icon: Car, color: "green" },
  { id: "auto", label: "Auto Rickshaw", icon: Car, color: "yellow" },
  { id: "truck", label: "Truck", icon: Truck, color: "orange" },
  { id: "bus", label: "Bus", icon: Bus, color: "purple" }
];

export default function AddParkingArea() {
  const [formData, setFormData] = useState({
    address: "",
    totalSlots: "",
    availableSlots: "",
    isLegal: true,
    latitude: null,
    longitude: null,
    // New fields
    parkingType: "free", // "free" or "paid"
    vehicleTypes: ["car"], // Array of allowed vehicle types
    ratePerHour: "", // Rate in INR (only for paid)
    minDuration: "30", // Minimum parking duration in minutes
    maxDuration: "480" // Maximum parking duration in minutes (8 hours default)
  });

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });
  const [showMap, setShowMap] = useState(false);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === "checkbox" ? checked : value
    }));
  };

  const handleVehicleTypeToggle = (vehicleId) => {
    setFormData(prev => {
      const currentTypes = prev.vehicleTypes;
      if (currentTypes.includes(vehicleId)) {
        // Don't allow removing last vehicle type
        if (currentTypes.length === 1) return prev;
        return {
          ...prev,
          vehicleTypes: currentTypes.filter(v => v !== vehicleId)
        };
      } else {
        return {
          ...prev,
          vehicleTypes: [...currentTypes, vehicleId]
        };
      }
    });
  };

  const handleLocationSelect = (lat, lng) => {
    setFormData(prev => ({
      ...prev,
      latitude: lat,
      longitude: lng
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage({ type: "", text: "" });

    try {
      // Validate inputs
      if (!formData.address || !formData.totalSlots || !formData.availableSlots) {
        throw new Error("Please fill in all required fields");
      }

      if (!formData.latitude || !formData.longitude) {
        throw new Error("Please select a location on the map");
      }

      const parkingData = {
        address: formData.address,
        totalSlots: parseInt(formData.totalSlots),
        availableSlots: parseInt(formData.availableSlots),
        isLegal: formData.isLegal,
        location: [formData.latitude, formData.longitude],
        // New fields
        parkingType: formData.parkingType,
        vehicleTypes: formData.vehicleTypes,
        ratePerHour: formData.parkingType === "paid" ? parseInt(formData.ratePerHour) || 0 : 0,
        minDuration: parseInt(formData.minDuration) || 30,
        maxDuration: parseInt(formData.maxDuration) || 480
      };

      await addParkingArea(parkingData);

      setMessage({
        type: "success",
        text: "Parking area added successfully!"
      });

      // Reset form
      setFormData({
        address: "",
        totalSlots: "",
        availableSlots: "",
        isLegal: true,
        latitude: null,
        longitude: null,
        parkingType: "free",
        vehicleTypes: ["car"],
        ratePerHour: "",
        minDuration: "30",
        maxDuration: "480"
      });
      setShowMap(false);

    } catch (error) {
      setMessage({
        type: "error",
        text: error.message || "Failed to add parking area"
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white p-6 rounded-xl shadow-lg border border-gray-100">
      <div className="flex items-center gap-3 mb-6">
        <PlusCircle className="w-6 h-6 text-[#1e40af]" />
        <h2 className="text-2xl font-extrabold text-[#1e40af]">Add New Parking Area</h2>
      </div>

      {message.text && (
        <div className={`mb-4 p-4 rounded-xl flex items-center gap-2 ${
          message.type === "success"
            ? "bg-green-50 text-green-800 border-2 border-green-200"
            : "bg-red-50 text-red-800 border-2 border-red-200"
        }`}>
          {message.type === "success" ? (
            <CheckCircle2 className="w-5 h-5" />
          ) : (
            <XCircle className="w-5 h-5" />
          )}
          <span className="font-bold">{message.text}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-5">

        {/* Address Input */}
        <div>
          <label className="block text-sm font-bold text-[#1e40af] mb-2">
            Parking Address *
          </label>
          <div className="relative">
            <MapPin className="absolute left-3 top-3 w-5 h-5 text-blue-500" />
            <input
              type="text"
              name="address"
              value={formData.address}
              onChange={handleChange}
              placeholder="e.g., Bus Stand Parking Zone"
              className="w-full pl-10 pr-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition font-medium text-gray-800"
              required
            />
          </div>
        </div>

        {/* Slots Section */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-bold text-[#1e40af] mb-2">
              Total Slots *
            </label>
            <input
              type="number"
              name="totalSlots"
              value={formData.totalSlots}
              onChange={handleChange}
              placeholder="e.g., 25"
              min="0"
              className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition font-medium text-gray-800"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-bold text-[#1e40af] mb-2">
              Available Slots *
            </label>
            <input
              type="number"
              name="availableSlots"
              value={formData.availableSlots}
              onChange={handleChange}
              placeholder="e.g., 0"
              min="0"
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
              required
            />
          </div>
        </div>

        {/* Parking Type - Free or Paid */}
        <div>
          <label className="block text-sm font-semibold text-gray-700 mb-3">
            Parking Type *
          </label>
          <div className="grid grid-cols-2 gap-4">
            <button
              type="button"
              onClick={() => setFormData(prev => ({ ...prev, parkingType: "free" }))}
              className={`p-4 rounded-xl border-2 transition-all flex items-center justify-center gap-3 ${
                formData.parkingType === "free"
                  ? "border-green-500 bg-green-50 text-green-700"
                  : "border-gray-200 hover:border-green-300 hover:bg-green-50/50"
              }`}
            >
              <Zap className="w-6 h-6" />
              <div className="text-left">
                <p className="font-semibold">Free Parking</p>
                <p className="text-xs opacity-75">No charges</p>
              </div>
            </button>
            <button
              type="button"
              onClick={() => setFormData(prev => ({ ...prev, parkingType: "paid" }))}
              className={`p-4 rounded-xl border-2 transition-all flex items-center justify-center gap-3 ${
                formData.parkingType === "paid"
                  ? "border-blue-500 bg-blue-50 text-blue-700"
                  : "border-gray-200 hover:border-blue-300 hover:bg-blue-50/50"
              }`}
            >
              <IndianRupee className="w-6 h-6" />
              <div className="text-left">
                <p className="font-semibold">Paid Parking</p>
                <p className="text-xs opacity-75">Per hour charges</p>
              </div>
            </button>
          </div>
        </div>

        {/* Rate per Hour - Only for Paid Parking */}
        {formData.parkingType === "paid" && (
          <div className="bg-blue-50 p-4 rounded-xl border border-blue-200">
            <label className="block text-sm font-semibold text-blue-800 mb-2">
              Rate per Hour (₹) *
            </label>
            <div className="relative">
              <IndianRupee className="absolute left-3 top-3 w-5 h-5 text-blue-500" />
              <input
                type="number"
                name="ratePerHour"
                value={formData.ratePerHour}
                onChange={handleChange}
                placeholder="e.g., 20"
                min="1"
                className="w-full pl-10 pr-4 py-3 border border-blue-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition bg-white"
                required={formData.parkingType === "paid"}
              />
            </div>
            <p className="text-xs text-blue-600 mt-2">
              💡 Citizen will be charged based on actual parking duration
            </p>
          </div>
        )}

        {/* Vehicle Types */}
        <div>
          <label className="block text-sm font-semibold text-gray-700 mb-3">
            Allowed Vehicle Types *
          </label>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {VEHICLE_TYPES.map((vehicle) => {
              const IconComponent = vehicle.icon;
              const isSelected = formData.vehicleTypes.includes(vehicle.id);
              return (
                <button
                  key={vehicle.id}
                  type="button"
                  onClick={() => handleVehicleTypeToggle(vehicle.id)}
                  className={`p-3 rounded-xl border-2 transition-all flex flex-col items-center gap-2 ${
                    isSelected
                      ? `border-${vehicle.color}-500 bg-${vehicle.color}-50 text-${vehicle.color}-700`
                      : "border-gray-200 hover:border-gray-300 text-gray-500"
                  } ${isSelected ? 'ring-2 ring-offset-2 ring-' + vehicle.color + '-200' : ''}`}
                  style={isSelected ? {
                    borderColor: vehicle.color === 'blue' ? '#3b82f6' : 
                                 vehicle.color === 'green' ? '#22c55e' :
                                 vehicle.color === 'yellow' ? '#eab308' :
                                 vehicle.color === 'orange' ? '#f97316' : '#a855f7',
                    backgroundColor: vehicle.color === 'blue' ? '#eff6ff' : 
                                     vehicle.color === 'green' ? '#f0fdf4' :
                                     vehicle.color === 'yellow' ? '#fefce8' :
                                     vehicle.color === 'orange' ? '#fff7ed' : '#faf5ff'
                  } : {}}
                >
                  <IconComponent className="w-6 h-6" />
                  <span className="text-xs font-medium">{vehicle.label}</span>
                  {isSelected && (
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                  )}
                </button>
              );
            })}
          </div>
          <p className="text-xs text-gray-500 mt-2">
            Select one or more vehicle types allowed in this parking area
          </p>
        </div>

        {/* Duration Settings */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-gray-700 mb-2">
              <Clock className="w-4 h-4 inline mr-1" />
              Minimum Duration (minutes)
            </label>
            <select
              name="minDuration"
              value={formData.minDuration}
              onChange={handleChange}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
            >
              <option value="15">15 minutes</option>
              <option value="30">30 minutes</option>
              <option value="60">1 hour</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-semibold text-gray-700 mb-2">
              <Clock className="w-4 h-4 inline mr-1" />
              Maximum Duration
            </label>
            <select
              name="maxDuration"
              value={formData.maxDuration}
              onChange={handleChange}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
            >
              <option value="60">1 hour</option>
              <option value="120">2 hours</option>
              <option value="240">4 hours</option>
              <option value="480">8 hours</option>
              <option value="720">12 hours</option>
              <option value="1440">24 hours</option>
            </select>
          </div>
        </div>

        {/* Location Picker Section */}
        <div>
          <label className="block text-sm font-semibold text-gray-700 mb-2">
            Location *
          </label>
          
          {/* Selected Location Display */}
          {formData.latitude && formData.longitude ? (
            <div className="mb-3 p-3 bg-green-50 border border-green-200 rounded-lg flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Navigation className="w-5 h-5 text-green-600" />
                <span className="text-green-800 font-medium">
                  📍 {formData.latitude.toFixed(6)}, {formData.longitude.toFixed(6)}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setShowMap(true)}
                className="text-sm text-green-700 hover:text-green-900 underline"
              >
                Change
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setShowMap(true)}
              className="w-full p-4 border-2 border-dashed border-gray-300 rounded-lg hover:border-blue-500 hover:bg-blue-50 transition flex items-center justify-center gap-2 text-gray-600 hover:text-blue-600"
            >
              <Map className="w-5 h-5" />
              Click to Select Location on Map
            </button>
          )}

          {/* Map Modal/Inline */}
          {showMap && (
            <div className="mt-3">
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-2">
                <p className="text-sm text-blue-800 flex items-center gap-2">
                  <MapPin className="w-4 h-4" />
                  <strong>Click on the map</strong> to select parking location
                </p>
              </div>
              <LocationPickerMap
                onLocationSelect={handleLocationSelect}
                selectedLocation={
                  formData.latitude && formData.longitude
                    ? [formData.latitude, formData.longitude]
                    : null
                }
              />
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  onClick={() => setShowMap(false)}
                  className="px-4 py-2 text-sm bg-gray-200 hover:bg-gray-300 rounded-lg transition"
                >
                  Close Map
                </button>
                {formData.latitude && formData.longitude && (
                  <button
                    type="button"
                    onClick={() => setShowMap(false)}
                    className="px-4 py-2 text-sm bg-green-600 text-white hover:bg-green-700 rounded-lg transition"
                  >
                    ✓ Confirm Location
                  </button>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Legal Status Toggle */}
        <div className="flex items-center gap-3 p-4 bg-gray-50 rounded-lg border border-gray-200">
          <input
            type="checkbox"
            name="isLegal"
            checked={formData.isLegal}
            onChange={handleChange}
            id="isLegal"
            className="w-5 h-5 text-blue-600 rounded focus:ring-2 focus:ring-blue-500 cursor-pointer"
          />
          <label htmlFor="isLegal" className="text-sm font-medium text-gray-700 cursor-pointer">
            This is a legal parking area
          </label>
        </div>

        {/* Submit Button */}
        <button
          type="submit"
          disabled={loading}
          className={`w-full py-3 px-6 rounded-lg font-semibold text-white transition-all duration-200 flex items-center justify-center gap-2 ${
            loading
              ? "bg-gray-400 cursor-not-allowed"
              : "bg-blue-600 hover:bg-blue-700 active:scale-95 shadow-md hover:shadow-lg"
          }`}
        >
          {loading ? (
            <>
              <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
              Adding...
            </>
          ) : (
            <>
              <PlusCircle className="w-5 h-5" />
              Add Parking Area
            </>
          )}
        </button>
      </form>
    </div>
  );
}
