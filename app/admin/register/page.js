"use client";

import { useState } from "react";
import { createUserWithEmailAndPassword } from "firebase/auth";
import { doc, setDoc, serverTimestamp } from "firebase/firestore";
import { auth, db } from "../../../services/firebase";
import { useRouter } from "next/navigation";

export default function AdminRegister(){

  const [name,setName] = useState("");
  const [email,setEmail] = useState("");
  const [phone,setPhone] = useState("");
  const [password,setPassword] = useState("");
  const [loading,setLoading] = useState(false);

  const router = useRouter();

  function getRegisterErrorMessage(error) {
    if (error?.code === "auth/email-already-in-use") {
      return "This email is already registered. Please login instead.";
    }

    if (error?.code === "auth/invalid-email") {
      return "Please enter a valid email address.";
    }

    if (error?.code === "auth/weak-password") {
      return "Password should be at least 6 characters.";
    }

    return "Admin registration failed. Please try again.";
  }

  async function register(){

    if(!name || !email || !phone || !password){
      alert("Please fill all fields");
      return;
    }

    try{

      setLoading(true);

      // 🔐 Create Firebase Auth user
      const cred = await createUserWithEmailAndPassword(auth,email,password);
      const uid = cred.user.uid;

      // 🗂 Save in Firestore users collection
      await setDoc(doc(db,"users",uid),{
        uid: uid,
        name: name,
        email: email,
        phone: phone,
        role: "admin",
        createdAt: serverTimestamp()
      });

      alert("Admin account created successfully");

      router.push("/dashboard");

    }catch(e){
      alert(getRegisterErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  return(

    <div className="flex items-center justify-center min-h-screen bg-gradient-to-br from-blue-100 to-blue-200">

      <div className="bg-white shadow-xl rounded-xl p-8 w-96">

        <h2 className="text-2xl font-bold text-center mb-6">
          Create Admin Account
        </h2>

        <input
          placeholder="Full Name"
          className="w-full border p-2 mb-3 rounded"
          onChange={(e)=>setName(e.target.value)}
        />

        <input
          placeholder="Email"
          className="w-full border p-2 mb-3 rounded"
          onChange={(e)=>setEmail(e.target.value)}
        />

        <input
          placeholder="Phone"
          className="w-full border p-2 mb-3 rounded"
          onChange={(e)=>setPhone(e.target.value)}
        />

        <input
          type="password"
          placeholder="Password"
          className="w-full border p-2 mb-4 rounded"
          onChange={(e)=>setPassword(e.target.value)}
        />

        <button
          onClick={register}
          className="w-full bg-green-600 text-white p-2 rounded-lg"
        >
          {loading ? "Creating..." : "Create Admin"}
        </button>

        <p className="text-sm text-center mt-4">
          Already admin? 
          <a href="/admin/login" className="text-blue-600 ml-1">
            Login
          </a>
        </p>

      </div>

    </div>

  );

}