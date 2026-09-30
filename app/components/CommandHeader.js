"use client";

export default function CommandHeader(){

  return(

    <div className="bg-slate-900 text-white p-5 rounded-xl shadow mb-6">

      <div className="flex justify-between items-center">

        <h1 className="text-2xl font-bold">
          Chhatrapati Sambhajinagar Municipal Corporation • Command Center
        </h1>

        <div className="flex gap-6 text-sm">

          <span>🚦 Traffic: Moderate</span>
          <span>📍 Active Reports: 18</span>
          <span>👮 Police Units: 12</span>
          <span>🌡 35°C</span>

        </div>

      </div>

    </div>

  )
}
