import { NextRequest, NextResponse } from "next/server";
import OpenAI from "openai";
import { initializeApp, getApps } from "firebase/app";
import { getFirestore, collection, addDoc, getDocs, doc, updateDoc, query, orderBy, limit } from "firebase/firestore";
import { getDatabase, ref, get } from "firebase/database";

// Firebase config
const firebaseConfig = {
  apiKey: "AIzaSyBJX0hmi01TiQuSt0ZouAdoq9wFOz8g2mo",
  authDomain: "cityflux-1adab.firebaseapp.com",
  databaseURL: "https://cityflux-1adab-default-rtdb.firebaseio.com",
  projectId: "cityflux-1adab",
  storageBucket: "cityflux-1adab.firebasestorage.app",
  messagingSenderId: "738657526468",
  appId: "1:738657526468:web:aea89b584dcb4460d49f91"
};

// Initialize Firebase
const app = getApps().length === 0 ? initializeApp(firebaseConfig) : getApps()[0];
const db = getFirestore(app);
const realtimeDb = getDatabase(app);

// Initialize OpenAI
const openai = new OpenAI({
  apiKey: process.env.OPENAI_API_KEY,
});

// Define functions the AI can call
const functions: OpenAI.Chat.Completions.ChatCompletionTool[] = [
  {
    type: "function",
    function: {
      name: "get_reports_summary",
      description: "Get a summary of citizen reports including counts by status and type",
      parameters: {
        type: "object",
        properties: {
          status: {
            type: "string",
            enum: ["all", "Pending", "In Progress", "Resolved"],
            description: "Filter by status",
          },
          type: {
            type: "string",
            enum: ["all", "accident", "traffic", "parking", "infrastructure"],
            description: "Filter by report type",
          },
        },
        required: [],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "create_alert",
      description: "Create and broadcast an emergency alert to citizens and/or traffic police",
      parameters: {
        type: "object",
        properties: {
          title: {
            type: "string",
            description: "Alert title",
          },
          message: {
            type: "string",
            description: "Alert message content",
          },
          priority: {
            type: "string",
            enum: ["low", "medium", "high", "critical"],
            description: "Alert priority level",
          },
          target: {
            type: "string",
            enum: ["all", "citizens", "police"],
            description: "Who should receive the alert",
          },
          location: {
            type: "string",
            description: "Location related to the alert (optional)",
          },
        },
        required: ["title", "message", "priority", "target"],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "update_report_status",
      description: "Update the status of a citizen report",
      parameters: {
        type: "object",
        properties: {
          reportId: {
            type: "string",
            description: "The ID of the report to update",
          },
          newStatus: {
            type: "string",
            enum: ["Pending", "In Progress", "Resolved"],
            description: "The new status",
          },
        },
        required: ["reportId", "newStatus"],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "get_traffic_status",
      description: "Get current traffic status from sensors across the city",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "get_parking_status",
      description: "Get current parking lot occupancy status",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "get_camera_status",
      description: "Get status of all surveillance cameras",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      },
    },
  },
];

// Firebase-connected function implementations
async function getReportsSummary(status: string = "all", type: string = "all") {
  try {
    const reportsQuery = query(collection(db, "reports"), orderBy("createdAt", "desc"), limit(100));
    const snapshot = await getDocs(reportsQuery);
    const reports = snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));

    let filtered = reports;
    if (status !== "all") {
      filtered = filtered.filter((r: any) => r.status === status);
    }
    if (type !== "all") {
      filtered = filtered.filter((r: any) => r.type === type);
    }

    return {
      total: filtered.length,
      byStatus: {
        Pending: filtered.filter((r: any) => r.status === "Pending").length,
        "In Progress": filtered.filter((r: any) => r.status === "In Progress").length,
        Resolved: filtered.filter((r: any) => r.status === "Resolved").length,
      },
      byType: {
        accident: filtered.filter((r: any) => r.type === "accident").length,
        traffic: filtered.filter((r: any) => r.type === "traffic").length,
        parking: filtered.filter((r: any) => r.type === "parking").length,
        infrastructure: filtered.filter((r: any) => r.type === "infrastructure").length,
      },
      recentReports: filtered.slice(0, 5).map((r: any) => ({
        id: r.id,
        title: r.title,
        type: r.type,
        status: r.status,
        location: r.location,
      })),
      source: "Firebase Firestore"
    };
  } catch (error) {
    console.error("Error fetching reports:", error);
    return { error: "Failed to fetch reports from Firebase", total: 0 };
  }
}

