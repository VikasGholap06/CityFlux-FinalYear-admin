"use client";

import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  AreaChart, Area, Legend, Cell
} from "recharts";
import { useEffect, useState } from "react";
import { listenReports } from "../../services/reportService";
import { TrendingUp, TrendingDown, AlertCircle, CheckCircle2, Clock, BarChart3, Activity, Target } from "lucide-react";

export default function ReportsChart(){

const [reports, setReports] = useState([]);
const [activeView, setActiveView] = useState("overview");
const [hoveredStat, setHoveredStat] = useState(null);

useEffect(()=>{
  const unsubscribe = listenReports((data)=>{
    setReports(data || []);
  });
  return ()=>unsubscribe();
},[]);

// Count by status
const pending = reports.filter(r=>r.status === "Pending").length;
const progress = reports.filter(r=>r.status === "In Progress").length;
const resolved = reports.filter(r=>r.status === "Resolved").length;
const total = pending + progress + resolved;

// Category breakdown
const categoryData = reports.reduce((acc, report) => {
  const category = report.category || "Other";
  acc[category] = (acc[category] || 0) + 1;
  return acc;
}, {});

const barChartData = Object.entries(categoryData).map(([name, value]) => ({
  name: name.length > 12 ? name.slice(0, 12) + "..." : name,
  fullName: name,
  count: value,
})).sort((a, b) => b.count - a.count).slice(0, 6);

// Stats cards data
const statsData = [
  { 
    id: "pending",
    label: "प्रलंबित", 
    sublabel: "Pending",
    value: pending, 
    icon: AlertCircle,
    color: "from-amber-500 to-orange-500",
    bgColor: "bg-amber-50",
    borderColor: "border-amber-400",
    textColor: "text-amber-700",
    percent: total > 0 ? Math.round((pending / total) * 100) : 0
  },
  { 
    id: "progress",
    label: "प्रगतीपथावर", 
    sublabel: "In Progress",
    value: progress, 
    icon: Clock,
    color: "from-blue-500 to-indigo-500",
    bgColor: "bg-blue-50",
    borderColor: "border-blue-400",
    textColor: "text-blue-700",
    percent: total > 0 ? Math.round((progress / total) * 100) : 0
  },
  { 
    id: "resolved",
    label: "निराकरण", 
    sublabel: "Resolved",
    value: resolved, 
    icon: CheckCircle2,
    color: "from-emerald-500 to-green-500",
    bgColor: "bg-emerald-50",
    borderColor: "border-emerald-400",
    textColor: "text-emerald-700",
    percent: total > 0 ? Math.round((resolved / total) * 100) : 0
  }
];

// Resolution rate
const resolutionRate = total > 0 ? Math.round((resolved / total) * 100) : 0;

// Custom tooltip for bar chart
const CustomTooltip = ({ active, payload }) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-white px-4 py-3 rounded-xl shadow-xl border-2 border-[#1e40af]">
        <p className="font-bold text-[#0f172a]">{payload[0].payload.fullName}</p>
        <p className="text-[#1e40af] text-sm mt-1 font-bold">
          <span className="font-extrabold text-[#0f172a]">{payload[0].value}</span> reports
        </p>
      </div>
    );
  }
  return null;
};

