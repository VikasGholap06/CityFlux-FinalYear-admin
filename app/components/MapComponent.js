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
const [parkingAreas, setParkingAreas] = useState([]);
const [filter,setFilter] = useState("all");

const sambhajiNagar = [19.8762, 75.3433]; // Chh. Sambhaji Nagar (Aurangabad)

useEffect(()=>{

// Listen to reports
const unsubReports = onSnapshot(collection(db,"reports"),(snapshot)=>{
const data = snapshot.docs.map(doc=>({
id:doc.id,
...doc.data()
}));
setReports(data);
});

// Listen to parking areas from Firebase
const unsubParking = onSnapshot(collection(db, "parking"), (snapshot) => {
const data = snapshot.docs.map(doc => {
  const docData = doc.data();
  
  // Handle GeoPoint or array format for location
  let locationArray = null;
  if (docData.location) {
    if (docData.location.latitude !== undefined && docData.location.longitude !== undefined) {
      // GeoPoint format
      locationArray = [docData.location.latitude, docData.location.longitude];
    } else if (Array.isArray(docData.location)) {
      // Array format
      locationArray = docData.location;
    }
  }
  
  return {
    id: doc.id,
    address: docData.address,
    totalSlots: docData.totalSlots,
    availableSlots: docData.availableSlots,
    isLegal: docData.isLegal,
    location: locationArray
  };
});
setParkingAreas(data);
});

return () => {
  unsubReports();
  unsubParking();
};

},[]);


// marker colors based on report type

function getIcon(type){

let color="blue";

if(type==="accident") color="red";
if(type==="parking") color="orange";
if(type==="traffic") color="purple";
if(type==="parking_area") color="#10b981"; // Green for parking areas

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

// Parking area icon (larger, with P symbol)
function getParkingIcon(isLegal, occupancyRate) {
const color = !isLegal ? "#ef4444" : occupancyRate > 80 ? "#f59e0b" : "#10b981";
return L.divIcon({
  className: "parking-marker",
  html: `<div style="
    background:${color};
    width:28px;
    height:28px;
    border-radius:6px;
    border:3px solid white;
    display:flex;
    align-items:center;
    justify-content:center;
    color:white;
    font-weight:bold;
    font-size:14px;
    box-shadow:0 2px 6px rgba(0,0,0,0.3)">P</div>`
});
}

const filteredReports =
filter==="all"
? reports
: filter === "parking_areas"
? [] // Show only parking areas
: reports.filter(r=>r.type===filter);

const showParkingAreas = filter === "all" || filter === "parking_areas";


return(

<div>

{/* FILTER BAR */}

<div style={{
marginBottom:"10px",
display:"flex",
gap:"10px",
flexWrap:"wrap"
}}>

<button onClick={()=>setFilter("all")} 
  className={`primary-btn ${filter === "all" ? "active" : ""}`}
  style={{background: filter === "all" ? "#2563eb" : "#64748b"}}>
All
</button>

<button onClick={()=>setFilter("accident")} 
  className={`primary-btn ${filter === "accident" ? "active" : ""}`}
  style={{background: filter === "accident" ? "#ef4444" : "#64748b"}}>
Accidents
</button>

<button onClick={()=>setFilter("parking")} 
  className={`primary-btn ${filter === "parking" ? "active" : ""}`}
  style={{background: filter === "parking" ? "#f97316" : "#64748b"}}>
Parking Issues
</button>

<button onClick={()=>setFilter("traffic")} 
  className={`primary-btn ${filter === "traffic" ? "active" : ""}`}
  style={{background: filter === "traffic" ? "#8b5cf6" : "#64748b"}}>
Traffic
</button>

<button onClick={()=>setFilter("parking_areas")} 
  className={`primary-btn ${filter === "parking_areas" ? "active" : ""}`}
  style={{background: filter === "parking_areas" ? "#10b981" : "#64748b"}}>
🅿 Parking Areas ({parkingAreas.length})
</button>

</div>



<MapContainer
center={sambhajiNagar}
zoom={13}
style={{height:"500px",width:"100%",borderRadius:"16px"}}
>

<TileLayer
url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
/>


<MarkerClusterGroup>

{/* Reports markers */}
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

{/* Parking Areas markers */}
{showParkingAreas && parkingAreas.map((area) => {
  if (!area.location || area.location.length !== 2) return null;
  
  const occupancyRate = area.totalSlots > 0 
    ? Math.round(((area.totalSlots - area.availableSlots) / area.totalSlots) * 100)
    : 0;

  return (
    <Marker
      key={`parking-${area.id}`}
      position={[area.location[0], area.location[1]]}
      icon={getParkingIcon(area.isLegal, occupancyRate)}
    >
      <Popup>
        <div style={{width:"240px"}}>
          <h3 style={{margin:"0 0 8px 0", color:"#1e40af"}}>
            🅿 {area.address}
          </h3>
          
          <div style={{
            display:"flex",
            alignItems:"center",
            gap:"8px",
            marginBottom:"8px"
          }}>
            <span style={{
              padding:"2px 8px",
              borderRadius:"12px",
              fontSize:"12px",
              fontWeight:"600",
              background: area.isLegal ? "#dcfce7" : "#fee2e2",
              color: area.isLegal ? "#166534" : "#991b1b"
            }}>
              {area.isLegal ? "✓ Legal" : "✗ Illegal"}
            </span>
          </div>

          <div style={{
            background:"#f1f5f9",
            padding:"10px",
            borderRadius:"8px",
            marginBottom:"8px"
          }}>
            <div style={{display:"flex", justifyContent:"space-between", marginBottom:"4px"}}>
              <span>Total Slots:</span>
              <strong>{area.totalSlots}</strong>
            </div>
            <div style={{display:"flex", justifyContent:"space-between", marginBottom:"4px"}}>
              <span>Available:</span>
              <strong style={{color: area.availableSlots > 0 ? "#16a34a" : "#dc2626"}}>
                {area.availableSlots}
              </strong>
            </div>
            <div style={{display:"flex", justifyContent:"space-between"}}>
              <span>Occupancy:</span>
              <strong style={{color: occupancyRate > 80 ? "#dc2626" : "#16a34a"}}>
                {occupancyRate}%
              </strong>
            </div>
          </div>

          {/* Occupancy bar */}
          <div style={{
            background:"#e2e8f0",
            borderRadius:"4px",
            height:"8px",
            marginBottom:"8px"
          }}>
            <div style={{
              background: occupancyRate > 80 ? "#ef4444" : occupancyRate > 50 ? "#f59e0b" : "#22c55e",
              borderRadius:"4px",
              height:"100%",
              width:`${occupancyRate}%`,
              transition:"width 0.3s"
            }}></div>
          </div>

          <div style={{
            fontSize:"11px",
            color:"#64748b"
          }}>
            📍 {area.location[0].toFixed(4)}, {area.location[1].toFixed(4)}
          </div>
        </div>
      </Popup>
    </Marker>
  );
})}

</MarkerClusterGroup>

</MapContainer>

</div>

)

}