"use client";

import Link from "next/link";

export default function Home() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-[#0a1628] via-[#1e3a5f] to-[#0a1628] flex items-center justify-center relative overflow-hidden">

      {/* Soft Background Blobs */}
      <div className="absolute top-0 left-0 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl -translate-x-1/2 -translate-y-1/2"></div>
      <div className="absolute bottom-0 right-0 w-96 h-96 bg-blue-400/10 rounded-full blur-3xl translate-x-1/2 translate-y-1/2"></div>
      <div className="absolute top-1/2 left-1/2 w-64 h-64 bg-[#FF9933]/10 rounded-full blur-3xl -translate-x-1/2 -translate-y-1/2"></div>

      {/* Tricolor top bar */}
      <div className="absolute top-0 left-0 right-0 h-1.5 bg-gradient-to-r from-[#FF9933] via-white to-[#138808]"></div>

      {/* Main Card */}
      <div className="relative z-10 bg-white p-10 rounded-2xl shadow-2xl text-center 
      max-w-xl mx-4 border border-gray-100 hover:shadow-[0_25px_60px_rgba(0,0,0,0.15)] transition duration-300">

        {/* Header */}
        <p className="text-xs text-[#1e40af] font-bold tracking-widest uppercase mb-6">
          Government of Maharashtra • महाराष्ट्र शासन
        </p>

        {/* Logo */}
        <div className="w-28 h-28 bg-white rounded-full mx-auto mb-6 
        shadow-xl flex items-center justify-center overflow-hidden
        hover:scale-105 transition ring-4 ring-[#FF9933]/30">
          <img 
            src="/logo.jpeg" 
            alt="logo" 
            className="w-[85%] h-[85%] object-contain"
          />
        </div>

        {/* Titles */}
        <h1 className="text-2xl font-extrabold text-[#1e40af]">
          छत्रपती संभाजीनगर
        </h1>
        <h2 className="text-xl font-bold text-[#FF9933] mb-3">
          महानगरपालिका
        </h2>

        <p className="text-sm text-gray-700 mb-4 font-semibold">
          Chhatrapati Sambhajinagar Municipal Corporation
        </p>

        {/* Motto */}
        <div className="inline-block px-5 py-2 bg-gradient-to-r from-orange-100 to-orange-50 rounded-full mb-6 border border-orange-200">
          <p className="text-sm text-gray-800 font-bold">
            निष्काम जन सेवाये समर्पिता
          </p>
        </div>

        {/* Divider */}
        <div className="flex items-center gap-3 mb-6">
          <div className="flex-1 h-[2px] bg-gradient-to-r from-transparent to-blue-200"></div>
          <span className="text-xs text-[#1e40af] font-bold tracking-wider">SMART CITY</span>
          <div className="flex-1 h-[2px] bg-gradient-to-l from-transparent to-blue-200"></div>
        </div>

        {/* Subtitle */}
        <p className="text-gray-700 mb-8 text-sm font-semibold">
          स्मार्ट सिटी नियंत्रण कक्ष <br />
          <span className="text-gray-500 font-medium">Smart City Command Center</span>
        </p>

        {/* CTA Button */}
        <Link
          href="/dashboard"
          className="inline-flex items-center gap-3 bg-gradient-to-r from-[#1e40af] to-[#3b82f6] 
          text-white px-8 py-4 rounded-xl font-bold text-base
          hover:from-[#1e3a8a] hover:to-[#2563eb] transition-all duration-300
          shadow-lg shadow-blue-500/30 hover:shadow-xl hover:shadow-blue-500/40 hover:-translate-y-1 group"
        >
          <span>Open Dashboard</span>

          <svg
            className="w-5 h-5 group-hover:translate-x-1 transition"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7l5 5m0 0l-5 5m5-5H6" />
          </svg>
        </Link>

        {/* Footer Links */}
        <div className="mt-8 pt-4 border-t border-gray-100 flex justify-center gap-5 text-sm text-gray-500 font-medium">
          <a href="#" className="hover:text-[#1e40af] transition">Help</a>
          <a href="#" className="hover:text-[#1e40af] transition">Contact</a>
          <a href="#" className="hover:text-[#1e40af] transition">Privacy</a>
        </div>

      </div>

      {/* Bottom Bar */}
      <div className="absolute bottom-0 left-0 right-0 bg-[#0a1628]/90 backdrop-blur border-t border-blue-900/50 text-center py-3">
        <p className="text-xs text-blue-200 font-semibold">
          © 2024 Chhatrapati Sambhajinagar Municipal Corporation
        </p>
      </div>

    </div>
  );
}
