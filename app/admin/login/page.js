"use client";

import { useState } from "react";
import { signInWithEmailAndPassword } from "firebase/auth";
import { auth } from "../../../services/firebase";
import { useRouter } from "next/navigation";

export default function AdminLogin(){

const [email,setEmail] = useState("");
const [password,setPassword] = useState("");
const [loading,setLoading] = useState(false);

const router = useRouter();

async function login(){

try{

setLoading(true);

await signInWithEmailAndPassword(auth,email,password);

router.push("/dashboard");

}catch(e){

alert("Invalid admin credentials");

}

setLoading(false);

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

<h2 className="text-xl font-bold mb-2 text-center text-[#1e40af]">
Admin Login
</h2>

<p className="text-gray-500 text-sm mb-6 text-center">
Smart City Command Center
</p>

<input
placeholder="Admin Email"
className="w-full border border-[#e5e7eb] p-3 mb-3 rounded-lg focus:border-[#1e40af] focus:ring-1 focus:ring-[#1e40af] outline-none transition text-gray-700 placeholder:text-gray-400"
onChange={(e)=>setEmail(e.target.value)}
/>

<input
type="password"
placeholder="Password"
className="w-full border border-[#e5e7eb] p-3 mb-4 rounded-lg focus:border-[#1e40af] focus:ring-1 focus:ring-[#1e40af] outline-none transition text-gray-700 placeholder:text-gray-400"
onChange={(e)=>setPassword(e.target.value)}
/>

<button
onClick={login}
className="w-full bg-[#1e40af] text-white p-3 rounded-lg font-semibold hover:bg-[#1e3a8a] transition-all"
>
{loading ? "Signing in..." : "Admin Login"}
</button>

<p className="text-center text-sm mt-5 text-gray-500">
No admin account?
<a
href="/admin/register"
className="text-[#1e40af] font-semibold ml-1 hover:underline"
>
Create Admin Account
</a>
</p>

</div>

</div>

)

}
