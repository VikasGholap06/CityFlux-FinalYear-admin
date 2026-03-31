"use client";

import { TrendingUp, TrendingDown, Minus, MapPin, Activity } from "lucide-react";

export default function TrafficStatus(){

const traffic=[
  {road:"NH-65 (National Highway)", level:"HIGH", vehicles: 2450, trend: "up"},
  {road:"Railway Station Road", level:"MEDIUM", vehicles: 1230, trend: "down"},
  {road:"Market Area (Central)", level:"LOW", vehicles: 456, trend: "stable"},
  {road:"Kranti Chowk Junction", level:"HIGH", vehicles: 1890, trend: "up"},
  {road:"Cidco Bus Stand", level:"MEDIUM", vehicles: 980, trend: "stable"}
]

const getLevelStyles = (level) => {
  switch(level) {
    case "HIGH":
      return {
        bg: "bg-gradient-to-r from-red-500 to-red-600",
        text: "text-white",
        badge: "bg-red-100 text-red-700 border-red-300",
        bar: "bg-red-500",
        glow: "shadow-red-500/20"
      };
    case "MEDIUM":
      return {
        bg: "bg-gradient-to-r from-amber-500 to-orange-500",
        text: "text-white",
        badge: "bg-amber-100 text-amber-700 border-amber-300",
        bar: "bg-amber-500",
        glow: "shadow-amber-500/20"
      };
    case "LOW":
      return {
        bg: "bg-gradient-to-r from-emerald-500 to-green-500",
        text: "text-white",
        badge: "bg-green-100 text-green-700 border-green-300",
        bar: "bg-green-500",
        glow: "shadow-green-500/20"
      };
  }
};

const getTrendIcon = (trend) => {
  switch(trend) {
    case "up": return <TrendingUp className="w-4 h-4 text-red-500" />;
    case "down": return <TrendingDown className="w-4 h-4 text-green-500" />;
    default: return <Minus className="w-4 h-4 text-gray-400" />;
  }
};

const highCount = traffic.filter(t => t.level === "HIGH").length;
const mediumCount = traffic.filter(t => t.level === "MEDIUM").length;
const lowCount = traffic.filter(t => t.level === "LOW").length;

return(
<div className="space-y-4">
  
  {/* Summary Stats */}
  <div className="grid grid-cols-3 gap-2 p-3 bg-blue-50 rounded-xl border border-blue-200">
    <div className="text-center p-2 rounded-lg bg-red-100 border border-red-300">
      <p className="text-xl font-extrabold text-red-700">{highCount}</p>
      <p className="text-[10px] font-bold text-red-700">HIGH</p>
    </div>
    <div className="text-center p-2 rounded-lg bg-amber-100 border border-amber-300">
      <p className="text-xl font-extrabold text-amber-700">{mediumCount}</p>
      <p className="text-[10px] font-bold text-amber-700">MEDIUM</p>
    </div>
    <div className="text-center p-2 rounded-lg bg-green-100 border border-green-300">
      <p className="text-xl font-extrabold text-green-700">{lowCount}</p>
      <p className="text-[10px] font-bold text-green-700">LOW</p>
    </div>
  </div>

  {/* Traffic List */}
  <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
    {traffic.map((t, i) => {
      const styles = getLevelStyles(t.level);
      const barWidth = t.level === "HIGH" ? "90%" : t.level === "MEDIUM" ? "60%" : "30%";
      
      return (
        <div 
          key={i} 
          className={`p-3 rounded-xl border border-gray-200 hover:border-gray-300 
          bg-white hover:shadow-lg ${styles.glow} transition-all duration-300 cursor-pointer`}
        >
          <div className="flex justify-between items-start mb-2">
            <div className="flex items-center gap-2">
              <div className={`w-8 h-8 ${styles.bg} rounded-lg flex items-center justify-center`}>
                <MapPin className="w-4 h-4 text-white" />
              </div>
              <div>
                <p className="font-bold text-[#0f172a] text-sm">{t.road}</p>
                <p className="text-[11px] text-[#1e40af] font-bold">
                  ~{t.vehicles.toLocaleString()} vehicles/hr
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {getTrendIcon(t.trend)}
              <span className={`px-3 py-1 rounded-lg text-xs font-bold border ${styles.badge}`}>
                {t.level}
              </span>
            </div>
          </div>
          
          {/* Traffic intensity bar */}
          <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
            <div 
              className={`h-full ${styles.bar} rounded-full transition-all duration-500`}
              style={{ width: barWidth }}
            ></div>
          </div>
        </div>
      );
    })}
  </div>

  {/* Live indicator */}
  <div className="flex items-center justify-center gap-2 py-2 bg-[#1e40af] rounded-lg">
    <Activity className="w-4 h-4 text-white animate-pulse" />
    <span className="text-xs font-bold text-white">Real-time Traffic Data</span>
  </div>

</div>
)

}