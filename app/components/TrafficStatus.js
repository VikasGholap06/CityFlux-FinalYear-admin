"use client";

export default function TrafficStatus(){

const traffic=[
{road:"NH-65",level:"HIGH"},
{road:"Railway Station Road",level:"MEDIUM"},
{road:"Market Area",level:"LOW"}
]

return(

<div>

<h2 className="text-lg font-bold mb-4">
Traffic Monitoring
</h2>

{traffic.map((t,i)=>(

<div key={i} className="flex justify-between py-2 border-b border-gray-600">

<span>{t.road}</span>

<span
className={
t.level==="HIGH"
?"text-red-400"
:t.level==="MEDIUM"
?"text-yellow-400"
:"text-green-400"
}
>
{t.level}
</span>

</div>

))}

</div>

)

}