"use client";

import Sidebar from "../components/Sidebar";
import ParkingMonitor from "../components/ParkingMonitor";

export default function ParkingPage(){

return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">

<h1 className="text-3xl font-bold mb-6">
🅿 Parking Management
</h1>

<div className="app-card">

<ParkingMonitor/>

</div>

</div>

</div>

)

}