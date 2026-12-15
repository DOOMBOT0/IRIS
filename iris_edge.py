import cv2
from ultralytics import YOLO
import numpy as np
import requests
import threading
import yaml
from datetime import datetime, timezone

# ==========================================
# LOAD CONFIGURATION
# ==========================================
print("📋 Loading edge node configuration...")
with open('edge_config.yaml', 'r') as config_file:
    config = yaml.safe_load(config_file)

# Extract configuration values
INTERSECTION_ID = config['intersection_id']
LATITUDE = config['latitude']
LONGITUDE = config['longitude']
video_path = config['video_source']
SEND_INTERVAL_FRAMES = config.get('send_interval_frames', 30)
scale_factor = config.get('scale_factor', 0.5)

print(f"✅ Node: {INTERSECTION_ID}")
print(f"📍 Location: [{LATITUDE}, {LONGITUDE}]")
print(f"🎥 Video Source: {video_path}")

# ==========================================
# INITIALIZE COMPONENTS
# ==========================================
model = YOLO('yolov8n.pt') 
vehicle_classes = [2, 3, 5, 7] # Car, Motorcycle, Bus, Truck

API_URL = "http://127.0.0.1:8000/api/v1/telemetry/density"

cap = cv2.VideoCapture(video_path)
ret, first_frame = cap.read()
if not ret:
    print("❌ Error: Could not read video.")
    exit()

frame_height, frame_width = first_frame.shape[:2]
display_frame = cv2.resize(first_frame, (0, 0), fx=scale_factor, fy=scale_factor)

clicked_points_original = []

# ==========================================
# PHASE 1: ROI SELECTION (Mouse Callback)
# ==========================================
def click_event(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        true_x = int(x / scale_factor)
        true_y = int(y / scale_factor)
        clicked_points_original.append((true_x, true_y))
        
        cv2.circle(display_frame, (x, y), 5, (0, 0, 255), -1)
        if len(clicked_points_original) >= 2:
            last_true = clicked_points_original[-2]
            last_scaled_x = int(last_true[0] * scale_factor)
            last_scaled_y = int(last_true[1] * scale_factor)
            cv2.line(display_frame, (last_scaled_x, last_scaled_y), (x, y), (0, 255, 0), 2)
            
        cv2.imshow('Phase 1: Select ROI (P=Confirm, C=Clear, Q=Quit)', display_frame)

window_name_p1 = 'Phase 1: Select ROI (P=Confirm, C=Clear, Q=Quit)'
cv2.namedWindow(window_name_p1, cv2.WINDOW_NORMAL)
cv2.setMouseCallback(window_name_p1, click_event)

print("\n--- PHASE 1: ROI SELECTION ---")
print("Click the corners of the lane. Press 'P' to confirm, 'C' to clear, 'Q' to quit.")

roi_confirmed = False
roi_polygon = None

while not roi_confirmed:
    cv2.imshow(window_name_p1, display_frame)
    key = cv2.waitKey(1) & 0xFF
    
    if key == ord('q'):
        cap.release()
        cv2.destroyAllWindows()
        exit()
    elif key == ord('c'):
        clicked_points_original = []
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, first_frame = cap.read()
        display_frame = cv2.resize(first_frame, (0, 0), fx=scale_factor, fy=scale_factor)
        print("Points cleared.")
    elif key == ord('p'):
        if len(clicked_points_original) >= 3:
            roi_polygon = np.array(clicked_points_original, dtype=np.int32)
            roi_confirmed = True
            print(f"✅ ROI Confirmed with {len(clicked_points_original)} points. Starting Phase 2...")
        else:
            print("⚠️ Please click at least 3 points.")

cv2.destroyWindow(window_name_p1)

# ==========================================
# PHASE 2: YOLO PROCESSING & NON-BLOCKING API SEND
# ==========================================

# Create the permanent ROI Mask
roi_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)
cv2.fillPoly(roi_mask, [roi_polygon], 255)
total_roi_pixels = cv2.countNonZero(roi_mask)

# Reset video to start from the beginning
cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

print("\n--- PHASE 2: PROCESSING & SENDING TO BACKEND (Non-Blocking) ---")
frame_count = 0

# Background Thread Function for API calls
def send_to_backend_async(payload):
    try:
        response = requests.post(API_URL, json=payload, timeout=2)
        if response.status_code == 201:
            print(f"✅ Sent to backend: Density {payload['density_score']}%, Vehicles: {payload['vehicle_count']}")
        else:
            print(f"⚠️ Backend returned status {response.status_code}: {response.text}")
    except requests.exceptions.RequestException as e:
        print(f"❌ Backend connection failed: {e}")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    # Run YOLO inference
    results = model(frame, classes=vehicle_classes, verbose=False)
    
    # Create blank Vehicle Mask for this frame
    vehicle_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)
    vehicle_count_in_roi = 0

    # Filter detections and draw onto Vehicle Mask
    for box in results[0].boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        center_x = int((x1 + x2) / 2)
        center_y = int((y1 + y2) / 2)
        
        if cv2.pointPolygonTest(roi_polygon, (center_x, center_y), False) >= 0:
            vehicle_count_in_roi += 1
            cv2.rectangle(vehicle_mask, (x1, y1), (x2, y2), 255, -1)

    # Clip Vehicle Mask to ROI Mask
    clipped_mask = cv2.bitwise_and(vehicle_mask, roi_mask)
    occupied_pixels = cv2.countNonZero(clipped_mask)

    # Calculate True Density Score
    if total_roi_pixels > 0:
        density_score = (occupied_pixels / total_roi_pixels) * 100
    else:
        density_score = 0

    # ==========================================
    # NON-BLOCKING API SEND (Throttled)
    # ==========================================
    frame_count += 1
    if frame_count % SEND_INTERVAL_FRAMES == 0:
        payload = {
            "intersection_id": INTERSECTION_ID,
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "density_score": round(density_score, 2),
            "vehicle_count": vehicle_count_in_roi,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # Start a background thread
        threading.Thread(target=send_to_backend_async, args=(payload,), daemon=True).start()

    # Visualize results
    annotated_frame = results[0].plot()
    cv2.polylines(annotated_frame, [roi_polygon], isClosed=True, color=(0, 255, 0), thickness=4)
    cv2.putText(annotated_frame, f"Density: {density_score:.2f}% | Cars: {vehicle_count_in_roi}", (100, 100), 
                cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 4)

    # Resize for display
    display_frame_p2 = cv2.resize(annotated_frame, (0, 0), fx=scale_factor, fy=scale_factor)
    cv2.imshow('Phase 2: IRIS Traffic Monitor', display_frame_p2)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Clean up
cap.release()
cv2.destroyAllWindows()