async function createAlert(
  title: string,
  message: string,
  priority: string,
  target: string,
  location?: string
) {
  try {
    const alertData = {
      title,
      message,
      priority,
      target,
      location: location || null,
      createdAt: new Date().toISOString(),
      status: "sent",
      sentBy: "AI Assistant"
    };

    const alertRef = await addDoc(collection(db, "alerts"), alertData);
    
    return {
      success: true,
      alertId: alertRef.id,
      message: `Alert "${title}" created and saved to Firebase. Will be broadcasted to ${target}`,
      details: { id: alertRef.id, ...alertData }
    };
  } catch (error) {
    console.error("Error creating alert:", error);
    return { success: false, error: "Failed to create alert in Firebase" };
  }
}

async function updateReportStatus(reportId: string, newStatus: string) {
  try {
    const reportRef = doc(db, "reports", reportId);
    await updateDoc(reportRef, {
      status: newStatus,
      updatedAt: new Date().toISOString()
    });
    
    return {
      success: true,
      message: `Report ${reportId} status updated to "${newStatus}" in Firebase`,
    };
  } catch (error) {
    console.error("Error updating report:", error);
    return { success: false, error: "Failed to update report in Firebase" };
  }
}

async function getTrafficStatus() {
  try {
    const trafficRef = ref(realtimeDb, "traffic");
    const snapshot = await get(trafficRef);
    const data = snapshot.val();

    if (data) {
      return {
        ...data,
        source: "Firebase Realtime Database"
      };
    }
    
    return {
      overallStatus: "moderate",
      congestionLevel: 45,
      hotspots: [
        { location: "Kranti Chowk", level: "high", waitTime: "12 min" },
        { location: "Station Road", level: "moderate", waitTime: "5 min" },
        { location: "Jalna Road", level: "low", waitTime: "2 min" },
      ],
      lastUpdated: new Date().toISOString(),
      source: "Default data (no Firebase data)"
    };
  } catch (error) {
    console.error("Error fetching traffic:", error);
    return { error: "Failed to fetch traffic status" };
  }
}

async function getParkingStatus() {
  try {
    // Fetch from Firestore parking collection (same as parking page)
    const parkingCollection = collection(db, "parking");
    const snapshot = await getDocs(parkingCollection);
    
    if (!snapshot.empty) {
      const lots = snapshot.docs.map(doc => {
        const data = doc.data();
        const totalSlots = data.totalSlots || 0;
        const availableSlots = data.availableSlots || 0;
        const occupied = totalSlots - availableSlots;
        const occupancyRate = totalSlots > 0 ? Math.round((occupied / totalSlots) * 100) : 0;
        
        // Handle GeoPoint or array format for location
        let locationArray = null;
        if (data.location) {
          if (data.location.latitude !== undefined && data.location.longitude !== undefined) {
            locationArray = [data.location.latitude, data.location.longitude];
          } else if (Array.isArray(data.location)) {
            locationArray = data.location;
          }
        }
        
        return {
          id: doc.id,
          name: data.address,
          totalSpots: totalSlots,
          availableSpots: availableSlots,
          occupiedSpots: occupied,
          occupancyRate,
          isLegal: data.isLegal,
          location: locationArray
        };
      });

      const totalSlots = lots.reduce((sum, lot) => sum + lot.totalSpots, 0);
      const totalAvailable = lots.reduce((sum, lot) => sum + lot.availableSpots, 0);
      const overallOccupancy = totalSlots > 0 ? Math.round(((totalSlots - totalAvailable) / totalSlots) * 100) : 0;

      return {
        totalLots: lots.length,
        totalSlots,
        totalAvailable,
        totalOccupied: totalSlots - totalAvailable,
        overallOccupancy,
        lots,
        source: "Firebase Firestore (parking collection)"
      };
    }
    
    return {
      totalLots: 0,
      totalSlots: 0,
      totalAvailable: 0,
      totalOccupied: 0,
      overallOccupancy: 0,
      lots: [],
      source: "No parking areas configured yet"
    };
  } catch (error) {
    console.error("Error fetching parking:", error);
    return { error: "Failed to fetch parking status" };
  }
}

