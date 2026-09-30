"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { collection, onSnapshot } from "firebase/firestore";
import { db } from "../../services/firebase";
import dummyLiveUsers from "../data/dummyLiveUsers.json";

const CHHATRAPATI_SAMBHAJINAGAR_CENTER = { lat: 17.6599, lng: 75.9064 };

export default function MapComponent() {
  const [reports, setReports] = useState([]);
  const [parkingAreas, setParkingAreas] = useState([]);
  const [filter, setFilter] = useState("all");
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState("");

  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef([]);
  const hasInitializedViewportRef = useRef(false);

  const mapsApiKey = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY;

  useEffect(() => {
    const unsubReports = onSnapshot(collection(db, "reports"), (snapshot) => {
      const data = snapshot.docs.map((doc) => ({
        id: doc.id,
        ...doc.data(),
      }));
      setReports(data);
    });

    const unsubParking = onSnapshot(collection(db, "parking"), (snapshot) => {
      const data = snapshot.docs.map((doc) => {
        const docData = doc.data();
        let locationObj = null;

        if (docData.location) {
          if (
            docData.location.latitude !== undefined &&
            docData.location.longitude !== undefined
          ) {
            locationObj = {
              lat: docData.location.latitude,
              lng: docData.location.longitude,
            };
          } else if (Array.isArray(docData.location) && docData.location.length === 2) {
            locationObj = {
              lat: Number(docData.location[0]),
              lng: Number(docData.location[1]),
            };
          }
        }

        return {
          id: doc.id,
          address: docData.address,
          totalSlots: docData.totalSlots,
          availableSlots: docData.availableSlots,
          isLegal: docData.isLegal,
          location: locationObj,
        };
      });

      setParkingAreas(data);
    });

    return () => {
      unsubReports();
      unsubParking();
    };
  }, []);

  useEffect(() => {
    if (!mapsApiKey) {
      setMapError("Google Maps API key missing. Set NEXT_PUBLIC_GOOGLE_MAPS_API_KEY in .env.local");
      return;
    }

    let isMounted = true;

    const initMap = async () => {
      try {
        if (!window.google || !window.google.maps) {
          await loadGoogleMapsScript(mapsApiKey);
        }

        if (!isMounted || !mapContainerRef.current) return;

        mapRef.current = new window.google.maps.Map(mapContainerRef.current, {
          center: CHHATRAPATI_SAMBHAJINAGAR_CENTER,
          zoom: 13,
          mapTypeControl: false,
          streetViewControl: false,
          fullscreenControl: true,
        });

        setMapReady(true);
      } catch (error) {
        setMapError("Failed to load Google Maps.");
      }
    };

    initMap();

    return () => {
      isMounted = false;
      clearMarkers(markersRef.current);
      markersRef.current = [];
    };
  }, [mapsApiKey]);

  const filteredReports = useMemo(() => {
    if (filter === "all") return reports;
    if (filter === "parking_areas") return [];
    if (filter === "live_users") return [];
    return reports.filter((r) => r.type === filter);
  }, [reports, filter]);

  const showParkingAreas = filter === "all" || filter === "parking_areas";
  const showLiveUsers = filter === "all" || filter === "live_users";

  useEffect(() => {
    if (!mapReady || !mapRef.current || !window.google?.maps) return;

    clearMarkers(markersRef.current);
    markersRef.current = [];

    const nextMarkers = [];
    const bounds = new window.google.maps.LatLngBounds();
    let hasMarkers = false;

    for (const report of filteredReports) {
      if (!isValidCoordinate(report.latitude, report.longitude)) continue;

      const position = {
        lat: Number(report.latitude),
        lng: Number(report.longitude),
      };

      const marker = new window.google.maps.Marker({
        position,
        map: mapRef.current,
        title: report.title || "Report",
        icon: {
          path: window.google.maps.SymbolPath.CIRCLE,
          fillColor: getReportColor(report.type),
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
          scale: 8,
        },
      });

      const infoWindow = new window.google.maps.InfoWindow({
        content: buildReportInfoHtml(report),
      });

      marker.addListener("click", () => infoWindow.open({ map: mapRef.current, anchor: marker }));
      nextMarkers.push(marker);
      bounds.extend(position);
      hasMarkers = true;
    }

    if (showParkingAreas) {
      for (const area of parkingAreas) {
        if (!area.location || !isValidCoordinate(area.location.lat, area.location.lng)) continue;

        const occupancyRate =
          Number(area.totalSlots) > 0
            ? Math.round(((Number(area.totalSlots) - Number(area.availableSlots)) / Number(area.totalSlots)) * 100)
            : 0;

        const markerColor = getParkingColor(Boolean(area.isLegal), occupancyRate);

        const position = { lat: Number(area.location.lat), lng: Number(area.location.lng) };

        const marker = new window.google.maps.Marker({
          position,
          map: mapRef.current,
          title: area.address || "Parking Area",
          label: { text: "P", color: "#ffffff", fontWeight: "700" },
          icon: {
            path: window.google.maps.SymbolPath.CIRCLE,
            fillColor: markerColor,
            fillOpacity: 1,
            strokeColor: "#ffffff",
            strokeWeight: 2,
            scale: 11,
          },
        });

        const infoWindow = new window.google.maps.InfoWindow({
          content: buildParkingInfoHtml(area, occupancyRate),
        });

        marker.addListener("click", () => infoWindow.open({ map: mapRef.current, anchor: marker }));
        nextMarkers.push(marker);
        bounds.extend(position);
        hasMarkers = true;
      }
    }

    if (showLiveUsers) {
      const users = Array.isArray(dummyLiveUsers) ? dummyLiveUsers : [];
      for (const user of users) {
        if (!isValidCoordinate(user.lat, user.lng)) continue;

        const position = { lat: Number(user.lat), lng: Number(user.lng) };
        const marker = new window.google.maps.Marker({
          position,
          map: mapRef.current,
          title: user.name || "Live User",
          label: {
            text: String(user.name || "U").trim().charAt(0).toUpperCase(),
            color: "#ffffff",
            fontWeight: "700",
          },
          icon: {
            path: window.google.maps.SymbolPath.CIRCLE,
            fillColor: "#0ea5e9",
            fillOpacity: 1,
            strokeColor: "#ffffff",
            strokeWeight: 2,
            scale: 9,
          },
        });

        const infoWindow = new window.google.maps.InfoWindow({
          content: buildLiveUserInfoHtml(user),
        });

        marker.addListener("click", () => infoWindow.open({ map: mapRef.current, anchor: marker }));
        nextMarkers.push(marker);
        bounds.extend(position);
        hasMarkers = true;
      }
    }

    if (!hasMarkers) {
      const marker = new window.google.maps.Marker({
        position: CHHATRAPATI_SAMBHAJINAGAR_CENTER,
        map: mapRef.current,
        title: "Chhatrapati Sambhajinagar Center",
        label: { text: "C", color: "#ffffff", fontWeight: "700" },
        icon: {
          path: window.google.maps.SymbolPath.CIRCLE,
          fillColor: "#2563eb",
          fillOpacity: 1,
          strokeColor: "#ffffff",
          strokeWeight: 2,
          scale: 10,
        },
      });
      nextMarkers.push(marker);
      bounds.extend(CHHATRAPATI_SAMBHAJINAGAR_CENTER);
      hasMarkers = true;
    }

    markersRef.current = nextMarkers;

    if (!hasInitializedViewportRef.current) {
      if (hasMarkers) {
        mapRef.current.fitBounds(bounds, 60);
      }
      hasInitializedViewportRef.current = true;
    }
  }, [filteredReports, parkingAreas, showParkingAreas, showLiveUsers, mapReady]);

  return (
    <div>
      <div
        style={{
          marginBottom: "10px",
          display: "flex",
          gap: "10px",
          flexWrap: "wrap",
        }}
      >
        <button
          onClick={() => setFilter("all")}
          className={`primary-btn ${filter === "all" ? "active" : ""}`}
          style={{ background: filter === "all" ? "#2563eb" : "#64748b" }}
        >
          All
        </button>

        <button
          onClick={() => setFilter("accident")}
          className={`primary-btn ${filter === "accident" ? "active" : ""}`}
          style={{ background: filter === "accident" ? "#ef4444" : "#64748b" }}
        >
          Accidents
        </button>

        <button
          onClick={() => setFilter("parking")}
          className={`primary-btn ${filter === "parking" ? "active" : ""}`}
          style={{ background: filter === "parking" ? "#f97316" : "#64748b" }}
        >
          Parking Issues
        </button>

        <button
          onClick={() => setFilter("traffic")}
          className={`primary-btn ${filter === "traffic" ? "active" : ""}`}
          style={{ background: filter === "traffic" ? "#8b5cf6" : "#64748b" }}
        >
          Traffic
        </button>

        <button
          onClick={() => setFilter("parking_areas")}
          className={`primary-btn ${filter === "parking_areas" ? "active" : ""}`}
          style={{ background: filter === "parking_areas" ? "#10b981" : "#64748b" }}
        >
          🅿 Parking Areas ({parkingAreas.length})
        </button>

        <button
          onClick={() => setFilter("live_users")}
          className={`primary-btn ${filter === "live_users" ? "active" : ""}`}
          style={{ background: filter === "live_users" ? "#0ea5e9" : "#64748b" }}
        >
          👤 Live Users ({Array.isArray(dummyLiveUsers) ? dummyLiveUsers.length : 0})
        </button>
      </div>

      {mapError ? (
        <div
          style={{
            height: "500px",
            width: "100%",
            borderRadius: "16px",
            border: "1px solid #fecaca",
            background: "#fef2f2",
            color: "#b91c1c",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "16px",
            textAlign: "center",
            fontWeight: 600,
          }}
        >
          {mapError}
        </div>
      ) : (
        <div
          ref={mapContainerRef}
          style={{
            height: "500px",
            width: "100%",
            borderRadius: "16px",
            overflow: "hidden",
            background: "#e2e8f0",
          }}
        />
      )}
    </div>
  );
}

