// Parking Violations Service
import { 
  collection, 
  addDoc, 
  updateDoc, 
  doc, 
  getDoc,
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
const CAMERA_VIOLATIONS_COLLECTION = "parking-camera-violation";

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

export const VIOLATION_SOURCES = {
  ADMIN_MANUAL: "ADMIN_MANUAL",
  AI_CAMERA: "AI_CAMERA"
};

export function normalizeVehicleNumber(plate = "") {
  return String(plate || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}

function toDateValue(value) {
  if (!value) return new Date(0);
  if (value?.toDate) return value.toDate();
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? new Date(0) : parsed;
}

function mapViolationDoc(docSnap, sourceCollection) {
  const data = docSnap.data() || {};
  const rawVehicle =
    data.vehicleNumber ||
    data.vehicleInfo ||
    data.plate_number ||
    "Unknown";
  const evidenceUrl =
    data.imageUrl ||
    data.evidenceImageUrl ||
    data.evidence_image ||
    "";
  const violationType =
    data.violationType ||
    (data.type === "unbooked_vehicle_violation" ? VIOLATION_TYPES.UNAUTHORIZED : VIOLATION_TYPES.OTHER);
  const parkingAreaName =
    data.parkingAreaName ||
    data.parking_name ||
    data.address ||
    "";
  return {
    id: docSnap.id,
    ...data,
    sourceCollection,
    source: data.source || (sourceCollection === CAMERA_VIOLATIONS_COLLECTION ? VIOLATION_SOURCES.AI_CAMERA : VIOLATION_SOURCES.ADMIN_MANUAL),
    imageUrl: evidenceUrl,
    evidenceImageUrl: evidenceUrl,
    violationType,
    parkingAreaName,
    ownerPhone: data.ownerPhone || data.owner_phone || "",
    notificationStatus: data.notificationStatus || "not_sent",
    vehicleNumber: rawVehicle,
    vehicleInfo: rawVehicle,
    normalizedPlate: data.normalizedPlate || normalizeVehicleNumber(rawVehicle),
    timestamp: toDateValue(data.timestamp)
  };
}

/**
 * Create a new parking violation
 */
export async function createViolation(violationData) {
  try {
    const rawVehicle = violationData.vehicleNumber || violationData.vehicleInfo || "";
    const normalizedPlate = normalizeVehicleNumber(rawVehicle);
    const violation = {
      actionType: violationData.actionType || ACTION_TYPES.WARNING,
      address: violationData.address || "",
      description: violationData.description || "",
      fineAmount: violationData.fineAmount || FINE_AMOUNTS[violationData.violationType] || 500,
      imageUrl: violationData.imageUrl || violationData.evidenceImageUrl || "",
      evidenceImageUrl: violationData.evidenceImageUrl || violationData.imageUrl || "",
      evidenceImageSource: violationData.evidenceImageSource || "manual",
      latitude: violationData.latitude || 0,
      longitude: violationData.longitude || 0,
      note: violationData.note || "Detected by AI Camera System",
      officerId: violationData.officerId || "SYSTEM_AI",
      issuedBy: violationData.issuedBy || violationData.officerId || "SYSTEM_AI",
      issuedAt: serverTimestamp(),
      dueAt: violationData.dueAt || null,
      status: violationData.status || VIOLATION_STATUS.ACTIVE,
      timestamp: serverTimestamp(),
      vehicleInfo: rawVehicle || "Unknown",
      vehicleNumber: rawVehicle || "Unknown",
      normalizedPlate,
      violationType: violationData.violationType || VIOLATION_TYPES.ILLEGAL_PARKING,
      parkingAreaId: violationData.parkingAreaId || "",
      parkingAreaName: violationData.parkingAreaName || "",
      totalSlots: violationData.totalSlots || 0,
      detectedVehicles: violationData.detectedVehicles || 0,
      ownerPhone: violationData.ownerPhone || "",
      ownerUserId: violationData.ownerUserId || "",
      source: violationData.source || VIOLATION_SOURCES.AI_CAMERA,
      notificationStatus: violationData.notificationStatus || "not_sent",
      notificationAttempts: violationData.notificationAttempts || 0,
      detectionMethod: violationData.detectionMethod || "AI_CAMERA",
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
  let manualQ = query(
    collection(db, VIOLATIONS_COLLECTION),
    orderBy("timestamp", "desc"),
    limit(100)
  );
  let cameraQ = query(
    collection(db, CAMERA_VIOLATIONS_COLLECTION),
    orderBy("timestamp", "desc"),
    limit(100)
  );

  // Apply filters if provided
  if (filters.status) {
    manualQ = query(
      collection(db, VIOLATIONS_COLLECTION),
      where("status", "==", filters.status),
      orderBy("timestamp", "desc"),
      limit(100)
    );
    cameraQ = query(
      collection(db, CAMERA_VIOLATIONS_COLLECTION),
      where("status", "==", filters.status),
      orderBy("timestamp", "desc"),
      limit(100)
    );
  }

  let manualItems = [];
  let cameraItems = [];
  const emit = () => {
    const merged = [...manualItems, ...cameraItems]
      .sort((a, b) => (b.timestamp?.getTime?.() || 0) - (a.timestamp?.getTime?.() || 0))
      .slice(0, 150);
    callback(merged);
  };

  const unManual = onSnapshot(manualQ, (snapshot) => {
    manualItems = snapshot.docs.map((d) => mapViolationDoc(d, VIOLATIONS_COLLECTION));
    emit();
  });
  const unCamera = onSnapshot(cameraQ, (snapshot) => {
    cameraItems = snapshot.docs.map((d) => mapViolationDoc(d, CAMERA_VIOLATIONS_COLLECTION));
    emit();
  });

  return () => {
    unManual();
    unCamera();
  };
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
    const normalizedPlate = normalizeVehicleNumber(vehicleInfo);
    if (!normalizedPlate || !parkingAreaId) return false;
    const oneHourAgo = new Date(Date.now() - 60 * 60 * 1000);
    
    // Avoid composite index requirement:
    // query by normalizedPlate only, then filter parking area + time in JS.
    const q = query(
      collection(db, VIOLATIONS_COLLECTION),
      where("normalizedPlate", "==", normalizedPlate),
      limit(20)
    );

    const snapshot = await getDocs(q);
    
    if (snapshot.empty) return false;
    const recentInArea = snapshot.docs
      .map((d) => d.data() || {})
      .filter((v) => String(v.parkingAreaId || "") === String(parkingAreaId))
      .some((v) => toDateValue(v.timestamp) > oneHourAgo);

    return recentInArea;
  } catch (error) {
    console.error("❌ Error checking recent violation:", error);
    return false;
  }
}

export async function findOwnerContactByVehicle(vehicleNumber) {
  const normalizedPlate = normalizeVehicleNumber(vehicleNumber);
  if (!normalizedPlate) return { phone: "", userId: "", bookingId: "" };

  const bookingFields = ["vehicleNumber", "vehicle_number", "vehicleNo"];
  let bookingDoc = null;

  for (const field of bookingFields) {
    const q = query(
      collection(db, "bookings"),
      where(field, "==", normalizedPlate),
      limit(10)
    );
    const snapshot = await getDocs(q);
    if (!snapshot.empty) {
      bookingDoc = snapshot.docs[0];
      break;
    }
  }

  if (!bookingDoc) return { phone: "", userId: "", bookingId: "" };

  const booking = bookingDoc.data() || {};
  const directPhone = booking.phone || booking.mobile || booking.contactPhone || "";
  const userId = booking.userId || booking.uid || "";
  if (directPhone) {
    return { phone: String(directPhone), userId: String(userId || ""), bookingId: bookingDoc.id };
  }

  if (!userId) {
    return { phone: "", userId: "", bookingId: bookingDoc.id };
  }

  const userSnap = await getDoc(doc(db, "users", userId));
  const user = userSnap.exists() ? (userSnap.data() || {}) : {};
  const phone = user.phone || user.mobile || user.contactPhone || "";
  return {
    phone: String(phone || ""),
    userId: String(userId),
    bookingId: bookingDoc.id
  };
}

export async function createManualViolation(violationData) {
  const normalizedPlate = normalizeVehicleNumber(violationData.vehicleNumber || violationData.vehicleInfo);
  if (!normalizedPlate || !violationData.parkingAreaId) {
    return { success: false, error: "Vehicle number and parking zone are required." };
  }

  const allowDuplicate = Boolean(violationData.allowDuplicate);
  const duplicateExists = await checkRecentViolation(normalizedPlate, violationData.parkingAreaId);
  if (duplicateExists && !allowDuplicate) {
    return { success: false, error: "Recent violation already exists for this vehicle in this zone." };
  }

  return createViolation({
    ...violationData,
    actionType: "illegal_parking",
    vehicleNumber: normalizedPlate,
    vehicleInfo: normalizedPlate,
    normalizedPlate,
    source: VIOLATION_SOURCES.ADMIN_MANUAL,
    detectionMethod: "ADMIN_MANUAL",
    note: violationData.note || "Raised by admin"
  });
}
