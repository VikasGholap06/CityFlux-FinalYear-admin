"use client";

import { useEffect, useState } from "react";
import { onAuthStateChanged, signOut } from "firebase/auth";
import { doc, getDoc, collection, getDocs } from "firebase/firestore";
import { auth, db } from "../../services/firebase";
import { useRouter } from "next/navigation";

import Sidebar from "../components/Sidebar";
import CityMap from "../components/CityMap";
import TrafficStatus from "../components/TrafficStatus";
import ParkingMonitor from "../components/ParkingMonitor";
import ReportsChart from "../components/ReportsChart";
import ReportsTable from "../components/ReportsTable";
import AlertSender from "../components/AlertSender";
import AIChat from "../components/AIChat";

import { listenReports } from "../../services/reportService";

export default function Dashboard(){

const [reports,setReports] = useState([]);
const [loading,setLoading] = useState(true);
const [adminName,setAdminName] = useState("");
const [units,setUnits] = useState(0);

const router = useRouter();

useEffect(()=>{

// 🔐 Check login + role

const unsubAuth = onAuthStateChanged(auth, async (user)=>{

if(!user){
router.push("/admin/login");
return;
}

try{

const userDoc = await getDoc(doc(db,"users",user.uid));

if(!userDoc.exists()){
router.push("/admin/login");
return;
}

const userData = userDoc.data();

if(userData.role !== "admin"){
router.push("/admin/login");
return;
}

setAdminName(userData.name);

setLoading(false);

}catch(e){

console.error(e);
router.push("/admin/login");

}

});


// 📡 Listen reports

const unsubReports = listenReports((data)=>{
setReports(data || []);
});


// 🚔 Fetch police units (Fixed method)

async function loadUnits(){

const snapshot = await getDocs(collection(db,"users"));

let policeCount = 0;

snapshot.forEach((doc)=>{
const data = doc.data();

if(data.role === "police"){
policeCount++;
}
});

setUnits(policeCount);

}

loadUnits();

return ()=>{
unsubAuth();
unsubReports();
};

},[]);


// 🔐 Logout function

async function handleLogout(){

await signOut(auth);

router.push("/admin/login");

}


// 🔄 Loading

if(loading){

return(

<div className="flex items-center justify-center min-h-screen">

<p className="text-gray-500 text-lg">
Loading Admin Dashboard...
</p>

</div>

);

}


// 📊 Reports counts

const totalReports = reports.length;

const pending = reports.filter(r=>r.status === "Pending").length;

const progress = reports.filter(r=>r.status === "In Progress").length;

const resolved = reports.filter(r=>r.status === "Resolved").length;

const activeReports = pending + progress;


return(

<div className="flex min-h-screen bg-gray-100">

<Sidebar/>

<div className="flex-1 p-10">


{/* HEADER */}

<div className="flex justify-between items-center mb-10">

<div>

<h1 className="text-2xl font-semibold text-gray-800">
Hello, {adminName} 👋
</h1>

<p className="text-gray-500">
Chh. Sambhaji Nagar Smart City Control Panel
</p>

</div>

<div className="flex gap-6 text-sm items-center">

<div className="app-card px-4 py-2">
🌡 35°C
</div>

<div className="app-card px-4 py-2">
📍 Active Reports: {activeReports}
</div>

<div className="app-card px-4 py-2">
🚔 Units: {units}
</div>

<button
onClick={handleLogout}
className="bg-red-500 text-white px-4 py-2 rounded-lg"
>
Logout
</button>

</div>

</div>


{/* TITLE */}

<h1 className="text-4xl font-bold mb-10 text-blue-600">
Chh. Sambhaji Nagar • Command Center
</h1>



{/* KPI CARDS */}

<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-10">

<div className="kpi-card">
<p className="text-gray-500">Total Reports</p>
<p className="text-3xl font-bold text-gray-900">{totalReports}</p>
</div>

<div className="kpi-card">
<p className="text-gray-500">Pending Issues</p>
<p className="text-3xl font-bold text-orange-500">{pending}</p>
</div>

<div className="kpi-card">
<p className="text-gray-500">In Progress</p>
<p className="text-3xl font-bold text-blue-500">{progress}</p>
</div>

<div className="kpi-card">
<p className="text-gray-500">Resolved</p>
<p className="text-3xl font-bold text-green-600">{resolved}</p>
</div>

</div>



{/* COMMAND CENTER */}

<div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-10">

<div className="app-card">

<h2 className="section-title">
🗺 Smart City Map • Sambhaji Nagar
</h2>

<CityMap/>

</div>

<div className="app-card">

<h2 className="section-title">
🚦 Traffic Monitoring
</h2>

<TrafficStatus/>

</div>

</div>



{/* CITY SYSTEMS */}

<div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-10">

<div className="app-card">

<h2 className="section-title">
🅿 Parking Live Status
</h2>

<ParkingMonitor/>

</div>

<div className="app-card">

<h2 className="section-title">
📊 Reports Analytics
</h2>

<ReportsChart/>

</div>

</div>



{/* REPORTS */}

<div className="app-card mb-10">

<h2 className="section-title">
📍 Citizen Reports
</h2>

<ReportsTable/>

</div>



{/* ALERT SYSTEM */}

<div className="app-card">

<h2 className="section-title">
🚨 Broadcast Emergency Alert
</h2>

<AlertSender/>

</div>

{/* AI CHAT ASSISTANT */}
<AIChat/>

</div>

</div>

)

}