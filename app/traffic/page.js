"use client";

import Sidebar from "../components/Sidebar";
import TrafficStatus from "../components/TrafficStatus";
import CityMap from "../components/CityMap";

export default function TrafficPage(){

return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">

<h1 className="text-3xl font-bold mb-6">
🚦 Traffic Monitoring
</h1>

<div className="grid grid-cols-2 gap-6">

<div className="app-card">
<TrafficStatus/>
</div>

<div className="app-card">
<CityMap/>
</div>

</div>

</div>

</div>

)

}