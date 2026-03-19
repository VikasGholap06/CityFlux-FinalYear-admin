import { ref,onValue } from "firebase/database";
import { realtimeDb } from "./firebase";

export function listenParking(callback){

  const parkingRef = ref(realtimeDb,"parking_live");

  onValue(parkingRef,(snapshot)=>{
    callback(snapshot.val());
  });

}