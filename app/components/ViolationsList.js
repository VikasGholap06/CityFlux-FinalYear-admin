"use client";

import { useState, useEffect } from "react";
import { 
  AlertTriangle, 
  Car, 
  MapPin, 
  Clock, 
  DollarSign,
  Eye,
  CheckCircle,
  XCircle,
  Camera,
  Filter,
  RefreshCw,
  ChevronDown,
  Image
} from "lucide-react";
import { 
  listenViolations, 
  resolveViolation, 
  updateViolationStatus,
  VIOLATION_TYPES,
  VIOLATION_STATUS,
  ACTION_TYPES
} from "../../services/violationService";

const VIOLATION_TYPE_LABELS = {
  over_capacity: { label: "Over Capacity", color: "bg-red-100 text-red-700", icon: "🚫" },
  illegal_parking: { label: "Illegal Parking", color: "bg-orange-100 text-orange-700", icon: "⚠️" },
  no_parking: { label: "No Parking Zone", color: "bg-purple-100 text-purple-700", icon: "🚷" },
  double_parking: { label: "Double Parking", color: "bg-yellow-100 text-yellow-700", icon: "🅿️" },
  handicap_zone: { label: "Handicap Zone", color: "bg-blue-100 text-blue-700", icon: "♿" },
  fire_hydrant: { label: "Near Fire Hydrant", color: "bg-red-100 text-red-700", icon: "🚒" },
  expired_meter: { label: "Expired Meter", color: "bg-gray-100 text-gray-700", icon: "⏰" },
  unauthorized: { label: "Unauthorized", color: "bg-pink-100 text-pink-700", icon: "🚫" },
  other: { label: "Other", color: "bg-gray-100 text-gray-700", icon: "❓" }
};

const ACTION_TYPE_LABELS = {
  warning: { label: "Warning", color: "bg-yellow-100 text-yellow-700", icon: "⚠️" },
  fine: { label: "Fine", color: "bg-red-100 text-red-700", icon: "💰" },
  tow: { label: "Tow", color: "bg-purple-100 text-purple-700", icon: "🚛" }
};

const STATUS_LABELS = {
  Active: { label: "Active", color: "bg-red-100 text-red-700" },
  Pending: { label: "Pending", color: "bg-yellow-100 text-yellow-700" },
  Resolved: { label: "Resolved", color: "bg-green-100 text-green-700" },
  Paid: { label: "Paid", color: "bg-blue-100 text-blue-700" },
  Appealed: { label: "Appealed", color: "bg-purple-100 text-purple-700" }
};