async function getCameraStatus() {
  try {
    // Fetch parking areas from Firestore to include as parking cameras
    const parkingCollection = collection(db, "parking");
    const snapshot = await getDocs(parkingCollection);
    
    const parkingCameras = snapshot.docs.map(doc => {
      const data = doc.data();
      return {
        id: `PARK_${doc.id}`,
        name: `${data.address} Parking`,
        status: "online",
        type: "parking",
        totalSlots: data.totalSlots,
        availableSlots: data.availableSlots
      };
    });

    // Static traffic/surveillance cameras
    const staticCameras = [
      { id: "CAM001", name: "Station Road Junction", status: "online", type: "traffic" },
      { id: "CAM002", name: "Kranti Chowk", status: "online", type: "traffic" },
      { id: "CAM003", name: "Cidco Bus Stand", status: "online", type: "surveillance" },
      { id: "CAM004", name: "Mondha Market", status: "online", type: "surveillance" },
      { id: "CAM005", name: "Airport Road", status: "online", type: "traffic" },
    ];

    const allCameras = [...staticCameras, ...parkingCameras];

    return {
      totalCameras: allCameras.length,
      online: allCameras.filter(c => c.status === "online").length,
      offline: allCameras.filter(c => c.status === "offline").length,
      byType: {
        traffic: allCameras.filter(c => c.type === "traffic").length,
        parking: allCameras.filter(c => c.type === "parking").length,
        surveillance: allCameras.filter(c => c.type === "surveillance").length,
      },
      cameras: allCameras,
      source: "Live data from Firebase"
    };
  } catch (error) {
    console.error("Error fetching camera status:", error);
    return { error: "Failed to fetch camera status" };
  }
}

// Execute function based on AI's decision
async function executeFunction(name: string, args: any) {
  switch (name) {
    case "get_reports_summary":
      return await getReportsSummary(args.status, args.type);
    case "create_alert":
      return await createAlert(args.title, args.message, args.priority, args.target, args.location);
    case "update_report_status":
      return await updateReportStatus(args.reportId, args.newStatus);
    case "get_traffic_status":
      return await getTrafficStatus();
    case "get_parking_status":
      return await getParkingStatus();
    case "get_camera_status":
      return await getCameraStatus();
    default:
      return { error: "Unknown function" };
  }
}

const systemPrompt = `You are the AI Assistant for Chh. Sambhaji Nagar Municipal Corporation's Smart City Command Center. 

Your role is to help administrators manage the city efficiently. You can:
1. Query and analyze citizen reports (accidents, traffic issues, parking problems, infrastructure)
2. Create and broadcast emergency alerts to citizens and traffic police
3. Update report statuses
4. Monitor traffic conditions
5. Check parking lot occupancy
6. Monitor surveillance camera status

When creating alerts, ensure the message is clear and actionable. For critical situations, always set priority to "critical" or "high".

Always be helpful, concise, and professional. If you need to take an action, use the appropriate function. After taking an action, confirm what you did to the user.

City context: Chh. Sambhaji Nagar (formerly Aurangabad) is a major city in Maharashtra, India. Key areas include Kranti Chowk, Station Road, Cidco, Jalna Road, Mondha Market, Prozone Mall, and the Airport Road area.

Respond in the same language the user uses (Hindi or English).`;

export async function POST(request: NextRequest) {
  try {
    const { messages, conversationHistory = [] } = await request.json();

    if (!process.env.OPENAI_API_KEY) {
      return NextResponse.json({
        response: "⚠️ OpenAI API key not configured. Please add OPENAI_API_KEY to your .env.local file.",
        success: false,
      });
    }

    const fullMessages = [
      { role: "system" as const, content: systemPrompt },
      ...conversationHistory,
      { role: "user" as const, content: messages },
    ];

    const response = await openai.chat.completions.create({
      model: "gpt-4o",
      messages: fullMessages,
      tools: functions,
      tool_choice: "auto",
    });

    const assistantMessage = response.choices[0].message;
    let finalResponse = assistantMessage.content;
    const toolCalls = assistantMessage.tool_calls;

    // If AI wants to call functions
    if (toolCalls && toolCalls.length > 0) {
      const functionResults: any[] = [];

      for (const toolCall of toolCalls) {
        const functionName = toolCall.function.name;
        const functionArgs = JSON.parse(toolCall.function.arguments);
        const result = await executeFunction(functionName, functionArgs);
        functionResults.push({
          tool_call_id: toolCall.id,
          role: "tool" as const,
          content: JSON.stringify(result),
        });
      }

      // Get final response after function execution
      const secondResponse = await openai.chat.completions.create({
        model: "gpt-4o",
        messages: [
          ...fullMessages,
          assistantMessage,
          ...functionResults,
        ],
      });

      finalResponse = secondResponse.choices[0].message.content;
    }

    return NextResponse.json({
      response: finalResponse,
      success: true,
    });
  } catch (error: any) {
    console.error("AI API Error:", error);
    return NextResponse.json(
      { error: error.message || "Failed to process request", success: false },
      { status: 500 }
    );
  }
}