function isValidCoordinate(lat, lng) {
  const latNum = Number(lat);
  const lngNum = Number(lng);
  return Number.isFinite(latNum) && Number.isFinite(lngNum);
}

function getReportColor(type) {
  if (type === "accident") return "#ef4444";
  if (type === "parking") return "#f97316";
  if (type === "traffic") return "#8b5cf6";
  return "#3b82f6";
}

function getParkingColor(isLegal, occupancyRate) {
  if (!isLegal) return "#ef4444";
  if (occupancyRate > 80) return "#f59e0b";
  return "#10b981";
}

function buildReportInfoHtml(report) {
  const title = escapeHtml(report.title || "Report");
  const description = escapeHtml(report.description || "No description");
  const status = escapeHtml(report.status || "unknown");
  const type = escapeHtml(report.type || "unknown");
  const imageHtml = report.imageUrl
    ? `<img src="${escapeHtml(report.imageUrl)}" style="width:100%;border-radius:8px;margin-top:6px;" alt="Report" />`
    : "";

  return `
    <div style="width:220px">
      <h3 style="margin:0 0 6px 0">${title}</h3>
      <p style="margin:0 0 6px 0">${description}</p>
      <p style="margin:0 0 4px 0"><b>Status:</b> ${status}</p>
      <p style="margin:0 0 4px 0"><b>Type:</b> ${type}</p>
      ${imageHtml}
    </div>
  `;
}

