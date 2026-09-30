"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import {
  LayoutDashboard,
  ParkingCircle,
  Camera,
  AlertTriangle,
  FileText,
  Bot,
  Building2,
  Shield,
} from "lucide-react";

export default function Sidebar() {
  const pathname = usePathname();

  const menuItems = [
    { href: "/dashboard", icon: LayoutDashboard, label: "Dashboard", sub: "नियंत्रण पटल" },
    { href: "/parking", icon: ParkingCircle, label: "Parking", sub: "पार्किंग व्यवस्था" },
    { href: "/cameras", icon: Camera, label: "Parking CCTV", sub: "पार्किंग कॅमेरा", badge: "LIVE" },
    { href: "/traffic-cctv", icon: Camera, label: "Traffic CCTV", sub: "वाहतूक कॅमेरा", badge: "LIVE" },
    { href: "/alerts", icon: AlertTriangle, label: "Violations", sub: "उल्लंघन", badge: "AI" },
    { href: "/reports", icon: FileText, label: "Reports", sub: "तक्रारी" },
  ];

  return (
    <div className="w-72 min-h-screen bg-gradient-to-b from-[#0a1628] via-[#0d1d35] to-[#0a1628] flex flex-col shadow-2xl">

      {/* HEADER - Government Style with Blue Background */}
      <div className="bg-[#1e40af]">
        {/* Tricolor Strip */}
        <div className="h-1.5 flex">
          <div className="flex-1 bg-[#FF9933]"></div>
          <div className="flex-1 bg-white"></div>
          <div className="flex-1 bg-[#138808]"></div>
        </div>
        
        <div className="px-4 py-3 text-center">
          <p className="text-[11px] font-bold tracking-wide uppercase" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>
            Government of Maharashtra
          </p>
          <p className="text-[11px] font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>
            महाराष्ट्र शासन
          </p>
        </div>
      </div>

      {/* LOGO & TITLE - Orange accent for Mahanagarpalika */}
      <div className="flex flex-col items-center py-6 px-4 border-b border-white/10 bg-gradient-to-b from-[#1e40af]/30 to-transparent">
        <div className="w-20 h-20 bg-white rounded-full flex items-center justify-center mb-4 overflow-hidden 
        ring-4 ring-[#FF9933] shadow-xl shadow-[#FF9933]/20">
          <img
            src="/logo.jpeg"
            alt="logo"
            className="w-[85%] h-[85%] object-contain"
          />
        </div>

        <h1 className="text-base font-extrabold text-center tracking-wide" style={{color: '#FF9933', textShadow: '1px 1px 3px rgba(0,0,0,0.5)'}}>
          छत्रपती संभाजीनगर महानगरपालिका
        </h1>
        <div className="flex items-center gap-2 mt-3 px-4 py-1.5 bg-white/10 rounded-full border border-white/20">
          <Shield className="w-3 h-3 text-white" />
          <p className="text-[10px] font-bold tracking-wide" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.3)'}}>
            SMART CITY COMMAND CENTER
          </p>
        </div>
      </div>

      {/* MENU */}
      <nav className="flex flex-col gap-2 px-4 py-5 flex-1">
        <p className="text-[10px] font-bold uppercase tracking-widest px-3 mb-2" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.5)'}}>
          Navigation Menu
        </p>
        {menuItems.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`flex items-center justify-between px-4 py-3.5 rounded-xl transition-all duration-300
            ${
              pathname === item.href
                ? "bg-gradient-to-r from-[#1e40af] to-[#3b82f6] text-white shadow-lg shadow-blue-500/30 border border-white/20"
                : "bg-white/5 text-white hover:bg-white/15 border border-transparent hover:border-white/20"
            }`}
          >
            <div className="flex items-center gap-3">
              <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${
                pathname === item.href 
                  ? "bg-white/20" 
                  : "bg-[#1e40af]/50"
              }`}>
                <item.icon className="w-5 h-5 text-white" />
              </div>
              <div>
                <p className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.4)'}}>
                  {item.label}
                </p>
                <p className="text-[11px] font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.4)'}}>
                  {item.sub}
                </p>
              </div>
            </div>

            {item.badge && (
              <span
                className={`text-[9px] px-2.5 py-1 rounded-md font-bold shadow-lg
                ${
                  item.badge === "LIVE"
                    ? "bg-red-500 text-white animate-pulse"
                    : "bg-[#FF9933] text-white"
                }`}
              >
                {item.badge}
              </span>
            )}
          </Link>
        ))}
      </nav>

      {/* AI ASSISTANT */}
      <div className="px-4 py-4 border-t border-white/10">
        <div className="flex items-center gap-3 px-4 py-3 rounded-xl bg-gradient-to-r from-[#FF9933]/20 to-[#FF9933]/10 
        cursor-pointer transition-all border border-[#FF9933]/30 hover:border-[#FF9933]/50 hover:shadow-lg hover:shadow-[#FF9933]/10">
          <div className="w-10 h-10 bg-[#FF9933] rounded-lg flex items-center justify-center shadow-lg">
            <Bot className="w-5 h-5 text-white" />
          </div>
          <div>
            <span className="text-sm font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.4)'}}>AI Assistant</span>
            <p className="text-[10px] font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.4)'}}>Powered by GPT-4</p>
          </div>
        </div>
      </div>

      {/* FOOTER */}
      <div className="px-4 py-4 bg-[#0a1628] border-t border-white/10 text-center">
        <div className="flex items-center justify-center gap-2 mb-2">
          <span className="w-2.5 h-2.5 bg-green-500 rounded-full animate-pulse shadow-lg shadow-green-500/50"></span>
          <span className="text-xs font-bold" style={{color: '#ffffff'}}>System Online</span>
        </div>
        <p className="text-[10px] font-bold" style={{color: '#ffffff', textShadow: '1px 1px 2px rgba(0,0,0,0.4)'}}>© 2024 CSMC • All Rights Reserved</p>
      </div>
    </div>
  );
}
