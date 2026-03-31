"use client";

import Sidebar from "../components/Sidebar";
import TrafficStatus from "../components/TrafficStatus";
import CityMap from "../components/CityMap";

export default function TrafficPage(){

return(

<div className="flex min-h-screen bg-[#f8fafc]">

<Sidebar/>

<div className="flex-1 p-6">

{/* Header */}
<div className="mb-6 p-5 bg-white rounded-lg border border-[#e5e7eb]">
  <div className="flex items-center gap-3">
    <div className="w-1 h-10 bg-[#1e40af] rounded-full"></div>
    <div>
      <h1 className="text-xl font-bold text-[#1e40af]">
        वाहतूक निरीक्षण • Traffic Monitoring
      </h1>
      <p className="text-sm text-gray-500">
        Real-time traffic status and city map view
      </p>
    </div>
  </div>
</div>

<div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

<div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
  <h2 className="text-sm font-semibold text-[#1e40af] mb-4">Traffic Status</h2>
  <TrafficStatus/>
</div>

<div className="bg-white rounded-lg border border-[#e5e7eb] p-5">
  <h2 className="text-sm font-semibold text-[#1e40af] mb-4">City Map</h2>
  <CityMap/>
</div>

</div>

</div>

</div>

)

}