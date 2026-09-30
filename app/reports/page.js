"use client";

import Sidebar from "../components/Sidebar";
import ReportsTable from "../components/ReportsTable";
import ReportsChart from "../components/ReportsChart";
import { FileText, BarChart3 } from "lucide-react";

export default function ReportsPage(){

return(

<div className="flex min-h-screen bg-[#f1f5f9]">

<Sidebar/>

<div className="flex-1 flex flex-col">

{/* Header with Blue Background */}
<div className="bg-gradient-to-r from-[#0a1628] via-[#1e3a5f] to-[#0a1628] shadow-xl">
  <div className="h-1.5 flex">
    <div className="flex-1 bg-[#FF9933]"></div>
    <div className="flex-1 bg-white"></div>
    <div className="flex-1 bg-[#138808]"></div>
  </div>
  <div className="px-6 py-5">
    <div className="flex items-center gap-4">
      <div className="w-12 h-12 bg-white/20 rounded-xl flex items-center justify-center">
        <FileText className="w-6 h-6 text-white" />
      </div>
      <div>
        <h1 className="text-xl font-extrabold text-white">
          नागरिक तक्रारी • Citizen Reports
        </h1>
        <p className="text-sm text-white/80 font-semibold">
          View and manage all citizen complaints and reports
        </p>
      </div>
    </div>
  </div>
</div>

<div className="flex-1 p-6 overflow-auto">

{/* Analytics Section */}
<div className="bg-white rounded-xl border border-gray-200 overflow-hidden mb-5 shadow-lg">
  <div className="bg-gradient-to-r from-[#FF9933] to-amber-500 px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/20 rounded-lg flex items-center justify-center">
      <BarChart3 className="w-5 h-5 text-white" />
    </div>
    <div>
      <h2 className="text-white font-bold">Reports Analytics</h2>
      <p className="text-white/80 text-xs font-medium">अहवाल विश्लेषण • Interactive Dashboard</p>
    </div>
  </div>
  <div className="p-5">
    <ReportsChart/>
  </div>
</div>

{/* Reports Table */}
<div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-lg">
  <div className="bg-gradient-to-r from-[#1e40af] to-[#3b82f6] px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/20 rounded-lg flex items-center justify-center">
      <FileText className="w-5 h-5 text-white" />
    </div>
    <div>
      <h2 className="text-white font-bold">All Reports</h2>
      <p className="text-white/80 text-xs font-medium">सर्व तक्रारी • Manage & Track</p>
    </div>
  </div>
  <div className="p-5">
    <ReportsTable/>
  </div>
</div>

</div>

{/* Footer */}
<div className="bg-gradient-to-r from-[#0a1628] via-[#1e3a5f] to-[#0a1628] px-6 py-3 border-t border-white/10">
  <div className="flex justify-between items-center">
    <p className="text-xs text-white/80 font-medium">
      © 2024 छत्रपती संभाजीनगर <span className="text-[#FF9933]">महानगरपालिका</span>
    </p>
    <p className="text-xs text-white/60 font-medium">
      Powered by <span className="text-[#FF9933] font-bold">Smart City Mission</span>
    </p>
  </div>
</div>

</div>

</div>

)

}