function buildParkingInfoHtml(area, occupancyRate) {
  const address = escapeHtml(area.address || "Parking Area");
  const legalLabel = area.isLegal ? "✓ Legal" : "✗ Illegal";
  const legalBg = area.isLegal ? "#dcfce7" : "#fee2e2";
  const legalColor = area.isLegal ? "#166534" : "#991b1b";
  const barColor = occupancyRate > 80 ? "#ef4444" : occupancyRate > 50 ? "#f59e0b" : "#22c55e";

  return `
    <div style="width:240px">
      <h3 style="margin:0 0 8px 0;color:#1e40af">🅿 ${address}</h3>
      <div style="margin-bottom:8px">
        <span style="padding:2px 8px;border-radius:12px;font-size:12px;font-weight:600;background:${legalBg};color:${legalColor}">
          ${legalLabel}
        </span>
      </div>
      <div style="background:#f1f5f9;padding:10px;border-radius:8px;margin-bottom:8px">
        <div style="display:flex;justify-content:space-between;margin-bottom:4px"><span>Total Slots:</span><strong>${Number(area.totalSlots) || 0}</strong></div>
        <div style="display:flex;justify-content:space-between;margin-bottom:4px"><span>Available:</span><strong>${Number(area.availableSlots) || 0}</strong></div>
        <div style="display:flex;justify-content:space-between"><span>Occupancy:</span><strong>${occupancyRate}%</strong></div>
      </div>
      <div style="background:#e2e8f0;border-radius:4px;height:8px;margin-bottom:8px">
        <div style="background:${barColor};border-radius:4px;height:100%;width:${occupancyRate}%"></div>
      </div>
      <div style="font-size:11px;color:#64748b">
        📍 ${Number(area.location?.lat || 0).toFixed(4)}, ${Number(area.location?.lng || 0).toFixed(4)}
      </div>
    </div>
  `;
}

function buildLiveUserInfoHtml(user) {
  const name = escapeHtml(user.name || "Live User");
  const speed = Number(user.speed) || 0;
  const heading = Number(user.heading) || 0;
  const uid = escapeHtml(user.id || "");

  return `
    <div style="width:230px">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">
        <div style="width:30px;height:30px;border-radius:50%;background:#0ea5e9;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700">
          ${name.charAt(0).toUpperCase()}
        </div>
        <div>
          <h3 style="margin:0;font-size:14px">${name}</h3>
          <p style="margin:0;color:#64748b;font-size:11px">${uid}</p>
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;margin-bottom:4px"><span>Speed:</span><strong>${speed} km/h</strong></div>
      <div style="display:flex;justify-content:space-between"><span>Heading:</span><strong>${heading.toFixed(1)}°</strong></div>
    </div>
  `;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function clearMarkers(markers) {
  for (const marker of markers) marker.setMap(null);
}

function loadGoogleMapsScript(apiKey) {
  if (window.google && window.google.maps) return Promise.resolve();

  const existingScript = document.querySelector('script[data-google-maps-script="true"]');
  if (existingScript) {
    return new Promise((resolve, reject) => {
      existingScript.addEventListener("load", () => resolve(), { once: true });
      existingScript.addEventListener("error", () => reject(new Error("Google Maps script failed to load")), {
        once: true,
      });
    });
  }

  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(apiKey)}`;
    script.async = true;
    script.defer = true;
    script.setAttribute("data-google-maps-script", "true");
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Google Maps script failed to load"));
    document.head.appendChild(script);
  });
}
