import { collection, onSnapshot } from "firebase/firestore";
import { db } from "./firebase";

// 🔴 Realtime reports listener

export function listenReports(callback){

  const reportsRef = collection(db, "reports");

  const unsubscribe = onSnapshot(reportsRef, (snapshot)=>{

    const reports = snapshot.docs.map((doc)=>({
      id: doc.id,
      ...doc.data()
    }));

    callback(reports);

  });

  return unsubscribe;

}