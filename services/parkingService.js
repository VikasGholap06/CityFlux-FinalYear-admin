import { ref, onValue, set } from "firebase/database";
import { realtimeDb } from "./firebase";

export function listenParking(callback){

  const parkingRef = ref(realtimeDb,"parking_live");

  onValue(parkingRef,(snapshot)=>{
    callback(snapshot.val());
  });

}

export async function addParkingArea(parkingId, data){

  const parkingRef = ref(realtimeDb, `parking_live/${parkingId}`);

  await set(parkingRef, data);

}