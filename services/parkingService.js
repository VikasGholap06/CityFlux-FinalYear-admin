import { ref, onValue, set } from "firebase/database";
import { collection, addDoc, getDocs, doc, setDoc, updateDoc, deleteDoc, GeoPoint } from "firebase/firestore";
import { realtimeDb, db } from "./firebase";

// Listen to real-time parking status
export function listenParking(callback) {
  const parkingRef = ref(realtimeDb, "parking_live");

  onValue(parkingRef, (snapshot) => {
    callback(snapshot.val());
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

    // Save to Firestore with the sequential custom ID
    const parkingDoc = doc(db, "parking", newId);
    await setDoc(parkingDoc, {
      address: parkingData.address,
      availableSlots: parkingData.availableSlots,
      isLegal: parkingData.isLegal,
      location: new GeoPoint(parkingData.location[0], parkingData.location[1]),
      totalSlots: parkingData.totalSlots
    });

    // Also write to Realtime DB under parking_live/<newId>
    const realtimeRef = ref(realtimeDb, `parking_live/${newId}`);
    await set(realtimeRef, {
      address: parkingData.address,
      availableSlots: parkingData.availableSlots,
      isLegal: parkingData.isLegal,
      location: parkingData.location,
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
    return snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data()
    }));
  } catch (error) {
    console.error("Error getting parking areas:", error);
    throw error;
  }
}

// Update parking area in Firestore
export async function updateParkingArea(parkingId, updates) {
  try {
    const parkingDoc = doc(db, "parking", parkingId);
    await updateDoc(parkingDoc, updates);
  } catch (error) {
    console.error("Error updating parking area:", error);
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