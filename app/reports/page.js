"use client";

import Sidebar from "../components/Sidebar";
import ReportsTable from "../components/ReportsTable";
import ReportsChart from "../components/ReportsChart";

export default function ReportsPage(){

return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">

<h1 className="text-3xl font-bold mb-6">
📍 Citizen Reports
</h1>

<div className="app-card mb-10">
<ReportsChart/>
</div>

<div className="app-card">
<ReportsTable/>
</div>

</div>

</div>

)

}