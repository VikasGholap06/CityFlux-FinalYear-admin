import { ref, onValue } from "firebase/database";
import { collection, addDoc, getDocs, doc, updateDoc, deleteDoc } from "firebase/firestore";
import { realtimeDb, db } from "./firebase";

// Listen to real-time parking status
export function listenParking(callback) {
  const parkingRef = ref(realtimeDb, "parking_live");

  onValue(parkingRef, (snapshot) => {
    callback(snapshot.val());
  });
}

// Add new parking area to Firestore
export async function addParkingArea(parkingData) {
  try {
    const parkingCollection = collection(db, "parking");
    const docRef = await addDoc(parkingCollection, {
      address: parkingData.address,
      totalSlots: parkingData.totalSlots,
      availableSlots: parkingData.availableSlots,
      isLegal: parkingData.isLegal,
      location: parkingData.location,
      createdAt: new Date().toISOString()
    });
    return docRef.id;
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