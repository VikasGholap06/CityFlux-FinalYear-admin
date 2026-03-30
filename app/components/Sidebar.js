"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import {
  LayoutDashboard,
  TrafficCone,
  ParkingCircle,
  MapPin,
  Bell,
  Camera,
  Bot,
  LogOut
} from "lucide-react";

export default function Sidebar(){

const pathname = usePathname();

const menuItems = [
  { href: "/dashboard", icon: LayoutDashboard, label: "Dashboard" },
  { href: "/traffic", icon: TrafficCone, label: "Traffic" },
  { href: "/parking", icon: ParkingCircle, label: "Parking" },
  { href: "/cameras", icon: Camera, label: "Cameras", badge: "NEW" },
  { href: "/reports", icon: MapPin, label: "Reports" },
  { href: "/alerts", icon: Bell, label: "Alerts" },
];

return(

<div className="w-64 h-[95vh] m-4 rounded-2xl p-6
bg-gradient-to-b from-blue-600 to-blue-800
text-white shadow-2xl backdrop-blur-lg border border-white/20
flex flex-col">


{/* 🔥 HEADER WITH LOGO */}
<div className="flex items-center gap-1 mb-8">

  {/* LOGO */}
  <img 
    src="/logo.png"
    alt="CSNMC Logo"
    className="w-16 h-16 object-contain drop-shadow-lg 
    hover:scale-110 transition duration-300"
  />

  {/* TEXT */}
  <div className="flex flex-col justify-center">

    <h1 className="text-lg font-extrabold tracking-wide 
    bg-gradient-to-r from-white to-blue-200 
    bg-clip-text text-transparent leading-tight">
      CSNMC
    </h1>

    <p className="text-[10px] text-blue-100 opacity-80 mt-0.5 leading-tight">
      Chh. Sambhaji Nagar<br/>Municipal Corp.
    </p>

  </div>

</div>

{/* 🔥 MENU */}
<nav className="flex flex-col gap-3 flex-1">

{menuItems.map((item) => (
<Link 
key={item.href}
href={item.href}
className={`flex items-center gap-3 px-4 py-3 rounded-xl 
transition-all duration-300 group relative

${pathname === item.href
? "bg-white text-blue-700 shadow-lg scale-[1.02]"
: "bg-white/10 backdrop-blur-md hover:bg-white/20 text-white"
}`}
>
<item.icon className="w-5 h-5 group-hover:translate-x-1 transition" />
{item.label}

{item.badge && (
  <span className="absolute right-3 px-2 py-0.5 bg-green-500 text-white 
  text-[10px] font-bold rounded-full animate-pulse">
    {item.badge}
  </span>
)}
</Link>
))}

</nav>

{/* AI ASSISTANT BADGE */}
<div className="mt-auto pt-4 border-t border-white/20">
  <div className="flex items-center gap-3 px-4 py-3 bg-gradient-to-r 
  from-purple-500/30 to-blue-500/30 rounded-xl">
    <div className="w-10 h-10 bg-white/20 rounded-lg flex items-center justify-center">
      <Bot className="w-6 h-6 text-white" />
    </div>
    <div>
      <p className="text-sm font-semibold">AI Assistant</p>
      <p className="text-[10px] text-blue-200">Click 💬 to chat</p>
    </div>
  </div>
</div>

</div>

)

}