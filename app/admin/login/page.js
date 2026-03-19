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

function getLoginErrorMessage(error){

if(error?.code === "auth/invalid-credential"){
return "Invalid admin credentials.";
}

if(error?.code === "auth/user-not-found"){
return "No account found for this email.";
}

if(error?.code === "auth/wrong-password"){
return "Incorrect password.";
}

if(error?.code === "auth/invalid-email"){
return "Please enter a valid email address.";
}

return "Login failed. Please try again.";

}

async function login(){

try{

setLoading(true);

await signInWithEmailAndPassword(auth,email,password);

router.push("/dashboard");

}catch(e){

alert(getLoginErrorMessage(e));

} finally {

setLoading(false);

}

}

return(

<div className="flex items-center justify-center min-h-screen bg-gradient-to-br from-blue-100 to-blue-200">

<div className="bg-white shadow-xl rounded-xl p-8 w-96">

<h2 className="text-2xl font-bold mb-2 text-center">
CityFlux Admin
</h2>

<p className="text-gray-500 text-sm mb-6 text-center">
Solapur Smart City Command Center
</p>

<input
placeholder="Admin Email"
className="w-full border p-2 mb-4 rounded"
onChange={(e)=>setEmail(e.target.value)}
/>

<input
type="password"
placeholder="Password"
className="w-full border p-2 mb-4 rounded"
onChange={(e)=>setPassword(e.target.value)}
/>

<button
onClick={login}
className="w-full bg-blue-600 text-white p-2 rounded-lg"

>

{loading ? "Signing in..." : "Admin Login"}

</button>

<p className="text-center text-sm mt-4">

No admin account?

<a
href="/admin/register"
className="text-blue-600 font-semibold ml-1"

>

Create Admin Account

</a>

</p>

</div>

</div>

)

}
