"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import {
  LayoutDashboard,
  TrafficCone,
  ParkingCircle,
  MapPin,
  Bell
} from "lucide-react";

export default function Sidebar(){

const pathname = usePathname();

return(

<div className="w-64 h-[95vh] m-4 rounded-2xl p-6
bg-gradient-to-b from-blue-600 to-blue-800
text-white shadow-2xl backdrop-blur-lg border border-white/20">


{/* 🔥 HEADER WITH LOGO */}
<div className="flex items-center gap-1 mb-10">

  {/* LOGO */}
  <img 
    src="/logo.png"
    alt="CityFlux Logo"
    className="w-20 h-20 object-contain drop-shadow-lg 
    hover:scale-110 transition duration-300"
  />

  {/* TEXT */}
  <div className="flex flex-col justify-center -ml-2">

    <h1 className="text-2xl font-extrabold tracking-wide 
    bg-gradient-to-r from-white to-blue-200 
    bg-clip-text text-transparent leading-tight">
      CityFlux
    </h1>

    <p className="text-xs text-blue-100 opacity-80 mt-1">
      Smart City Dashboard
    </p>

  </div>

</div>

{/* 🔥 MENU */}
<nav className="flex flex-col gap-4 mt-6">

{/* DASHBOARD */}
<Link 
href="/dashboard"
className={`flex items-center gap-3 px-4 py-3 rounded-xl 
transition-all duration-300 group

${pathname === "/dashboard"
? "bg-white text-blue-700 shadow-lg scale-[1.05]"
: "bg-white/20 backdrop-blur-md hover:bg-white/30 text-white"
}`}
>
<LayoutDashboard className="w-5 h-5 group-hover:translate-x-1 transition" />
Dashboard
</Link>


{/* TRAFFIC */}
<Link 
href="/traffic"
className={`flex items-center gap-3 px-4 py-3 rounded-xl 
transition-all duration-300 group

${pathname === "/traffic"
? "bg-white text-blue-700 shadow-lg scale-[1.05]"
: "bg-white/20 backdrop-blur-md hover:bg-white/30 text-white"
}`}
>
<TrafficCone className="w-5 h-5 group-hover:translate-x-1 transition" />
Traffic
</Link>


{/* PARKING */}
<Link 
href="/parking"
className={`flex items-center gap-3 px-4 py-3 rounded-xl 
transition-all duration-300 group

${pathname === "/parking"
? "bg-white text-blue-700 shadow-lg scale-[1.05]"
: "bg-white/20 backdrop-blur-md hover:bg-white/30 text-white"
}`}
>
<ParkingCircle className="w-5 h-5 group-hover:translate-x-1 transition" />
Parking
</Link>


{/* REPORTS */}
<Link 
href="/reports"
className={`flex items-center gap-3 px-4 py-3 rounded-xl 
transition-all duration-300 group

${pathname === "/reports"
? "bg-white text-blue-700 shadow-lg scale-[1.05]"
: "bg-white/20 backdrop-blur-md hover:bg-white/30 text-white"
}`}
>
<MapPin className="w-5 h-5 group-hover:translate-x-1 transition" />
Reports
</Link>


{/* ALERTS */}
<Link 
href="/alerts"
className={`flex items-center gap-3 px-4 py-3 rounded-xl 
transition-all duration-300 group

${pathname === "/alerts"
? "bg-white text-blue-700 shadow-lg scale-[1.05]"
: "bg-white/20 backdrop-blur-md hover:bg-white/30 text-white"
}`}
>
<Bell className="w-5 h-5 group-hover:translate-x-1 transition" />
Alerts
</Link>

</nav>

</div>

)

}