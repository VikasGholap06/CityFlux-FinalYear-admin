"use client";

import { useState, useEffect } from "react";
import { 
  Send, 
  AlertTriangle, 
  Bell, 
  Users, 
  Shield, 
  MapPin,
  Clock,
  CheckCircle,
  History,
  Loader2
} from "lucide-react";

export default function AlertBroadcaster() {
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [priority, setPriority] = useState("medium");
  const [target, setTarget] = useState("all");
  const [location, setLocation] = useState("");
  const [sending, setSending] = useState(false);
  const [success, setSuccess] = useState(false);
  const [alerts, setAlerts] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);

  useEffect(() => {
    fetchAlerts();
  }, []);

  const fetchAlerts = async () => {
    try {
      const res = await fetch("/api/alerts");
      const data = await res.json();
      if (data.success) {
        setAlerts(data.alerts);
      }
    } catch (error) {
      console.error("Failed to fetch alerts:", error);
    } finally {
      setLoadingHistory(false);
    }
  };

  const sendAlert = async () => {
    if (!title || !message) return;
    
    setSending(true);
    setSuccess(false);

    try {
      const res = await fetch("/api/alerts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          message,
          priority,
          target,
          location: location || null,
        }),
      });

      const data = await res.json();
      
      if (data.success) {
        setSuccess(true);
        setTitle("");
        setMessage("");
        setLocation("");
        fetchAlerts(); // Refresh history
        
        setTimeout(() => setSuccess(false), 3000);
      }
    } catch (error) {
      console.error("Failed to send alert:", error);
    } finally {
      setSending(false);
    }
  };

  const priorityColors = {
    low: "bg-green-100 text-green-700 border-green-300",
    medium: "bg-yellow-100 text-yellow-700 border-yellow-300",
    high: "bg-orange-100 text-orange-700 border-orange-300",
    critical: "bg-red-100 text-red-700 border-red-300",
  };

  const targetIcons = {
    all: <Users className="w-5 h-5" />,
    citizens: <Users className="w-5 h-5" />,
    police: <Shield className="w-5 h-5" />,
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Alert Form */}
      <div className="bg-white rounded-xl shadow-lg border border-gray-100 p-6">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-14 h-14 bg-red-100 rounded-xl flex items-center justify-center">
            <AlertTriangle className="w-7 h-7 text-red-600" />
          </div>
          <div>
            <h2 className="text-xl font-extrabold text-[#1e40af]">Broadcast Alert</h2>
            <p className="text-sm text-gray-600 font-semibold">Send emergency notifications</p>
          </div>
        </div>

        {/* Success Message */}
        {success && (
          <div className="mb-4 p-4 bg-green-50 border-2 border-green-200 rounded-xl 
          flex items-center gap-3 text-green-700 font-bold">
            <CheckCircle className="w-5 h-5" />
            Alert broadcasted successfully!
          </div>
        )}

        {/* Title */}
        <div className="mb-4">
          <label className="block text-sm font-bold text-[#1e40af] mb-2">
            Alert Title *
          </label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Road Closure - Station Road"
            className="w-full px-4 py-3 border-2 border-gray-200 rounded-xl focus:ring-2 focus:ring-blue-500 
            focus:border-blue-500 outline-none font-medium text-gray-800"
          />
        </div>

        {/* Message */}
        <div className="mb-4">
          <label className="block text-sm font-bold text-[#1e40af] mb-2">
            Message *
          </label>
          <textarea
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Describe the situation and required actions..."
            rows={4}
            className="w-full px-4 py-3 border rounded-xl focus:ring-2 focus:ring-blue-500 
            focus:border-blue-500 outline-none resize-none"
          />
        </div>

        {/* Location */}
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            <MapPin className="w-4 h-4 inline mr-1" />
            Location (Optional)
          </label>
          <input
            type="text"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="e.g., Kranti Chowk, Station Road"
            className="w-full px-4 py-3 border rounded-xl focus:ring-2 focus:ring-blue-500 
            focus:border-blue-500 outline-none"
          />
        </div>

        {/* Priority */}
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Priority Level
          </label>
          <div className="grid grid-cols-4 gap-2">
            {["low", "medium", "high", "critical"].map((p) => (
              <button
                key={p}
                onClick={() => setPriority(p)}
                className={`py-2 px-3 rounded-lg border-2 font-medium capitalize transition
                ${priority === p 
                  ? priorityColors[p] + " border-current" 
                  : "bg-gray-50 text-gray-600 border-gray-200 hover:bg-gray-100"}`}
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        {/* Target */}
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Send To
          </label>
          <div className="grid grid-cols-3 gap-2">
            {[
              { value: "all", label: "Everyone" },
              { value: "citizens", label: "Citizens" },
              { value: "police", label: "Traffic Police" },
            ].map((t) => (
              <button
                key={t.value}
                onClick={() => setTarget(t.value)}
                className={`py-3 px-4 rounded-xl border-2 font-medium transition
                flex items-center justify-center gap-2
                ${target === t.value 
                  ? "bg-blue-50 text-blue-700 border-blue-500" 
                  : "bg-gray-50 text-gray-600 border-gray-200 hover:bg-gray-100"}`}
              >
                {targetIcons[t.value]}
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {/* Send Button */}
        <button
          onClick={sendAlert}
          disabled={!title || !message || sending}
          className="w-full py-4 bg-gradient-to-r from-red-600 to-orange-600 text-white 
          rounded-xl font-bold text-lg hover:opacity-90 transition disabled:opacity-50
          flex items-center justify-center gap-3"
        >
          {sending ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              Sending...
            </>
          ) : (
            <>
              <Send className="w-5 h-5" />
              Broadcast Alert
            </>
          )}
        </button>
      </div>

      {/* Alert History */}
      <div className="bg-white rounded-xl shadow-lg border border-gray-100 p-6">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-14 h-14 bg-blue-100 rounded-xl flex items-center justify-center">
            <History className="w-7 h-7 text-[#1e40af]" />
          </div>
          <div>
            <h2 className="text-xl font-extrabold text-[#1e40af]">Recent Alerts</h2>
            <p className="text-sm text-gray-600 font-semibold">Last 50 broadcasts</p>
          </div>
        </div>

        {loadingHistory ? (
          <div className="flex items-center justify-center h-64">
            <Loader2 className="w-8 h-8 animate-spin text-blue-500" />
          </div>
        ) : alerts.length === 0 ? (
          <div className="text-center py-12 text-gray-500">
            <Bell className="w-12 h-12 mx-auto mb-3 text-gray-300" />
            <p>No alerts sent yet</p>
          </div>
        ) : (
          <div className="space-y-3 max-h-[500px] overflow-y-auto">
            {alerts.map((alert) => (
              <div
                key={alert.id}
                className="p-4 bg-gray-50 rounded-xl border border-gray-100"
              >
                <div className="flex items-start justify-between mb-2">
                  <h3 className="font-semibold text-gray-800">{alert.title}</h3>
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${priorityColors[alert.priority]}`}>
                    {alert.priority}
                  </span>
                </div>
                <p className="text-sm text-gray-600 mb-2">{alert.message}</p>
                <div className="flex items-center gap-4 text-xs text-gray-500">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    {new Date(alert.createdAt).toLocaleString()}
                  </span>
                  <span className="flex items-center gap-1">
                    {targetIcons[alert.target]}
                    {alert.target}
                  </span>
                  {alert.location && (
                    <span className="flex items-center gap-1">
                      <MapPin className="w-3 h-3" />
                      {alert.location}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
