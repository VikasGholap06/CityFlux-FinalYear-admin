// Parking Violations Service
import { 
  collection, 
  addDoc, 
  updateDoc, 
  doc, 
  onSnapshot, 
  query, 
  orderBy, 
  where,
  serverTimestamp,
  getDocs,
  limit
} from "firebase/firestore";
import { db } from "./firebase";

const VIOLATIONS_COLLECTION = "parking_violations";

// Violation Types
export const VIOLATION_TYPES = {
  ILLEGAL_PARKING: "illegal_parking",
  OVER_CAPACITY: "over_capacity",
  NO_PARKING: "no_parking",
  DOUBLE_PARKING: "double_parking",
  HANDICAP_ZONE: "handicap_zone",
  FIRE_HYDRANT: "near_fire_hydrant",
  EXPIRED_METER: "expired_meter",
  UNAUTHORIZED: "unauthorized",
  OTHER: "other"
};

// Action Types
export const ACTION_TYPES = {
  WARNING: "warning",
  FINE: "fine",
  TOW: "tow"
};

// Fine Amounts (in INR)
export const FINE_AMOUNTS = {
  [VIOLATION_TYPES.ILLEGAL_PARKING]: 500,
  [VIOLATION_TYPES.OVER_CAPACITY]: 500,
  [VIOLATION_TYPES.NO_PARKING]: 1000,
  [VIOLATION_TYPES.DOUBLE_PARKING]: 750,
  [VIOLATION_TYPES.HANDICAP_ZONE]: 2000,
  [VIOLATION_TYPES.FIRE_HYDRANT]: 1500,
  [VIOLATION_TYPES.EXPIRED_METER]: 300,
  [VIOLATION_TYPES.UNAUTHORIZED]: 500,
  [VIOLATION_TYPES.OTHER]: 500
};

// Violation Status
export const VIOLATION_STATUS = {
  ACTIVE: "Active",
  PENDING: "Pending",
  RESOLVED: "Resolved",
  PAID: "Paid",
  APPEALED: "Appealed"
};

/**
 * Create a new parking violation
 */
export async function createViolation(violationData) {
  try {
    const violation = {
      actionType: violationData.actionType || ACTION_TYPES.WARNING,
      address: violationData.address || "",
      description: violationData.description || "",
      fineAmount: violationData.fineAmount || FINE_AMOUNTS[violationData.violationType] || 500,
      imageUrl: violationData.imageUrl || "",
      latitude: violationData.latitude || 0,
      longitude: violationData.longitude || 0,
      note: violationData.note || "Detected by AI Camera System",
      officerId: violationData.officerId || "SYSTEM_AI",
      status: violationData.status || VIOLATION_STATUS.ACTIVE,
      timestamp: serverTimestamp(),
      vehicleInfo: violationData.vehicleInfo || "Unknown",
      violationType: violationData.violationType || VIOLATION_TYPES.ILLEGAL_PARKING,
      parkingAreaId: violationData.parkingAreaId || "",
      parkingAreaName: violationData.parkingAreaName || "",
      totalSlots: violationData.totalSlots || 0,
      detectedVehicles: violationData.detectedVehicles || 0,
      detectionMethod: "AI_CAMERA",
      createdAt: serverTimestamp()
    };

    const docRef = await addDoc(collection(db, VIOLATIONS_COLLECTION), violation);
    console.log("✅ Violation created:", docRef.id);
    return { success: true, id: docRef.id };
  } catch (error) {
    console.error("❌ Error creating violation:", error);
    return { success: false, error: error.message };
  }
}

/**
 * Listen to violations in real-time
 */
export function listenViolations(callback, filters = {}) {
  let q = query(
    collection(db, VIOLATIONS_COLLECTION),
    orderBy("timestamp", "desc"),
    limit(100)
  );

  // Apply filters if provided
  if (filters.status) {
    q = query(
      collection(db, VIOLATIONS_COLLECTION),
      where("status", "==", filters.status),
      orderBy("timestamp", "desc"),
      limit(100)
    );
  }

  return onSnapshot(q, (snapshot) => {
    const violations = snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data(),
      timestamp: doc.data().timestamp?.toDate?.() || new Date()
    }));
    callback(violations);
  });
}

