"use client";

import { useEffect, useState } from "react";
import { listenReports } from "../../services/reportService";
import { 
  MapPin, 
  Clock, 
  User, 
  Image as ImageIcon, 
  AlertCircle,
  CheckCircle2,
  Timer,
  Eye,
  X,
  ExternalLink
} from "lucide-react";
import { usePersistentState } from "./usePersistentState";

export default function ReportsTable(){

  const [reports, setReports] = useState([]);
  const [selectedReport, setSelectedReport] = usePersistentState("reports.selectedReport", null);
  const [filter, setFilter] = usePersistentState("reports.filter", "all");

  useEffect(()=>{
    const unsubscribe = listenReports((data)=>{
      setReports(data || []);
    });
    return ()=>unsubscribe();
  },[]);

  const filteredReports = reports.filter(r => {
    if (filter === "all") return true;
    return r.status === filter;
  });

  const getStatusStyle = (status) => {
    switch(status) {
      case "Pending": return "bg-amber-100 text-amber-700 border-amber-200";
      case "In Progress": return "bg-blue-100 text-blue-700 border-blue-200";
      case "Resolved": return "bg-green-100 text-green-700 border-green-200";
      default: return "bg-gray-100 text-gray-700 border-gray-200";
    }
  };

  const getPriorityStyle = (priority) => {
    switch(priority) {
      case "high": return "bg-red-100 text-red-700";
      case "medium": return "bg-amber-100 text-amber-700";
      case "low": return "bg-green-100 text-green-700";
      default: return "bg-gray-100 text-gray-700";
    }
  };

  const formatDate = (timestamp) => {
    if (!timestamp) return "N/A";
    const date = timestamp.toDate ? timestamp.toDate() : new Date(timestamp);
    return date.toLocaleDateString('en-IN', { 
      day: 'numeric', 
      month: 'short', 
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const pendingCount = reports.filter(r => r.status === "Pending").length;
  const progressCount = reports.filter(r => r.status === "In Progress").length;
  const resolvedCount = reports.filter(r => r.status === "Resolved").length;

  return(
    <div className="bg-white rounded-lg border border-[#e5e7eb]">

      {/* Header */}
      <div className="p-4 border-b border-[#e5e7eb]">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-bold text-[#1e40af] flex items-center gap-2">
              <MapPin className="w-5 h-5" />
              Citizen Reports
            </h2>
            <p className="text-xs text-gray-500 mt-1">नागरिक तक्रारी • All complaints from citizens</p>
          </div>
          <span className="px-3 py-1 bg-[#1e40af] text-white text-sm font-semibold rounded">
            {reports.length} Total
          </span>
        </div>

        {/* Filter Tabs */}
        <div className="flex gap-2 flex-wrap">
          <button 
            onClick={() => setFilter("all")}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-all ${
              filter === "all" 
                ? "bg-[#1e40af] text-white border-[#1e40af]" 
                : "bg-white text-[#1e40af] border-[#1e40af] hover:bg-[#f0f7ff]"
            }`}
          >
            All ({reports.length})
          </button>
          <button 
            onClick={() => setFilter("Pending")}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-all ${
              filter === "Pending" 
                ? "bg-amber-500 text-white border-amber-500" 
                : "bg-white text-amber-600 border-amber-300 hover:bg-amber-50"
            }`}
          >
            Pending ({pendingCount})
          </button>
          <button 
            onClick={() => setFilter("In Progress")}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-all ${
              filter === "In Progress" 
                ? "bg-blue-500 text-white border-blue-500" 
                : "bg-white text-blue-600 border-blue-300 hover:bg-blue-50"
            }`}
          >
            In Progress ({progressCount})
          </button>
          <button 
            onClick={() => setFilter("Resolved")}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-all ${
              filter === "Resolved" 
                ? "bg-green-500 text-white border-green-500" 
                : "bg-white text-green-600 border-green-300 hover:bg-green-50"
            }`}
          >
            Resolved ({resolvedCount})
          </button>
        </div>
      </div>

      {/* Reports List */}
      {filteredReports.length === 0 ? (
        <div className="text-gray-500 text-center py-12">
          <AlertCircle className="w-12 h-12 mx-auto mb-3 text-gray-300" />
          <p className="font-semibold">No reports found</p>
          <p className="text-sm text-gray-400">Reports will appear here when submitted by citizens</p>
        </div>
      ) : (
        <div className="divide-y divide-[#e5e7eb]">
          {filteredReports.map((report) => (
            <div 
              key={report.id} 
              className="p-4 hover:bg-[#f8fafc] transition-colors cursor-pointer"
              onClick={() => setSelectedReport(report)}
            >
              <div className="flex gap-4">
                {/* Image Thumbnail */}
                <div className="w-20 h-20 bg-gray-100 rounded-lg overflow-hidden flex-shrink-0 border border-[#e5e7eb]">
                  {report.imageUrl || (report.imageUrls && report.imageUrls[0]) ? (
                    <img 
                      src={report.imageUrl || report.imageUrls[0]} 
                      alt="Report" 
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center">
                      <ImageIcon className="w-8 h-8 text-gray-300" />
                    </div>
                  )}
                </div>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-2 mb-1">
                    <h3 className="font-semibold text-[#1e40af] truncate">{report.title}</h3>
                    <span className={`px-2 py-0.5 text-[10px] font-bold rounded border flex-shrink-0 ${getStatusStyle(report.status)}`}>
                      {report.status}
                    </span>
                  </div>

                  <p className="text-sm text-gray-600 line-clamp-2 mb-2">{report.description}</p>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-gray-500">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {formatDate(report.timestamp)}
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${getPriorityStyle(report.priority)}`}>
                      {report.priority || "medium"} priority
                    </span>
                    <span className="px-2 py-0.5 bg-gray-100 text-gray-600 rounded text-[10px] font-semibold">
                      {report.type?.replace(/_/g, " ")}
                    </span>
                    {report.latitude && report.longitude && (
                      <span className="flex items-center gap-1 text-[#1e40af]">
                        <MapPin className="w-3 h-3" />
                        Location Available
                      </span>
                    )}
                  </div>
                </div>

                {/* View Button */}
                <button 
                  className="flex-shrink-0 px-3 py-1.5 bg-[#1e40af] text-white text-xs font-semibold rounded hover:bg-[#1e3a8a] transition-colors flex items-center gap-1"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedReport(report);
                  }}
                >
                  <Eye className="w-3 h-3" />
                  View
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Report Detail Modal */}
      {selectedReport && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto">
            {/* Modal Header */}
            <div className="p-4 border-b border-[#e5e7eb] flex items-center justify-between sticky top-0 bg-white">
              <h2 className="text-lg font-bold text-[#1e40af]">Report Details</h2>
              <button 
                onClick={() => setSelectedReport(null)}
                className="p-1 hover:bg-gray-100 rounded"
              >
                <X className="w-5 h-5 text-gray-500" />
              </button>
            </div>

            {/* Modal Content */}
            <div className="p-4">
              {/* Image */}
              {(selectedReport.imageUrl || (selectedReport.imageUrls && selectedReport.imageUrls.length > 0)) && (
                <div className="mb-4">
                  <img 
                    src={selectedReport.imageUrl || selectedReport.imageUrls[0]} 
                    alt="Report Evidence" 
                    className="w-full h-64 object-cover rounded-lg border border-[#e5e7eb]"
                  />
                  {selectedReport.imageUrls && selectedReport.imageUrls.length > 1 && (
                    <div className="flex gap-2 mt-2">
                      {selectedReport.imageUrls.slice(1).map((url, idx) => (
                        <img 
                          key={idx}
                          src={url} 
                          alt={`Evidence ${idx + 2}`}
                          className="w-16 h-16 object-cover rounded border border-[#e5e7eb]"
                        />
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Title & Status */}
              <div className="flex items-start justify-between gap-3 mb-4">
                <h3 className="text-xl font-bold text-[#1e40af]">{selectedReport.title}</h3>
                <span className={`px-3 py-1 text-sm font-bold rounded border ${getStatusStyle(selectedReport.status)}`}>
                  {selectedReport.status}
                </span>
              </div>

              {/* Description */}
              <div className="mb-4 p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                <p className="text-sm font-semibold text-gray-700 mb-1">Description:</p>
                <p className="text-gray-600">{selectedReport.description}</p>
              </div>

              {/* Details Grid */}
              <div className="grid grid-cols-2 gap-3 mb-4">
                <div className="p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                  <p className="text-xs text-gray-500 mb-1">Type</p>
                  <p className="font-semibold text-[#1e40af]">{selectedReport.type?.replace(/_/g, " ")}</p>
                </div>
                <div className="p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                  <p className="text-xs text-gray-500 mb-1">Priority</p>
                  <p className={`font-semibold capitalize ${
                    selectedReport.priority === "high" ? "text-red-600" : 
                    selectedReport.priority === "medium" ? "text-amber-600" : "text-green-600"
                  }`}>{selectedReport.priority || "Medium"}</p>
                </div>
                <div className="p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                  <p className="text-xs text-gray-500 mb-1">Submitted On</p>
                  <p className="font-semibold text-gray-700">{formatDate(selectedReport.timestamp)}</p>
                </div>
                <div className="p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                  <p className="text-xs text-gray-500 mb-1">Report ID</p>
                  <p className="font-mono text-xs text-gray-600 truncate">{selectedReport.id}</p>
                </div>
              </div>

              {/* Location */}
              {selectedReport.latitude && selectedReport.longitude && (
                <div className="mb-4 p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                  <p className="text-xs text-gray-500 mb-1">Location</p>
                  <div className="flex items-center justify-between">
                    <p className="font-mono text-sm text-gray-600">
                      {selectedReport.latitude.toFixed(6)}, {selectedReport.longitude.toFixed(6)}
                    </p>
                    <a 
                      href={`https://maps.google.com/?q=${selectedReport.latitude},${selectedReport.longitude}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-1 text-sm text-[#1e40af] font-semibold hover:underline"
                    >
                      <ExternalLink className="w-4 h-4" />
                      Open in Maps
                    </a>
                  </div>
                </div>
              )}

              {/* User Info */}
              <div className="p-3 bg-[#f8fafc] rounded-lg border border-[#e5e7eb]">
                <p className="text-xs text-gray-500 mb-1">Submitted By</p>
                <div className="flex items-center gap-2">
                  <User className="w-4 h-4 text-gray-400" />
                  <p className="font-mono text-sm text-gray-600">
                    {selectedReport.isAnonymous ? "Anonymous User" : (selectedReport.userId || "Unknown")}
                  </p>
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-[#e5e7eb] flex justify-end gap-2">
              <button 
                onClick={() => setSelectedReport(null)}
                className="px-4 py-2 bg-gray-100 text-gray-700 font-semibold rounded hover:bg-gray-200 transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
