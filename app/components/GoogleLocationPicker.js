"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2, MapPin, Search, X } from "lucide-react";

const CHHATRAPATI_SAMBHAJINAGAR_CENTER = { lat: 19.8762, lng: 75.3433 };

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

function geocodeAddress(geocoder, address) {
  return new Promise((resolve) => {
    geocoder.geocode({ address }, (results, status) => {
      if (status !== "OK" || !Array.isArray(results)) {
        resolve([]);
        return;
      }

      resolve(results.map((result) => ({
        id: result.place_id || result.formatted_address,
        primaryText: result.address_components?.[0]?.long_name || result.formatted_address,
        secondaryText: result.formatted_address,
        location: {
          lat: result.geometry.location.lat(),
          lng: result.geometry.location.lng(),
        },
      })));
    });
  });
}

export default function GoogleLocationPicker({ onLocationSelect, selectedLocation, height = 350 }) {
  const mapsApiKey = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY;
  const initialPositionRef = useRef(
    selectedLocation && selectedLocation.length === 2
      ? { lat: Number(selectedLocation[0]), lng: Number(selectedLocation[1]) }
      : null
  );
  const [position, setPosition] = useState(
    initialPositionRef.current
  );
  const [latitudeInput, setLatitudeInput] = useState(
    initialPositionRef.current ? String(initialPositionRef.current.lat) : ""
  );
  const [longitudeInput, setLongitudeInput] = useState(
    initialPositionRef.current ? String(initialPositionRef.current.lng) : ""
  );
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState("");

  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const geocoderRef = useRef(null);
  const searchRef = useRef(null);
  const initialCenterRef = useRef(initialPositionRef.current || CHHATRAPATI_SAMBHAJINAGAR_CENTER);
  const onLocationSelectRef = useRef(onLocationSelect);

  useEffect(() => {
    onLocationSelectRef.current = onLocationSelect;
  }, [onLocationSelect]);

  useEffect(() => {
    if (!selectedLocation || selectedLocation.length !== 2) return;

    const lat = Number(selectedLocation[0]);
    const lng = Number(selectedLocation[1]);
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;

    setPosition((currentPosition) => {
      if (
        currentPosition &&
        currentPosition.lat === lat &&
        currentPosition.lng === lng
      ) {
        return currentPosition;
      }

      return { lat, lng };
    });
    setLatitudeInput(String(lat));
    setLongitudeInput(String(lng));
  }, [selectedLocation]);

  useEffect(() => {
    if (!mapsApiKey) {
      setMapError("Google Maps API key missing. Set NEXT_PUBLIC_GOOGLE_MAPS_API_KEY.");
      return;
    }

    let isMounted = true;

    const initMap = async () => {
      try {
        await loadGoogleMapsScript(mapsApiKey);
        if (!isMounted || !mapContainerRef.current || !window.google?.maps) return;

        const startCenter = initialCenterRef.current;
        const map = new window.google.maps.Map(mapContainerRef.current, {
          center: startCenter,
          zoom: initialPositionRef.current ? 16 : 13,
          mapTypeControl: false,
          streetViewControl: false,
          fullscreenControl: true,
          gestureHandling: "greedy",
        });

        mapRef.current = map;
        geocoderRef.current = new window.google.maps.Geocoder();

        map.addListener("click", (event) => {
          const lat = event.latLng?.lat();
          const lng = event.latLng?.lng();
          if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;

          updatePosition(lat, lng);
          setResults([]);
        });

        setMapReady(true);
      } catch (error) {
        console.error("Google Maps init error:", error);
        setMapError("Failed to load Google Maps.");
      }
    };

    initMap();

    return () => {
      isMounted = false;
      if (markerRef.current) {
        markerRef.current.setMap(null);
        markerRef.current = null;
      }
    };
  }, [mapsApiKey]);

  useEffect(() => {
    if (!mapReady || !mapRef.current || !window.google?.maps || !position) return;

    if (!markerRef.current) {
      markerRef.current = new window.google.maps.Marker({
        map: mapRef.current,
        position,
        title: "Selected location",
        draggable: true,
      });
      markerRef.current.addListener("dragend", (event) => {
        const lat = event.latLng?.lat();
        const lng = event.latLng?.lng();
        if (Number.isFinite(lat) && Number.isFinite(lng)) {
          updatePosition(lat, lng);
        }
      });
    } else {
      markerRef.current.setPosition(position);
    }

    mapRef.current.panTo(position);
    if ((mapRef.current.getZoom() || 0) < 16) {
      mapRef.current.setZoom(16);
    }
  }, [mapReady, position]);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (searchRef.current && !searchRef.current.contains(event.target)) {
        setResults([]);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const searchPlace = async () => {
    if (!query.trim() || !geocoderRef.current) return;

    setLoading(true);
    try {
      const biasedResults = await geocodeAddress(geocoderRef.current, `${query}, Chhatrapati Sambhajinagar, Maharashtra, India`);
      const fallbackResults = biasedResults.length > 0
        ? biasedResults
        : await geocodeAddress(geocoderRef.current, query);
      setResults(fallbackResults.slice(0, 5));
    } catch (error) {
      console.error("Google geocode error:", error);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  const updatePosition = (lat, lng) => {
    if (
      !Number.isFinite(lat) ||
      !Number.isFinite(lng) ||
      lat < -90 ||
      lat > 90 ||
      lng < -180 ||
      lng > 180
    ) {
      return;
    }

    setPosition({ lat, lng });
    setLatitudeInput(String(lat));
    setLongitudeInput(String(lng));
    onLocationSelectRef.current(lat, lng);
  };

  const handleCoordinateChange = (coordinate, value) => {
    if (coordinate === "lat") {
      setLatitudeInput(value);
    } else {
      setLongitudeInput(value);
    }

    const lat = Number(coordinate === "lat" ? value : latitudeInput);
    const lng = Number(coordinate === "lng" ? value : longitudeInput);
    if (
      value.trim() &&
      Number.isFinite(lat) &&
      Number.isFinite(lng) &&
      lat >= -90 &&
      lat <= 90 &&
      lng >= -180 &&
      lng <= 180
    ) {
      updatePosition(lat, lng);
    }
  };

  const handleSelectResult = (result) => {
    const lat = Number(result.location.lat);
    const lng = Number(result.location.lng);
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;

    updatePosition(lat, lng);
    setQuery(result.primaryText);
    setResults([]);
  };

  return (
    <div className="relative space-y-3">
      <div ref={searchRef} className="relative z-10">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && searchPlace()}
              placeholder="Search place... (e.g., Kranti Chowk, Station Road)"
              className="w-full pl-10 pr-10 py-2.5 bg-white rounded-lg shadow border border-gray-200 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none text-sm"
            />
            {loading && (
              <Loader2 className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-blue-500 animate-spin" />
            )}
            {query && !loading && (
              <button
                type="button"
                onClick={() => {
                  setQuery("");
                  setResults([]);
                }}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
          <button
            type="button"
            onClick={searchPlace}
            disabled={loading || !query.trim()}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700 disabled:opacity-50 whitespace-nowrap"
          >
            {loading ? "Searching..." : "Search"}
          </button>
        </div>

        {results.length > 0 && (
          <div className="absolute left-0 right-0 mt-1 bg-white rounded-lg shadow-xl border border-gray-200 max-h-60 overflow-y-auto">
            {results.map((result) => (
              <button
                key={result.id}
                type="button"
                onClick={() => handleSelectResult(result)}
                className="w-full px-4 py-3 text-left hover:bg-blue-50 flex items-start gap-3 border-b border-gray-100 last:border-0 transition"
              >
                <MapPin className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-gray-800 truncate">{result.primaryText}</p>
                  <p className="text-xs text-gray-500 truncate">{result.secondaryText}</p>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {mapError ? (
        <div
          className="w-full rounded-xl border border-red-200 bg-red-50 text-red-700 flex items-center justify-center px-4 text-center text-sm font-medium"
          style={{ height }}
        >
          {mapError}
        </div>
      ) : (
        <div
          ref={mapContainerRef}
          style={{ height, width: "100%", borderRadius: "12px" }}
          className="bg-slate-200"
        />
      )}

      <div className="grid grid-cols-2 gap-2">
        <label className="text-xs font-medium text-gray-600">
          Latitude
          <input
            type="number"
            step="any"
            min="-90"
            max="90"
            value={latitudeInput}
            onChange={(event) => handleCoordinateChange("lat", event.target.value)}
            placeholder="e.g. 19.8762"
            className="mt-1 w-full rounded-lg border border-gray-200 px-3 py-2 font-mono text-sm text-gray-800 focus:border-blue-500 focus:ring-2 focus:ring-blue-500 outline-none"
          />
        </label>
        <label className="text-xs font-medium text-gray-600">
          Longitude
          <input
            type="number"
            step="any"
            min="-180"
            max="180"
            value={longitudeInput}
            onChange={(event) => handleCoordinateChange("lng", event.target.value)}
            placeholder="e.g. 75.3433"
            className="mt-1 w-full rounded-lg border border-gray-200 px-3 py-2 font-mono text-sm text-gray-800 focus:border-blue-500 focus:ring-2 focus:ring-blue-500 outline-none"
          />
        </label>
      </div>

      {position && (
        <div className="bg-blue-50 p-2 rounded-lg text-xs text-blue-700 text-center">
          Drag the marker or enter coordinates to move the map
        </div>
      )}

      {!position && (
        <div className="bg-blue-50/95 backdrop-blur-sm p-2 rounded-lg shadow text-xs text-blue-700 text-center">
          Click on Google Map or search to select location
        </div>
      )}
    </div>
  );
}
