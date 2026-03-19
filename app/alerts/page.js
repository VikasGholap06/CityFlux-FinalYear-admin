"use client";

import Sidebar from "../components/Sidebar";
import AlertSender from "../components/AlertSender";

export default function AlertsPage(){

return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">

<h1 className="text-3xl font-bold mb-6">
🚨 Emergency Alerts
</h1>

<div className="app-card">

<AlertSender/>

</div>

</div>

</div>

)

}