/**
 * Listen to violations for a specific parking area
 */
export function listenParkingViolations(parkingAreaId, callback) {
  const q = query(
    collection(db, VIOLATIONS_COLLECTION),
    where("parkingAreaId", "==", parkingAreaId),
    orderBy("timestamp", "desc"),
    limit(50)
  );

  return onSnapshot(q, (snapshot) => {
    const violations = snapshot.docs.map(doc => ({
      id: doc.id,
      ...doc.data(),
      timestamp: doc.data().timestamp?.toDate?.() || new Date()
    }));
    callback(violations);
  });
}

/**
 * Update violation status
 */
export async function updateViolationStatus(violationId, status, note = "") {
  try {
    await updateDoc(doc(db, VIOLATIONS_COLLECTION, violationId), {
      status,
      note: note || undefined,
      updatedAt: serverTimestamp()
    });
    console.log("✅ Violation status updated:", violationId, status);
    return { success: true };
  } catch (error) {
    console.error("❌ Error updating violation:", error);
    return { success: false, error: error.message };
  }
}

/**
 * Resolve a violation
 */
export async function resolveViolation(violationId, resolution = {}) {
  try {
    await updateDoc(doc(db, VIOLATIONS_COLLECTION, violationId), {
      status: VIOLATION_STATUS.RESOLVED,
      resolvedAt: serverTimestamp(),
      resolvedBy: resolution.resolvedBy || "admin",
      resolutionNote: resolution.note || "Resolved by admin",
      updatedAt: serverTimestamp()
    });
    console.log("✅ Violation resolved:", violationId);
    return { success: true };
  } catch (error) {
    console.error("❌ Error resolving violation:", error);
    return { success: false, error: error.message };
  }
}

/**
 * Get violation statistics
 */
export async function getViolationStats() {
  try {
    const snapshot = await getDocs(collection(db, VIOLATIONS_COLLECTION));
    const violations = snapshot.docs.map(doc => doc.data());

    const stats = {
      total: violations.length,
      active: violations.filter(v => v.status === VIOLATION_STATUS.ACTIVE).length,
      resolved: violations.filter(v => v.status === VIOLATION_STATUS.RESOLVED).length,
      pending: violations.filter(v => v.status === VIOLATION_STATUS.PENDING).length,
      totalFines: violations.reduce((sum, v) => sum + (parseFloat(v.fineAmount) || 0), 0),
      byType: {},
      byAction: {}
    };

    // Count by type
    Object.values(VIOLATION_TYPES).forEach(type => {
      stats.byType[type] = violations.filter(v => v.violationType === type).length;
    });

    // Count by action
    Object.values(ACTION_TYPES).forEach(action => {
      stats.byAction[action] = violations.filter(v => v.actionType === action).length;
    });

    return stats;
  } catch (error) {
    console.error("❌ Error getting violation stats:", error);
    return null;
  }
}

/**
 * Check if violation already exists for this vehicle recently (within last hour)
 */
export async function checkRecentViolation(vehicleInfo, parkingAreaId) {
  try {
    const oneHourAgo = new Date(Date.now() - 60 * 60 * 1000);
    
    const q = query(
      collection(db, VIOLATIONS_COLLECTION),
      where("vehicleInfo", "==", vehicleInfo),
      where("parkingAreaId", "==", parkingAreaId),
      orderBy("timestamp", "desc"),
      limit(1)
    );

    const snapshot = await getDocs(q);
    
    if (snapshot.empty) return false;
    
    const lastViolation = snapshot.docs[0].data();
    const violationTime = lastViolation.timestamp?.toDate?.() || new Date(0);
    
    return violationTime > oneHourAgo;
  } catch (error) {
    console.error("❌ Error checking recent violation:", error);
    return false;
  }
}