export default function ViolationsList() {
  const [violations, setViolations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedViolation, setSelectedViolation] = useState(null);
  const [statusFilter, setStatusFilter] = useState("all");
  const [showFilters, setShowFilters] = useState(false);

  useEffect(() => {
    const unsubscribe = listenViolations((data) => {
      setViolations(data);
      setLoading(false);
    });
    
    return () => unsubscribe();
  }, []);

  const handleResolve = async (violationId) => {
    const result = await resolveViolation(violationId, {
      resolvedBy: "admin",
      note: "Resolved by admin"
    });
    
    if (result.success) {
      // Violation will update via real-time listener
    }
  };

  const filteredViolations = violations.filter(v => {
    if (statusFilter === "all") return true;
    return v.status === statusFilter;
  });

  const stats = {
    total: violations.length,
    active: violations.filter(v => v.status === "Active").length,
    resolved: violations.filter(v => v.status === "Resolved").length,
    totalFines: violations.reduce((sum, v) => sum + (parseInt(v.fineAmount) || 0), 0)
  };

  if (loading) {
    return (
      <div className="bg-white rounded-xl shadow-sm border p-8 text-center">
        <div className="animate-spin w-8 h-8 border-4 border-red-500 border-t-transparent rounded-full mx-auto"></div>
        <p className="mt-4 text-gray-500">Loading violations...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-xl shadow-lg border border-gray-100">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-red-100 rounded-xl flex items-center justify-center">
              <AlertTriangle className="w-6 h-6 text-red-600" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-gray-800">{stats.total}</p>
              <p className="text-xs text-gray-600 font-semibold">Total Violations</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-lg border border-gray-100">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-orange-100 rounded-xl flex items-center justify-center">
              <XCircle className="w-6 h-6 text-orange-600" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-orange-600">{stats.active}</p>
              <p className="text-xs text-gray-600 font-semibold">Active</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-lg border border-gray-100">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center">
              <CheckCircle className="w-6 h-6 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-green-600">{stats.resolved}</p>
              <p className="text-xs text-gray-600 font-semibold">Resolved</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl shadow-lg border border-gray-100">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-purple-100 rounded-xl flex items-center justify-center">
              <DollarSign className="w-6 h-6 text-purple-600" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-purple-600">₹{stats.totalFines}</p>
              <p className="text-xs text-gray-600 font-semibold">Total Fines</p>
            </div>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-xl shadow-lg border border-gray-100 p-5">
        <div className="flex items-center justify-between">
          <h2 className="font-bold text-[#1e40af] flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-red-500" />
            Parking Violations
          </h2>
          
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowFilters(!showFilters)}
              className="flex items-center gap-1 px-3 py-1.5 text-sm bg-gray-100 rounded-lg hover:bg-gray-200 transition"
            >
              <Filter className="w-4 h-4" />
              Filters
              <ChevronDown className={`w-4 h-4 transition ${showFilters ? 'rotate-180' : ''}`} />
            </button>
          </div>
        </div>
        
        {showFilters && (
          <div className="mt-4 pt-4 border-t flex flex-wrap gap-2">
            <button
              onClick={() => setStatusFilter("all")}
              className={`px-3 py-1.5 text-sm rounded-lg transition ${
                statusFilter === "all" 
                  ? "bg-gray-800 text-white" 
                  : "bg-gray-100 hover:bg-gray-200"
              }`}
            >
              All ({violations.length})
            </button>
            {Object.entries(STATUS_LABELS).map(([key, { label, color }]) => {
              const count = violations.filter(v => v.status === key).length;
              return (
                <button
                  key={key}
                  onClick={() => setStatusFilter(key)}
                  className={`px-3 py-1.5 text-sm rounded-lg transition ${
                    statusFilter === key 
                      ? "bg-gray-800 text-white" 
                      : `${color} hover:opacity-80`
                  }`}
                >
                  {label} ({count})
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Violations List */}
      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        {filteredViolations.length === 0 ? (
          <div className="p-8 text-center">
            <AlertTriangle className="w-12 h-12 text-gray-300 mx-auto" />
            <p className="mt-4 text-gray-500">No violations found</p>
            <p className="text-sm text-gray-400">Violations will appear here when detected by the AI camera system</p>
          </div>
        ) : (
          <div className="divide-y">
            {filteredViolations.map((violation) => {
              const violationType = VIOLATION_TYPE_LABELS[violation.violationType] || VIOLATION_TYPE_LABELS.other;
              const actionType = ACTION_TYPE_LABELS[violation.actionType] || ACTION_TYPE_LABELS.warning;
              const statusInfo = STATUS_LABELS[violation.status] || STATUS_LABELS.Active;
              
              return (
                <div 
                  key={violation.id}
                  className="p-4 hover:bg-gray-50 transition cursor-pointer"
                  onClick={() => setSelectedViolation(violation)}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-start gap-4">
                      {/* Evidence Thumbnail */}
                      <div className="w-20 h-20 bg-gray-100 rounded-lg overflow-hidden flex-shrink-0">
                        {violation.imageUrl ? (
                          <img 
                            src={violation.imageUrl} 
                            alt="Evidence"
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center">
                            <Camera className="w-8 h-8 text-gray-300" />
                          </div>
                        )}
                      </div>
                      
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className={`px-2 py-0.5 rounded text-xs font-medium ${violationType.color}`}>
                            {violationType.icon} {violationType.label}
                          </span>
                          <span className={`px-2 py-0.5 rounded text-xs font-medium ${actionType.color}`}>
                            {actionType.icon} {actionType.label}
                          </span>
                          <span className={`px-2 py-0.5 rounded text-xs font-medium ${statusInfo.color}`}>
                            {statusInfo.label}
                          </span>
                        </div>
                        
                        <h3 className="font-medium text-gray-800 mt-1 truncate">
                          {violation.parkingAreaName || violation.address || "Unknown Location"}
                        </h3>
                        
                        <p className="text-sm text-gray-500 mt-1 line-clamp-2">
                          {violation.description}
                        </p>
                        
                        <div className="flex items-center gap-4 mt-2 text-xs text-gray-400">
                          {violation.vehicleInfo && violation.vehicleInfo !== "Unknown" && (
                            <span className="flex items-center gap-1">
                              <Car className="w-3 h-3" />
                              {violation.vehicleInfo}
                            </span>
                          )}
                          <span className="flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            {new Date(violation.timestamp).toLocaleString()}
                          </span>
                          {violation.fineAmount && (
                            <span className="flex items-center gap-1 text-red-500 font-medium">
                              <DollarSign className="w-3 h-3" />
                              ₹{violation.fineAmount}
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                    
                    <div className="flex items-center gap-2">
                      {violation.status === "Active" && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleResolve(violation.id);
                          }}
                          className="px-3 py-1.5 text-sm bg-green-500 text-white rounded-lg hover:bg-green-600 transition flex items-center gap-1"
                        >
                          <CheckCircle className="w-4 h-4" />
                          Resolve
                        </button>
                      )}
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedViolation(violation);
                        }}
                        className="px-3 py-1.5 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition flex items-center gap-1"
                      >
                        <Eye className="w-4 h-4" />
                        View
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Violation Detail Modal */}
      {selectedViolation && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-bold text-gray-800">Violation Details</h2>
                <button 
                  onClick={() => setSelectedViolation(null)}
                  className="p-2 hover:bg-gray-100 rounded-full transition"
                >
                  <XCircle className="w-5 h-5 text-gray-500" />
                </button>
              </div>
              
              {/* Evidence Image */}
              <div className="w-full h-64 bg-gray-100 rounded-xl overflow-hidden mb-4">
                {selectedViolation.imageUrl ? (
                  <img 
                    src={selectedViolation.imageUrl} 
                    alt="Violation Evidence"
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <div className="w-full h-full flex items-center justify-center">
                    <div className="text-center">
                      <Camera className="w-12 h-12 text-gray-300 mx-auto" />
                      <p className="text-gray-400 mt-2">No evidence image</p>
                    </div>
                  </div>
                )}
              </div>
              
              {/* Details Grid */}
              <div className="grid grid-cols-2 gap-4">
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-xs text-gray-500">Violation Type</p>
                  <p className="font-medium text-gray-800 flex items-center gap-1 mt-1">
                    {VIOLATION_TYPE_LABELS[selectedViolation.violationType]?.icon}
                    {VIOLATION_TYPE_LABELS[selectedViolation.violationType]?.label}
                  </p>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-xs text-gray-500">Action</p>
                  <p className="font-medium text-gray-800 flex items-center gap-1 mt-1">
                    {ACTION_TYPE_LABELS[selectedViolation.actionType]?.icon}
                    {ACTION_TYPE_LABELS[selectedViolation.actionType]?.label}
                  </p>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-xs text-gray-500">Fine Amount</p>
                  <p className="font-bold text-red-600 text-lg mt-1">
                    ₹{selectedViolation.fineAmount || 0}
                  </p>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-xs text-gray-500">Status</p>
                  <span className={`inline-block px-2 py-1 rounded text-sm font-medium mt-1 ${
                    STATUS_LABELS[selectedViolation.status]?.color
                  }`}>
                    {selectedViolation.status}
                  </span>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg col-span-2">
                  <p className="text-xs text-gray-500">Location</p>
                  <p className="font-medium text-gray-800 mt-1">
                    {selectedViolation.parkingAreaName || selectedViolation.address}
                  </p>
                </div>
                
                {selectedViolation.vehicleInfo && selectedViolation.vehicleInfo !== "Unknown" && (
                  <div className="bg-gray-50 p-3 rounded-lg col-span-2">
                    <p className="text-xs text-gray-500">Vehicle Number</p>
                    <p className="font-mono font-bold text-gray-800 text-lg mt-1">
                      {selectedViolation.vehicleInfo}
                    </p>
                  </div>
                )}
                
                <div className="bg-gray-50 p-3 rounded-lg col-span-2">
                  <p className="text-xs text-gray-500">Description</p>
                  <p className="text-gray-700 mt-1">{selectedViolation.description}</p>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-xs text-gray-500">Total Slots</p>
                  <p className="font-medium text-gray-800 mt-1">{selectedViolation.totalSlots}</p>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg">
                  <p className="text-xs text-gray-500">Detected Vehicles</p>
                  <p className="font-medium text-red-600 mt-1">{selectedViolation.detectedVehicles}</p>
                </div>
                
                <div className="bg-gray-50 p-3 rounded-lg col-span-2">
                  <p className="text-xs text-gray-500">Timestamp</p>
                  <p className="font-medium text-gray-800 mt-1">
                    {new Date(selectedViolation.timestamp).toLocaleString()}
                  </p>
                </div>
              </div>
              
              {/* Actions */}
              <div className="flex justify-end gap-2 mt-6">
                <button
                  onClick={() => setSelectedViolation(null)}
                  className="px-4 py-2 text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition"
                >
                  Close
                </button>
                {selectedViolation.status === "Active" && (
                  <button
                    onClick={() => {
                      handleResolve(selectedViolation.id);
                      setSelectedViolation(null);
                    }}
                    className="px-4 py-2 bg-green-500 text-white rounded-lg hover:bg-green-600 transition flex items-center gap-2"
                  >
                    <CheckCircle className="w-4 h-4" />
                    Mark as Resolved
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
