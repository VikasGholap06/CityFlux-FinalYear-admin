import { ref, onValue, set, push } from "firebase/database";
import { realtimeDb } from "./firebase";

export function listenParking(callback){

  const parkingRef = ref(realtimeDb,"parking_live");

  onValue(parkingRef,(snapshot)=>{
    callback(snapshot.val());
  });

}

export function listenParkingAreas(callback){

  const areasRef = ref(realtimeDb,"parking_areas");

  const unsubscribe = onValue(areasRef,(snapshot)=>{
    callback(snapshot.val() || {});
  });

  return unsubscribe;

}

export async function addParkingArea(areaData){

  const areasRef = ref(realtimeDb,"parking_areas");
  const newAreaRef = push(areasRef);
  await set(newAreaRef, areaData);
  return newAreaRef.key;

}