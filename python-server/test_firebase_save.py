"""
Test Firebase Violation Save
Run this script to test if violations are saving to Firebase correctly
"""

import asyncio
import httpx
import json
import base64
import numpy as np
import cv2
from datetime import datetime

# Firebase Config
FIREBASE_CONFIG = {
    "apiKey": "AIzaSyBJX0hmi01TiQuSt0ZouAdoq1wFOz8g2mo",
    "projectId": "cityflux-1adab"
}

FIRESTORE_URL = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_CONFIG['projectId']}/databases/(default)/documents"


async def test_save_violation():
    """Test saving a violation directly to Firebase"""
    print("🧪 Testing Firebase Violation Save...")
    print(f"   Project: {FIREBASE_CONFIG['projectId']}")
    print(f"   URL: {FIRESTORE_URL}/parking-camera-violation")
    
    # Create a simple test image
    test_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.rectangle(test_frame, (100, 100), (540, 380), (0, 0, 255), 3)
    cv2.putText(test_frame, "TEST VIOLATION", (150, 250), 
                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)
    cv2.putText(test_frame, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), (150, 300), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
    
    # Encode as base64
    _, buffer = cv2.imencode('.jpg', test_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
    frame_base64 = base64.b64encode(buffer).decode('utf-8')
    
    # Build violation document
    violation_data = {
        "fields": {
            "type": {"stringValue": "parking_violation"},
            "camera_id": {"stringValue": "test-camera"},
            "parking_id": {"stringValue": "test-parking"},
            "parking_name": {"stringValue": "Test Parking Area"},
            "vehicle_count": {"integerValue": "10"},
            "total_slots": {"integerValue": "5"},
            "over_count": {"integerValue": "5"},
            "timestamp": {"stringValue": datetime.now().isoformat()},
            "date": {"stringValue": datetime.now().strftime("%Y-%m-%d")},
            "time": {"stringValue": datetime.now().strftime("%H:%M:%S")},
            "status": {"stringValue": "pending"},
            "evidence_image": {"stringValue": f"data:image/jpeg;base64,{frame_base64}"},
            "vehicle_details": {"stringValue": json.dumps([
                {"type": "car", "confidence": 95},
                {"type": "car", "confidence": 90}
            ])},
            "detected_plates": {"stringValue": json.dumps([
                {"plate_number": "MH12TEST001", "confidence": 92, "vehicle_type": "car"}
            ])}
        }
    }
    
    # Save to Firestore
    url = f"{FIRESTORE_URL}/parking-camera-violation?key={FIREBASE_CONFIG['apiKey']}"
    print(f"\n📤 Sending POST request to Firebase...")
    print(f"   URL: {url}")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=violation_data)
            
            print(f"\n📥 Response:")
            print(f"   Status: {response.status_code}")
            
            if response.status_code in [200, 201]:
                print(f"\n✅ SUCCESS! Violation saved to Firebase!")
                result = response.json()
                doc_name = result.get("name", "")
                doc_id = doc_name.split("/")[-1] if doc_name else "unknown"
                print(f"   Document ID: {doc_id}")
                print(f"\n🔗 Check Firebase Console:")
                print(f"   https://console.firebase.google.com/project/{FIREBASE_CONFIG['projectId']}/firestore/data/parking-camera-violation")
                return True
            else:
                print(f"\n❌ FAILED! Status: {response.status_code}")
                print(f"   Error: {response.text[:500]}")
                return False
                
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("🧪 Firebase Violation Save Test")
    print("=" * 60)
    
    result = asyncio.run(test_save_violation())
    
    print("\n" + "=" * 60)
    if result:
        print("✅ TEST PASSED - Firebase save is working!")
    else:
        print("❌ TEST FAILED - Check error messages above")
    print("=" * 60)
