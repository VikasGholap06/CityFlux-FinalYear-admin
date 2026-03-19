"use client";

import { MapContainer, TileLayer, Marker, Popup } from "react-leaflet";
import MarkerClusterGroup from "react-leaflet-cluster";
import { collection, onSnapshot } from "firebase/firestore";
import { db } from "../../services/firebase";
import { useEffect, useState } from "react";
import L from "leaflet";

import "leaflet/dist/leaflet.css";

export default function MapComponent(){

const [reports,setReports] = useState([]);
const [filter,setFilter] = useState("all");

const solapur = [17.6599,75.9064];

useEffect(()=>{

const unsubscribe = onSnapshot(collection(db,"reports"),(snapshot)=>{

const data = snapshot.docs.map(doc=>({
id:doc.id,
...doc.data()
}));

setReports(data);

});

return ()=>unsubscribe();

},[]);


// marker colors based on report type

function getIcon(type){

let color="blue";

if(type==="accident") color="red";
if(type==="parking") color="orange";
if(type==="traffic") color="purple";

return L.divIcon({
className:"custom-marker",
html:`<div style="
background:${color};
width:14px;
height:14px;
border-radius:50%;
border:3px solid white"></div>`
});

}

const filteredReports =
filter==="all"
? reports
: reports.filter(r=>r.type===filter);


return(

<div>

{/* FILTER BAR */}

<div style={{
marginBottom:"10px",
display:"flex",
gap:"10px"
}}>

<button onClick={()=>setFilter("all")} className="primary-btn">
All
</button>

<button onClick={()=>setFilter("accident")} className="primary-btn">
Accidents
</button>

<button onClick={()=>setFilter("parking")} className="primary-btn">
Parking
</button>

<button onClick={()=>setFilter("traffic")} className="primary-btn">
Traffic
</button>

</div>



<MapContainer
center={solapur}
zoom={13}
style={{height:"500px",width:"100%",borderRadius:"16px"}}
>

<TileLayer
url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
/>


<MarkerClusterGroup>

{filteredReports.map((report)=>{

if(!report.latitude || !report.longitude) return null;

return(

<Marker
key={report.id}
position={[report.latitude,report.longitude]}
icon={getIcon(report.type)}
>

<Popup>

<div style={{width:"220px"}}>

<h3>{report.title}</h3>

<p>{report.description}</p>

<p>
<b>Status:</b> {report.status}
</p>

<p>
<b>Type:</b> {report.type}
</p>

{report.imageUrl && (
<img
src={report.imageUrl}
style={{
width:"100%",
borderRadius:"8px",
marginTop:"6px"
}}
/>
)}

{/* ADMIN ACTIONS */}

<div style={{
marginTop:"8px",
display:"flex",
gap:"6px"
}}>

<button className="primary-btn">
Resolve
</button>

<button className="primary-btn">
Dispatch
</button>

</div>

</div>

</Popup>

</Marker>

)

})}

</MarkerClusterGroup>

</MapContainer>

</div>

)

}