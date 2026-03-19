import { signInAnonymously } from "firebase/auth";
import { auth } from "./firebase";

export async function ensureAuth() {
  if (!auth.currentUser) {
    await signInAnonymously(auth);
  }
}