return(
<div className="space-y-4">

  {/* View Toggle Tabs */}
  <div className="flex items-center gap-2 p-1 bg-blue-100 rounded-xl w-fit border border-blue-300">
    <button
      onClick={() => setActiveView("overview")}
      className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-bold transition-all ${
        activeView === "overview" 
          ? "bg-[#1e40af] text-white shadow-lg" 
          : "text-[#0f172a] hover:bg-blue-200"
      }`}
    >
      <Activity className="w-4 h-4" />
      Overview
    </button>
    <button
      onClick={() => setActiveView("categories")}
      className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-bold transition-all ${
        activeView === "categories" 
          ? "bg-[#1e40af] text-white shadow-lg" 
          : "text-[#0f172a] hover:bg-blue-200"
      }`}
    >
      <BarChart3 className="w-4 h-4" />
      Categories
    </button>
  </div>

  {activeView === "overview" ? (
    <>
      {/* Interactive Stats Cards */}
      <div className="grid grid-cols-3 gap-3">
        {statsData.map((stat, index) => (
          <div 
            key={stat.id}
            onMouseEnter={() => setHoveredStat(stat.id)}
            onMouseLeave={() => setHoveredStat(null)}
            className={`relative overflow-hidden rounded-xl p-4 border-2 cursor-pointer
            transition-all duration-300 ${stat.bgColor} ${stat.borderColor}
            ${hoveredStat === stat.id ? "scale-105 shadow-xl" : "hover:shadow-lg"}`}
          >
            {/* Background gradient on hover */}
            <div className={`absolute inset-0 bg-gradient-to-br ${stat.color} opacity-0 
            transition-opacity duration-300 ${hoveredStat === stat.id ? "opacity-10" : ""}`}></div>
            
            <div className="relative z-10">
              <div className="flex items-center justify-between mb-2">
                <stat.icon className={`w-8 h-8 ${stat.textColor}`} />
                <span className={`text-xs font-bold px-2 py-1 rounded-full bg-white/80 ${stat.textColor}`}>
                  {stat.percent}%
                </span>
              </div>
              <p className="text-3xl font-extrabold text-[#0f172a]">{stat.value}</p>
              <p className={`text-sm font-bold ${stat.textColor} mt-1`}>{stat.label}</p>
              <p className="text-xs text-[#0f172a] font-bold">{stat.sublabel}</p>
            </div>
            
            {/* Progress bar */}
            <div className="mt-3 h-1.5 bg-white/60 rounded-full overflow-hidden">
              <div 
                className={`h-full bg-gradient-to-r ${stat.color} rounded-full transition-all duration-500`}
                style={{ width: `${stat.percent}%` }}
              ></div>
            </div>
          </div>
        ))}
      </div>

      {/* Resolution Rate Indicator */}
      <div className="bg-gradient-to-r from-[#0a1628] to-[#1e3a5f] rounded-xl p-4 text-white">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-white/30 rounded-xl flex items-center justify-center">
              <Target className="w-6 h-6 text-white" />
            </div>
            <div>
              <p className="text-sm font-bold text-white" style={{textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>Resolution Rate</p>
              <p className="text-xs text-white font-bold" style={{textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>निराकरण दर</p>
            </div>
          </div>
          <div className="text-right">
            <p className="text-4xl font-extrabold text-white" style={{textShadow: '2px 2px 4px rgba(0,0,0,0.3)'}}>{resolutionRate}%</p>
            <div className="flex items-center gap-1 justify-end mt-1">
              {resolutionRate >= 50 ? (
                <>
                  <TrendingUp className="w-4 h-4 text-green-400" />
                  <span className="text-xs text-green-400 font-bold">Good</span>
                </>
              ) : (
                <>
                  <TrendingDown className="w-4 h-4 text-amber-400" />
                  <span className="text-xs text-amber-400 font-bold">Needs Attention</span>
                </>
              )}
            </div>
          </div>
        </div>
        
        {/* Large progress bar */}
        <div className="mt-4 h-3 bg-white/20 rounded-full overflow-hidden">
          <div 
            className="h-full bg-gradient-to-r from-emerald-400 to-green-500 rounded-full transition-all duration-1000"
            style={{ width: `${resolutionRate}%` }}
          ></div>
        </div>
        <div className="flex justify-between mt-2 text-xs text-white font-bold">
          <span>0%</span>
          <span className="text-yellow-300">Target: 80%</span>
          <span>100%</span>
        </div>
      </div>
    </>
  ) : (
    /* Category Bar Chart */
    <div className="bg-white rounded-xl p-4 border-2 border-blue-200">
      <div className="flex items-center gap-2 mb-4">
        <BarChart3 className="w-5 h-5 text-[#1e40af]" />
        <div>
          <h4 className="font-bold text-[#0f172a]">Reports by Category</h4>
          <p className="text-xs text-[#1e40af] font-bold">श्रेणीनुसार तक्रारी</p>
        </div>
      </div>
      
      {barChartData.length > 0 ? (
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={barChartData} layout="vertical" margin={{ left: 0, right: 20 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={false} />
            <XAxis type="number" tick={{ fontSize: 11, fill: "#0f172a", fontWeight: 700 }} />
            <YAxis 
              type="category" 
              dataKey="name" 
              tick={{ fontSize: 11, fill: "#0f172a", fontWeight: 700 }}
              width={100}
            />
            <Tooltip content={<CustomTooltip />} />
            <Bar 
              dataKey="count" 
              radius={[0, 8, 8, 0]}
              maxBarSize={30}
            >
              {barChartData.map((entry, index) => (
                <Cell 
                  key={`cell-${index}`} 
                  fill={index % 2 === 0 ? "#1e40af" : "#3b82f6"}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <div className="h-48 flex items-center justify-center text-[#0f172a]">
          <p className="font-bold">No category data available</p>
        </div>
      )}
    </div>
  )}

  {/* Quick Stats Footer */}
  <div className="flex items-center justify-between px-4 py-3 bg-[#1e40af] rounded-xl">
    <div className="flex items-center gap-6">
      <div className="text-center">
        <p className="text-xl font-extrabold text-white" style={{textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>{total}</p>
        <p className="text-[10px] text-white font-bold">TOTAL</p>
      </div>
      <div className="w-px h-8 bg-white/30"></div>
      <div className="text-center">
        <p className="text-xl font-extrabold text-yellow-300" style={{textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>{pending + progress}</p>
        <p className="text-[10px] text-yellow-300 font-bold">ACTIVE</p>
      </div>
    </div>
    <div className="flex items-center gap-2 px-3 py-1.5 bg-white/20 rounded-lg">
      <Activity className="w-4 h-4 text-white" />
      <span className="text-xs font-bold text-white">Live Analytics</span>
    </div>
  </div>

</div>
)

}