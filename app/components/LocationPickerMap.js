"use client";

import { useState, useEffect, useRef } from "react";
import { MapContainer, TileLayer, Marker, useMapEvents, useMap } from "react-leaflet";
import L from "leaflet";
import { Search, MapPin, Loader2, X } from "lucide-react";
import "leaflet/dist/leaflet.css";

// Custom marker icon for selected location
const selectedIcon = L.divIcon({
  className: "selected-location-marker",
  html: `
    <div style="
      position: relative;
      width: 40px;
      height: 40px;
    ">
      <div style="
        position: absolute;
        bottom: 0;
        left: 50%;
        transform: translateX(-50%);
        width: 30px;
        height: 40px;
        background: #dc2626;
        border-radius: 50% 50% 50% 50% / 60% 60% 40% 40%;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        border: 3px solid white;
      ">
        <span style="
          color: white;
          font-weight: bold;
          font-size: 16px;
          margin-top: -5px;
        ">P</span>
      </div>
      <div style="
        position: absolute;
        bottom: -5px;
        left: 50%;
        transform: translateX(-50%);
        width: 10px;
        height: 10px;
        background: rgba(220, 38, 38, 0.3);
        border-radius: 50%;
      "></div>
    </div>
  `,
  iconSize: [40, 45],
  iconAnchor: [20, 45],
});

// Component to handle map clicks
function MapClickHandler({ onLocationSelect }) {
  useMapEvents({
    click: (e) => {
      onLocationSelect(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

// Component to fly to a position
function FlyToLocation({ position, zoom }) {
  const map = useMap();
  
  useEffect(() => {
    if (position) {
      map.flyTo(position, zoom || 17, {
        duration: 1.5
      });
    }
  }, [position, zoom, map]);
  
  return null;
}

// Search Box Component
function SearchBox({ onSearch, onSelectResult }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showResults, setShowResults] = useState(false);
  const searchRef = useRef(null);

  // Search using OpenStreetMap Nominatim API
  const searchPlace = async (searchQuery) => {
    if (!searchQuery.trim()) {
      setResults([]);
      return;
    }

    setLoading(true);
    try {
      // Search with bias towards Sambhaji Nagar / Maharashtra region
      const response = await fetch(
        `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(
          searchQuery + ", Aurangabad, Maharashtra, India"
        )}&limit=5&addressdetails=1`
      );
      const data = await response.json();
      
      // If no results with region bias, try without
      if (data.length === 0) {
        const fallbackResponse = await fetch(
          `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(
            searchQuery
          )}&limit=5&addressdetails=1`
        );
        const fallbackData = await fallbackResponse.json();
        setResults(fallbackData);
      } else {
        setResults(data);
      }
      setShowResults(true);
    } catch (error) {
      console.error("Search error:", error);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  // Debounce search
  useEffect(() => {
    const timer = setTimeout(() => {
      if (query.length >= 2) {
        searchPlace(query);
      } else {
        setResults([]);
      }
    }, 500);

    return () => clearTimeout(timer);
  }, [query]);

  // Close results when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setShowResults(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleSelect = (result) => {
    const lat = parseFloat(result.lat);
    const lng = parseFloat(result.lon);
    onSelectResult(lat, lng, result.display_name);
    setQuery(result.display_name.split(",")[0]);
    setShowResults(false);
  };

  return (
    <div ref={searchRef} className="absolute top-3 left-3 right-3 z-[1000]">
      <div className="relative">
        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setShowResults(true)}
          placeholder="Search place... (e.g., Kranti Chowk, Station Road)"
          className="w-full pl-10 pr-10 py-2.5 bg-white rounded-lg shadow-lg border border-gray-200 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none text-sm"
        />
        {loading && (
          <Loader2 className="absolute right-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-blue-500 animate-spin" />
        )}
        {query && !loading && (
          <button
            onClick={() => {
              setQuery("");
              setResults([]);
            }}
            className="absolute right-3 top-1/2 transform -translate-y-1/2 text-gray-400 hover:text-gray-600"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Search Results Dropdown */}
      {showResults && results.length > 0 && (
        <div className="mt-1 bg-white rounded-lg shadow-xl border border-gray-200 max-h-60 overflow-y-auto">
          {results.map((result, index) => (
            <button
              key={index}
              onClick={() => handleSelect(result)}
              className="w-full px-4 py-3 text-left hover:bg-blue-50 flex items-start gap-3 border-b border-gray-100 last:border-0 transition"
            >
              <MapPin className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-800 truncate">
                  {result.display_name.split(",")[0]}
                </p>
                <p className="text-xs text-gray-500 truncate">
                  {result.display_name.split(",").slice(1, 4).join(",")}
                </p>
              </div>
            </button>
          ))}
        </div>
      )}

      {/* No results message */}
      {showResults && query.length >= 2 && results.length === 0 && !loading && (
        <div className="mt-1 bg-white rounded-lg shadow-lg border border-gray-200 p-3 text-center text-sm text-gray-500">
          No places found. Try a different search term.
        </div>
      )}
    </div>
  );
}

export default function LocationPickerMap({ onLocationSelect, selectedLocation }) {
  const [position, setPosition] = useState(selectedLocation || null);
  const [flyToPosition, setFlyToPosition] = useState(null);
  
  // Sambhaji Nagar center coordinates
  const sambhajiNagarCenter = [19.8762, 75.3433];

  const handleClick = (lat, lng) => {
    setPosition([lat, lng]);
    onLocationSelect(lat, lng);
  };

  const handleSearchSelect = (lat, lng, placeName) => {
    setPosition([lat, lng]);
    setFlyToPosition([lat, lng]);
    onLocationSelect(lat, lng);
  };

  return (
    <div className="relative">
      <MapContainer
        center={selectedLocation || sambhajiNagarCenter}
        zoom={14}
        style={{ height: "350px", width: "100%", borderRadius: "12px" }}
        className="z-0"
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        />
        
        <MapClickHandler onLocationSelect={handleClick} />
        
        {flyToPosition && <FlyToLocation position={flyToPosition} zoom={17} />}
        
        {position && (
          <Marker position={position} icon={selectedIcon} />
        )}

        {/* Search Box inside map */}
        <SearchBox onSelectResult={handleSearchSelect} />
      </MapContainer>

      {/* Coordinates display */}
      {position && (
        <div className="absolute bottom-3 left-3 right-3 bg-white/95 backdrop-blur-sm p-2 rounded-lg shadow-lg text-sm z-[1000]">
          <div className="flex items-center justify-between">
            <div>
              <span className="text-gray-500">Lat:</span>{" "}
              <span className="font-mono font-semibold text-gray-800">{position[0].toFixed(6)}</span>
            </div>
            <div>
              <span className="text-gray-500">Lng:</span>{" "}
              <span className="font-mono font-semibold text-gray-800">{position[1].toFixed(6)}</span>
            </div>
          </div>
        </div>
      )}

      {/* Help text */}
      {!position && (
        <div className="absolute bottom-3 left-3 right-3 bg-blue-50/95 backdrop-blur-sm p-2 rounded-lg shadow text-xs text-blue-700 text-center z-[1000]">
          💡 Search for a place or click on map to select parking location
        </div>
      )}
    </div>
  );
}
