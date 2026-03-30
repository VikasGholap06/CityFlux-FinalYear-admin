import { ref, onValue, set } from "firebase/database";
import { collection, addDoc, getDocs, doc, setDoc, updateDoc, deleteDoc, GeoPoint, onSnapshot, serverTimestamp } from "firebase/firestore";
import { realtimeDb, db } from "./firebase";

// Listen to real-time parking status
export function listenParking(callback) {
  const parkingRef = ref(realtimeDb, "parking_live");

  onValue(parkingRef, (snapshot) => {
    callback(snapshot.val());
  });
}

// Listen to real-time parking updates from Firestore
export function listenParkingAreas(callback) {
  const parkingCollection = collection(db, "parking");
  
  return onSnapshot(parkingCollection, (snapshot) => {
    const parkingAreas = snapshot.docs.map(doc => {
      const data = doc.data();
      
      // Convert GeoPoint to array
      let locationArray = null;
      if (data.location) {
        if (data.location.latitude !== undefined && data.location.longitude !== undefined) {
          locationArray = [data.location.latitude, data.location.longitude];
        } else if (Array.isArray(data.location)) {
          locationArray = data.location;
        }
      }
      
      return {
        id: doc.id,
        ...data,
        location: locationArray
      };
    });
    
    callback(parkingAreas);
  });
}

// Add new parking area to Firestore and Realtime DB
export async function addParkingArea(parkingData) {
  try {
    const parkingCollection = collection(db, "parking");

    // Find the next sequential number (demo_parking_01, demo_parking_02, ...)
    const snapshot = await getDocs(parkingCollection);
    let maxNum = 0;
    snapshot.docs.forEach((d) => {
      const match = d.id.match(/^demo_parking_(\d+)$/);
      if (match) {
        const num = parseInt(match[1], 10);
        if (num > maxNum) maxNum = num;
      }
    });
    const nextNum = String(maxNum + 1).padStart(2, "0");
    const newId = `demo_parking_${nextNum}`;

    // Create GeoPoint from latitude/longitude array
    const geoPoint = new GeoPoint(parkingData.location[0], parkingData.location[1]);

    // Save to Firestore with the sequential custom ID
    const parkingDoc = doc(db, "parking", newId);
    await setDoc(parkingDoc, {
      // Existing fields (required for Police/Citizen app compatibility)
      address: parkingData.address,
      availableSlots: parkingData.availableSlots,
      isLegal: parkingData.isLegal,
      location: geoPoint,
      totalSlots: parkingData.totalSlots,
      
      // New fields (admin dashboard enhancements)
      parkingType: parkingData.parkingType || "free", // "free" or "paid"
      vehicleTypes: parkingData.vehicleTypes || ["car"], // Array of allowed types
      ratePerHour: parkingData.ratePerHour || 0, // Rate in INR (0 for free)
      minDuration: parkingData.minDuration || 30, // Minutes
      maxDuration: parkingData.maxDuration || 480, // Minutes
      
      // Tracking fields
      createdAt: serverTimestamp(),
      updatedAt: serverTimestamp()
    });

    // Also write to Realtime DB under parking_live/<newId>
    const realtimeRef = ref(realtimeDb, `parking_live/${newId}`);
    await set(realtimeRef, {
      address: parkingData.address,
      availableSlots: parkingData.availableSlots,
      isLegal: parkingData.isLegal,
      location: parkingData.location, // Array format for realtime DB
      totalSlots: parkingData.totalSlots
    });

    return newId;
  } catch (error) {
    console.error("Error adding parking area:", error);
    throw error;
  }
}


// Get all parking areas from Firestore
export async function getAllParkingAreas() {
  try {
    const parkingCollection = collection(db, "parking");
    const snapshot = await getDocs(parkingCollection);
    return snapshot.docs.map(doc => {
      const data = doc.data();
      
      // Convert GeoPoint back to array for UI compatibility
      let locationArray = null;
      if (data.location) {
        if (data.location.latitude !== undefined && data.location.longitude !== undefined) {
          // GeoPoint format
          locationArray = [data.location.latitude, data.location.longitude];
        } else if (Array.isArray(data.location)) {
          // Already an array
          locationArray = data.location;
        }
      }
      
      return {
        id: doc.id,
        address: data.address,
        totalSlots: data.totalSlots,
        availableSlots: data.availableSlots,
        isLegal: data.isLegal,
        location: locationArray,
        // New fields with defaults for backward compatibility
        parkingType: data.parkingType || "free",
        vehicleTypes: data.vehicleTypes || ["car"],
        ratePerHour: data.ratePerHour || 0,
        minDuration: data.minDuration || 30,
        maxDuration: data.maxDuration || 480,
        createdAt: data.createdAt,
        updatedAt: data.updatedAt
      };
    });
  } catch (error) {
    console.error("Error getting parking areas:", error);
    throw error;
  }
}

// Update parking area in Firestore
export async function updateParkingArea(parkingId, updates) {
  try {
    const parkingDoc = doc(db, "parking", parkingId);
    
    // If location is being updated, convert to GeoPoint
    if (updates.location && Array.isArray(updates.location)) {
      updates.location = new GeoPoint(updates.location[0], updates.location[1]);
    }
    
    // Add updated timestamp
    updates.updatedAt = serverTimestamp();
    
    await updateDoc(parkingDoc, updates);
  } catch (error) {
    console.error("Error updating parking area:", error);
    throw error;
  }
}

// Update available slots (called when citizen parks or leaves)
// This enables automatic slot updates when citizen leaves early
export async function updateParkingSlots(parkingId, availableSlots) {
  try {
    const parkingDoc = doc(db, "parking", parkingId);
    await updateDoc(parkingDoc, {
      availableSlots: availableSlots,
      updatedAt: serverTimestamp()
    });
  } catch (error) {
    console.error("Error updating parking slots:", error);
    throw error;
  }
}

// Increment available slots (citizen left parking)
export async function incrementAvailableSlots(parkingId) {
  try {
    const parkingAreas = await getAllParkingAreas();
    const parking = parkingAreas.find(p => p.id === parkingId);
    
    if (parking && parking.availableSlots < parking.totalSlots) {
      await updateParkingSlots(parkingId, parking.availableSlots + 1);
    }
  } catch (error) {
    console.error("Error incrementing slots:", error);
    throw error;
  }
}

// Decrement available slots (citizen parked)
export async function decrementAvailableSlots(parkingId) {
  try {
    const parkingAreas = await getAllParkingAreas();
    const parking = parkingAreas.find(p => p.id === parkingId);
    
    if (parking && parking.availableSlots > 0) {
      await updateParkingSlots(parkingId, parking.availableSlots - 1);
    }
  } catch (error) {
    console.error("Error decrementing slots:", error);
    throw error;
  }
}

// Delete parking area from Firestore
export async function deleteParkingArea(parkingId) {
  try {
    const parkingDoc = doc(db, "parking", parkingId);
    await deleteDoc(parkingDoc);
  } catch (error) {
    console.error("Error deleting parking area:", error);
    throw error;
  }
}