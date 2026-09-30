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

import { 
  LogOut, 
  Bell, 
  Clock, 
  MapPin, 
  Users, 
  FileText, 
  AlertCircle, 
  CheckCircle2, 
  Timer,
  Activity
} from "lucide-react";

import { listenReports } from "../../services/reportService";

export default function Dashboard(){

const [reports,setReports] = useState([]);
const [loading,setLoading] = useState(true);
const [adminName,setAdminName] = useState("");
const [units,setUnits] = useState(0);
const [currentTime, setCurrentTime] = useState(new Date());

const router = useRouter();

useEffect(()=>{

// Update time every minute
const timeInterval = setInterval(() => {
  setCurrentTime(new Date());
}, 60000);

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
clearInterval(timeInterval);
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

<div className="flex items-center justify-center min-h-screen bg-gradient-to-br from-[#0a1628] to-[#050d1a]">

<div className="text-center">
  <div className="w-28 h-28 bg-white rounded-full mx-auto mb-6 shadow-2xl ring-4 ring-[#FF9933]
  flex items-center justify-center overflow-hidden">
    <img src="/logo.jpeg" alt="Logo" className="w-[85%] h-[85%] object-contain" />
  </div>
  <p className="text-white text-xl font-bold tracking-wide">
    नियंत्रण कक्ष लोड होत आहे...
  </p>
  <p className="text-white/70 text-sm font-medium mt-1">Loading Dashboard...</p>
  <div className="mt-6 flex justify-center gap-2">
    <div className="w-3 h-3 bg-[#FF9933] rounded-full animate-bounce shadow-lg"></div>
    <div className="w-3 h-3 bg-white rounded-full animate-bounce delay-100 shadow-lg"></div>
    <div className="w-3 h-3 bg-[#138808] rounded-full animate-bounce delay-200 shadow-lg"></div>
  </div>
</div>

</div>

);

}


// 📊 Reports counts

const totalReports = reports.length;

const pending = reports.filter(r=>r.status === "Pending").length;

const progress = reports.filter(r=>r.status === "In Progress").length;

const resolved = reports.filter(r=>r.status === "Resolved").length;

const activeReports = pending + progress;

// Format time in Marathi/English
const formatTime = () => {
  return currentTime.toLocaleTimeString('en-IN', { 
    hour: '2-digit', 
    minute: '2-digit',
    hour12: true 
  });
};

const formatDate = () => {
  return currentTime.toLocaleDateString('mr-IN', { 
    weekday: 'long',
    day: 'numeric', 
    month: 'long', 
    year: 'numeric'
  });
};

return(

<div className="flex min-h-screen bg-[#f8fafc]">

<Sidebar/>

<div className="flex-1 flex flex-col">

{/* TOP HEADER BAR - Professional Government Blue Style */}
<div className="bg-gradient-to-r from-[#0a1628] via-[#1e3a5f] to-[#0a1628] shadow-xl">
  
  {/* Top thin bar with tricolor */}
  <div className="h-1.5 flex">
    <div className="flex-1 bg-[#FF9933]"></div>
    <div className="flex-1 bg-white"></div>
    <div className="flex-1 bg-[#138808]"></div>
  </div>
  
  <div className="px-6 py-4">
    <div className="flex justify-between items-center">
      
      {/* Left - Title with Blue BG and White Bold Text */}
      <div className="flex items-center gap-4">
        <div className="hidden xl:flex items-center gap-3 pr-4 border-r border-white/20">
          <div className="w-14 h-14 bg-white rounded-full ring-4 ring-[#FF9933]
          flex items-center justify-center overflow-hidden shadow-xl">
            <img src="/logo.jpeg" alt="Logo" className="w-[85%] h-[85%] object-contain" />
          </div>
        </div>
        <div>
          <h1 className="text-xl font-extrabold tracking-wide" style={{color: '#FF9933'}}>
            छत्रपती संभाजीनगर महानगरपालिका
          </h1>
          <p className="text-sm font-semibold" style={{color: '#ffffff'}}>
            Chhatrapati Sambhajinagar Municipal Corporation • 
            <span className="text-[#FF9933] ml-1">Smart City Command Center</span>
          </p>
        </div>
      </div>

      {/* Right - Status & User */}
      <div className="flex items-center gap-3">
        
        {/* Date/Time */}
        <div className="hidden lg:flex items-center gap-2 px-4 py-2.5 bg-white/10 rounded-xl border border-white/20 backdrop-blur">
          <Clock className="w-4 h-4 text-[#FF9933]" />
          <div className="text-xs">
            <p className="font-bold" style={{color: '#ffffff'}}>{formatTime()}</p>
            <p className="font-medium" style={{color: '#ffffff'}}>{formatDate()}</p>
          </div>
        </div>

        {/* Quick Stats */}
        <div className="hidden md:flex items-center gap-2">
          <div className="flex items-center gap-2 px-4 py-2.5 bg-amber-500/20 rounded-xl border border-amber-500/30">
            <MapPin className="w-4 h-4 text-amber-400" />
            <span className="text-xs font-bold text-white">{activeReports} Active</span>
          </div>
          <div className="flex items-center gap-2 px-4 py-2.5 bg-green-500/20 rounded-xl border border-green-500/30">
            <Users className="w-4 h-4 text-green-400" />
            <span className="text-xs font-bold text-white">{units} Units</span>
          </div>
        </div>

        {/* Notifications */}
        <button className="relative p-2.5 bg-white/10 rounded-xl border border-white/20 hover:bg-white/20 transition">
          <Bell className="w-5 h-5 text-white" />
          {pending > 0 && (
            <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 rounded-full 
            text-[10px] font-bold flex items-center justify-center text-white animate-pulse shadow-lg">
              {pending}
            </span>
          )}
        </button>

        {/* User & Logout */}
        <div className="flex items-center gap-3 pl-3 border-l border-white/20">
          <div className="text-right hidden sm:block">
            <p className="text-sm font-bold" style={{color: '#ffffff'}}>{adminName}</p>
            <p className="text-[10px] font-medium" style={{color: '#ffffff'}}>प्रशासक • Admin</p>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 px-4 py-2.5 bg-red-500 hover:bg-red-600 
            rounded-xl transition text-sm font-bold text-white shadow-lg shadow-red-500/30"
          >
            <LogOut className="w-4 h-4" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>

      </div>
    </div>
  </div>
</div>

{/* MAIN CONTENT */}
<div className="flex-1 p-5 overflow-auto bg-[#f1f5f9]">

{/* WELCOME BANNER */}
<div className="mb-5 p-5 bg-gradient-to-r from-[#1e40af] to-[#3b82f6] rounded-xl shadow-lg shadow-blue-500/20">
  <div className="flex justify-between items-center">
    <div>
      <h2 className="text-xl font-extrabold mb-1" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>
        नमस्कार, <span className="text-[#FFD700]">{adminName}</span> 🙏
      </h2>
      <p className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>
        Welcome to Smart City Command Center • स्मार्ट सिटी नियंत्रण कक्ष
      </p>
    </div>
    <div className="flex items-center gap-2 px-4 py-2 bg-white/20 rounded-xl border border-white/30 backdrop-blur">
      <Activity className="w-5 h-5 text-green-400" />
      <span className="font-bold text-sm" style={{color: '#ffffff'}}>System Online</span>
    </div>
  </div>
</div>

{/* KPI CARDS - Professional Government Style with Enhanced UI */}
<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">

<div className="bg-gradient-to-br from-[#1e40af] to-[#3b82f6] rounded-xl p-5 shadow-lg shadow-blue-500/20
hover:shadow-xl hover:shadow-blue-500/30 transition-all hover:-translate-y-1 cursor-pointer">
  <div className="flex justify-between items-start">
    <div>
      <p className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>एकूण तक्रारी</p>
      <p className="text-sm font-bold mb-2" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>Total Reports</p>
      <p className="text-4xl font-extrabold" style={{color: '#ffffff', textShadow: '2px 2px 4px rgba(0,0,0,0.3)'}}>{totalReports}</p>
    </div>
    <div className="w-14 h-14 bg-white/30 rounded-xl flex items-center justify-center">
      <FileText className="w-7 h-7 text-white" />
    </div>
  </div>
  <div className="mt-3 h-1.5 bg-white/40 rounded-full overflow-hidden">
    <div className="h-full bg-white rounded-full" style={{width: "100%"}}></div>
  </div>
</div>

<div className="bg-gradient-to-br from-amber-500 to-orange-500 rounded-xl p-5 shadow-lg shadow-amber-500/20
hover:shadow-xl hover:shadow-amber-500/30 transition-all hover:-translate-y-1 cursor-pointer">
  <div className="flex justify-between items-start">
    <div>
      <p className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>प्रलंबित</p>
      <p className="text-sm font-bold mb-2" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>Pending Issues</p>
      <p className="text-4xl font-extrabold" style={{color: '#ffffff', textShadow: '2px 2px 4px rgba(0,0,0,0.3)'}}>{pending}</p>
    </div>
    <div className="w-14 h-14 bg-white/30 rounded-xl flex items-center justify-center">
      <AlertCircle className="w-7 h-7 text-white" />
    </div>
  </div>
  <div className="mt-3 h-1.5 bg-white/40 rounded-full overflow-hidden">
    <div className="h-full bg-white rounded-full" style={{width: totalReports > 0 ? `${(pending/totalReports)*100}%` : "0%"}}></div>
  </div>
</div>

<div className="bg-gradient-to-br from-blue-500 to-indigo-500 rounded-xl p-5 shadow-lg shadow-blue-500/20
hover:shadow-xl hover:shadow-blue-500/30 transition-all hover:-translate-y-1 cursor-pointer">
  <div className="flex justify-between items-start">
    <div>
      <p className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>प्रगतीपथावर</p>
      <p className="text-sm font-bold mb-2" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>In Progress</p>
      <p className="text-4xl font-extrabold" style={{color: '#ffffff', textShadow: '2px 2px 4px rgba(0,0,0,0.3)'}}>{progress}</p>
    </div>
    <div className="w-14 h-14 bg-white/30 rounded-xl flex items-center justify-center">
      <Timer className="w-7 h-7 text-white" />
    </div>
  </div>
  <div className="mt-3 h-1.5 bg-white/40 rounded-full overflow-hidden">
    <div className="h-full bg-white rounded-full" style={{width: totalReports > 0 ? `${(progress/totalReports)*100}%` : "0%"}}></div>
  </div>
</div>

<div className="bg-gradient-to-br from-emerald-500 to-green-500 rounded-xl p-5 shadow-lg shadow-green-500/20
hover:shadow-xl hover:shadow-green-500/30 transition-all hover:-translate-y-1 cursor-pointer">
  <div className="flex justify-between items-start">
    <div>
      <p className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>निराकरण</p>
      <p className="text-sm font-bold mb-2" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>Resolved</p>
      <p className="text-4xl font-extrabold" style={{color: '#ffffff', textShadow: '2px 2px 4px rgba(0,0,0,0.3)'}}>{resolved}</p>
    </div>
    <div className="w-14 h-14 bg-white/30 rounded-xl flex items-center justify-center">
      <CheckCircle2 className="w-7 h-7 text-white" />
    </div>
  </div>
  <div className="mt-3 h-1.5 bg-white/40 rounded-full overflow-hidden">
    <div className="h-full bg-white rounded-full" style={{width: totalReports > 0 ? `${(resolved/totalReports)*100}%` : "0%"}}></div>
  </div>
</div>

</div>


{/* SECTION TITLE */}
<div className="flex items-center gap-3 mb-5">
  <div className="w-1.5 h-10 bg-gradient-to-b from-[#FF9933] to-[#138808] rounded-full"></div>
  <div>
    <h2 className="text-lg font-extrabold text-[#0f172a]">नियंत्रण केंद्र</h2>
    <p className="text-sm text-[#1e40af] font-bold">Command Center</p>
  </div>
</div>

{/* COMMAND CENTER */}

<div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">

<div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-lg hover:shadow-xl transition-all">
  <div className="bg-gradient-to-r from-[#1e40af] to-[#3b82f6] px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/30 rounded-lg flex items-center justify-center">
      <span className="text-xl">🗺</span>
    </div>
    <div>
      <h3 className="font-bold text-sm" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>Smart City Map</h3>
      <p className="text-xs font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>शहर नकाशा • Live Monitoring</p>
    </div>
  </div>
  <div className="p-4">
    <CityMap/>
  </div>
</div>

<div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-lg hover:shadow-xl transition-all">
  <div className="bg-gradient-to-r from-[#1e40af] to-[#3b82f6] px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/30 rounded-lg flex items-center justify-center">
      <span className="text-xl">🚦</span>
    </div>
    <div>
      <h3 className="font-bold text-sm" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>Traffic Monitoring</h3>
      <p className="text-xs font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>वाहतूक निरीक्षण • Real-time</p>
    </div>
  </div>
  <div className="p-4">
    <TrafficStatus/>
  </div>
</div>

</div>


{/* CITY SYSTEMS SECTION */}
<div className="flex items-center gap-3 mb-5">
  <div className="w-1.5 h-10 bg-gradient-to-b from-[#FF9933] to-[#138808] rounded-full"></div>
  <div>
    <h2 className="text-lg font-extrabold text-[#0f172a]">शहर प्रणाली</h2>
    <p className="text-sm text-[#1e40af] font-bold">City Systems</p>
  </div>
</div>

<div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">

<div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-lg hover:shadow-xl transition-all">
  <div className="bg-gradient-to-r from-emerald-500 to-green-500 px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/30 rounded-lg flex items-center justify-center">
      <span className="text-xl">🅿</span>
    </div>
    <div>
      <h3 className="font-bold text-sm" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>Parking Status</h3>
      <p className="text-xs font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>पार्किंग स्थिती • Live</p>
    </div>
  </div>
  <div className="p-4">
    <ParkingMonitor/>
  </div>
</div>

<div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-lg hover:shadow-xl transition-all">
  <div className="bg-gradient-to-r from-[#FF9933] to-amber-500 px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/30 rounded-lg flex items-center justify-center">
      <span className="text-xl">📊</span>
    </div>
    <div>
      <h3 className="font-bold text-sm" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>Reports Analytics</h3>
      <p className="text-xs font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>अहवाल विश्लेषण • Interactive</p>
    </div>
  </div>
  <div className="p-4">
    <ReportsChart/>
  </div>
</div>

</div>


{/* REPORTS SECTION */}
<div className="flex items-center gap-3 mb-5">
  <div className="w-1.5 h-10 bg-gradient-to-b from-[#FF9933] to-[#138808] rounded-full"></div>
  <div>
    <h2 className="text-lg font-extrabold" style={{color: '#ffffff'}}>नागरिक तक्रारी</h2>
    <p className="text-sm font-bold" style={{color: '#ffffff'}}>Citizen Reports</p>
  </div>
</div>

<div className="bg-white rounded-xl border border-gray-200 overflow-hidden mb-6 shadow-lg">
  <div className="bg-gradient-to-r from-[#1e40af] to-[#3b82f6] px-5 py-4 flex items-center justify-between">
    <div className="flex items-center gap-3">
      <div className="w-10 h-10 bg-white/30 rounded-lg flex items-center justify-center">
        <span className="text-xl">📍</span>
      </div>
      <div>
        <h3 className="font-bold text-sm" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>All Reports</h3>
        <p className="text-xs font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>सर्व तक्रारी • Manage & Track</p>
      </div>
    </div>
    <span className="px-4 py-1.5 bg-white/30 rounded-xl text-xs font-bold border border-white/30" style={{color: '#ffffff'}}>
      {totalReports} Total
    </span>
  </div>
  <div className="p-4">
    <ReportsTable/>
  </div>
</div>


{/* ALERT SECTION */}
<div className="flex items-center gap-3 mb-5">
  <div className="w-1.5 h-10 bg-gradient-to-b from-red-500 to-red-600 rounded-full"></div>
  <div>
    <h2 className="text-lg font-extrabold text-[#0f172a]">आपत्कालीन सूचना</h2>
    <p className="text-sm text-red-600 font-bold">Emergency Alerts</p>
  </div>
</div>

<div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-lg">
  <div className="bg-gradient-to-r from-red-500 to-red-600 px-5 py-4 flex items-center gap-3">
    <div className="w-10 h-10 bg-white/30 rounded-lg flex items-center justify-center">
      <span className="text-xl">🚨</span>
    </div>
    <div>
      <h3 className="text-white font-bold text-sm" style={{textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>Broadcast Alert</h3>
      <p className="text-white text-xs font-bold" style={{textShadow: '1px 1px 2px rgba(0,0,0,0.2)'}}>प्रसारण सूचना • Emergency System</p>
    </div>
  </div>
  <div className="p-4">
    <AlertSender/>
  </div>
</div>

{/* AI CHAT ASSISTANT */}
<AIChat/>

</div>

{/* FOOTER */}
<div className="bg-gradient-to-r from-[#0a1628] via-[#1e3a5f] to-[#0a1628] px-6 py-4 border-t border-white/10">
  <div className="flex flex-col sm:flex-row justify-between items-center gap-2">
    <div className="flex items-center gap-3">
      <p className="text-xs text-white font-semibold">
        © 2024 छत्रपती संभाजीनगर <span className="text-[#FF9933]">महानगरपालिका</span>
      </p>
      <span className="text-white/30">|</span>
      <p className="text-xs text-white/80 font-medium">
        Chhatrapati Sambhajinagar Municipal Corporation
      </p>
    </div>
    <div className="flex items-center gap-2 text-xs text-white/70">
      <span>Powered by</span>
      <span className="font-bold text-[#FF9933]">Smart City Mission</span>
      <span className="ml-2 px-2 py-0.5 bg-green-500/20 rounded-full text-green-400 text-[10px] font-bold border border-green-500/30">
        v2.0
      </span>
    </div>
  </div>
</div>

</div>

</div>

)

}
