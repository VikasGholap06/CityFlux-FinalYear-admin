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

  async function register(){

    if(!name || !email || !phone || !password){
      alert("Please fill all fields");
      return;
    }

    try{

      setLoading(true);

      const cred = await createUserWithEmailAndPassword(auth,email,password);
      const uid = cred.user.uid;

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
      console.error(e);
      
      let errorMessage = "Admin registration failed";
      
      if(e.code === "auth/email-already-in-use"){
        errorMessage = "This email is already registered. Please use a different email or login instead.";
      } else if(e.code === "auth/weak-password"){
        errorMessage = "Password should be at least 6 characters long.";
      } else if(e.code === "auth/invalid-email"){
        errorMessage = "Invalid email address format.";
      } else if(e.code === "auth/operation-not-allowed"){
        errorMessage = "Email/password accounts are not enabled. Please contact the administrator.";
      } else if(e.message){
        errorMessage = e.message;
      }
      
      alert(errorMessage);
      setLoading(false);
    }
  }

  return(

    <div className="flex items-center justify-center min-h-screen bg-[#f8fafc]">

      {/* Tricolor bar */}
      <div className="absolute top-0 left-0 right-0 h-1 flex">
        <div className="flex-1 bg-[#FF9933]"></div>
        <div className="flex-1 bg-white"></div>
        <div className="flex-1 bg-[#138808]"></div>
      </div>

      <div className="bg-white rounded-lg p-8 w-96 border border-[#e5e7eb]">

        <div className="w-16 h-16 bg-white rounded-full mx-auto mb-4 border-2 border-[#1e40af] overflow-hidden flex items-center justify-center">
          <img src="/logo.jpeg" alt="Logo" className="w-[85%] h-[85%] object-contain" />
        </div>

        <h2 className="text-xl font-bold text-center mb-2 text-[#1e40af]">
          Create Admin Account
        </h2>

        <p className="text-gray-500 text-sm mb-6 text-center">
          Smart City Command Center
        </p>

        <input
          placeholder="Full Name"
          className="w-full border border-[#e5e7eb] p-3 mb-3 rounded-lg focus:border-[#1e40af] focus:ring-1 focus:ring-[#1e40af] outline-none transition text-gray-700 placeholder:text-gray-400"
          onChange={(e)=>setName(e.target.value)}
        />

        <input
          placeholder="Email"
          className="w-full border border-[#e5e7eb] p-3 mb-3 rounded-lg focus:border-[#1e40af] focus:ring-1 focus:ring-[#1e40af] outline-none transition text-gray-700 placeholder:text-gray-400"
          onChange={(e)=>setEmail(e.target.value)}
        />

        <input
          placeholder="Phone"
          className="w-full border border-[#e5e7eb] p-3 mb-3 rounded-lg focus:border-[#1e40af] focus:ring-1 focus:ring-[#1e40af] outline-none transition text-gray-700 placeholder:text-gray-400"
          onChange={(e)=>setPhone(e.target.value)}
        />

        <input
          type="password"
          placeholder="Password"
          className="w-full border border-[#e5e7eb] p-3 mb-4 rounded-lg focus:border-[#1e40af] focus:ring-1 focus:ring-[#1e40af] outline-none transition text-gray-700 placeholder:text-gray-400"
          onChange={(e)=>setPassword(e.target.value)}
        />

        <button
          onClick={register}
          className="w-full bg-[#1e40af] text-white p-3 rounded-lg font-semibold hover:bg-[#1e3a8a] transition-all"
        >
          {loading ? "Creating..." : "Create Admin"}
        </button>

        <p className="text-sm text-center mt-5 text-gray-500">
          Already admin? 
          <a href="/admin/login" className="text-[#1e40af] font-semibold ml-1 hover:underline">
            Login
          </a>
        </p>

      </div>

    </div>

  );

}