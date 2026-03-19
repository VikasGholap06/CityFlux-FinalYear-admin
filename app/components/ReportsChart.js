"use client";

import { PieChart, Pie, Cell, ResponsiveContainer } from "recharts";
import { useEffect, useState } from "react";
import { listenReports } from "../../services/reportService";

export default function ReportsChart(){

const [reports,setReports] = useState([]);

useEffect(()=>{

const unsubscribe = listenReports((data)=>{
setReports(data || []);
});

return ()=>unsubscribe();

},[]);


// 🔹 Firebase data count

const pending = reports.filter(r=>r.status === "Pending").length;
const progress = reports.filter(r=>r.status === "In Progress").length;
const resolved = reports.filter(r=>r.status === "Resolved").length;


const data = [
  { name: "Pending", value: pending, color: "#f59e0b" },
  { name: "In Progress", value: progress, color: "#3b82f6" },
  { name: "Resolved", value: resolved, color: "#10b981" }
];

const total = data.reduce((sum, item) => sum + item.value, 0);

return(

<div className="flex items-center justify-between">


{/* Donut Chart */}

<div className="relative w-56 h-56">

<ResponsiveContainer>

<PieChart>

<Pie
data={data}
dataKey="value"
cx="50%"
cy="50%"
innerRadius={70}
outerRadius={95}
paddingAngle={2}
cornerRadius={12}
stroke="none"
>

{data.map((entry,index)=>(
<Cell key={index} fill={entry.color}/>
))}

</Pie>

</PieChart>

</ResponsiveContainer>


{/* Center text */}

<div className="absolute inset-0 flex flex-col items-center justify-center">

<p className="text-3xl font-bold text-gray-900">
{total}
</p>

<p className="text-gray-500 text-sm">
Reports
</p>

</div>

</div>


{/* Legend */}

<div className="space-y-4">

{data.map((item,index)=>{

const percent = total === 0 ? 0 : Math.round((item.value / total) * 100);

return(

<div key={index} className="flex items-center justify-between gap-6">

<div className="flex items-center gap-2">

<div
className="w-3 h-3 rounded-full"
style={{background:item.color}}
></div>

<p className="text-gray-700 text-sm">
{item.name}
</p>

</div>

<p className="text-gray-600 text-sm">
{item.value} ({percent}%)
</p>

</div>

)

})}

</div>

</div>

)

}