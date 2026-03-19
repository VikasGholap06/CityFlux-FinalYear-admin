import { ref, onValue, off } from "firebase/database";
import { realtimeDb } from "./firebase";

/* Listen to realtime traffic data */
export function listenTraffic(callback){

  const trafficRef = ref(realtimeDb,"traffic");

  const unsubscribe = onValue(trafficRef,(snapshot)=>{

    const data = snapshot.val() || {};

    callback(data);

  },(error)=>{
    console.error("Traffic listener error:",error);
  });

  return ()=> off(trafficRef);

}