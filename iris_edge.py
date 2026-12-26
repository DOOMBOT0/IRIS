import cv2
import numpy as np
import requests
import threading
import json
import yaml
from datetime import datetime, timezone
from ultralytics import YOLO

# Load configs
with open('edge_config.yaml', 'r') as f:
    config = yaml.safe_load(f)

map_file = f"{config['intersection_id'].lower()}_map.json"
with open(map_file, 'r') as f:
    intersection_map = json.load(f)

# Initialize
model = YOLO('yolo11n.pt')
vehicle_classes = [2, 3, 5, 7]
API_URL = "http://127.0.0.1:8000/api/v1/telemetry/density"

cap = cv2.VideoCapture(config['video_source'])
ret, frame = cap.read()
if not ret:
    exit("Error reading video")

frame_h, frame_w = frame.shape[:2]
scale_factor = config.get('scale_factor', 0.5)

def send_to_backend_async(payload):
    try:
        # FIX: actually check the response code so we don't print false ✅
        response = requests.post(API_URL, json=payload, timeout=5)
        if response.status_code == 201:
            print(f"✅ Sent: {payload['intersection_id']} "
                  f"({len(payload['approaches'])} approaches, "
                  f"max density {payload['density_score']}%)")
        else:
            print(f"⚠️ Backend rejected {response.status_code}: {response.text[:200]}")
    except Exception as e:
        print(f"❌ Backend error: {e}")

frame_count = 0
sender = None
while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    results = model(frame, classes=vehicle_classes, verbose=False)
    approach_payloads = []

    for approach in intersection_map['approaches']:
        lane_data = []
        total_occ = 0      # FIX: separate accumulators
        total_area = 0     # FIX: this is the sum of ALL lane areas

        for lane in approach['lanes']:
            pts = np.array(lane['polygon_coords'], dtype=np.int32)
            mask = np.zeros((frame_h, frame_w), dtype=np.uint8)
            cv2.fillPoly(mask, [pts], 255)
            lane_area = cv2.countNonZero(mask)   # FIX: don't overwrite total_pix

            vehicle_mask = np.zeros((frame_h, frame_w), dtype=np.uint8)
            count = 0
            for box in results[0].boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cx, cy = int((x1 + x2) / 2), int((y1 + y2) / 2)
                if cv2.pointPolygonTest(pts, (cx, cy), False) >= 0:
                    count += 1
                    cv2.rectangle(vehicle_mask, (x1, y1), (x2, y2), 255, -1)

            clipped = cv2.bitwise_and(vehicle_mask, mask)
            occ = cv2.countNonZero(clipped)
            lane_density = (occ / lane_area * 100) if lane_area > 0 else 0

            total_occ += occ
            total_area += lane_area   # FIX: correct accumulation

            lane_data.append({
                "lane_id": lane['lane_id'],
                "density": round(lane_density, 2),
                "count": count
            })

        # FIX: correct approach density = occupied / total area across all lanes
        app_density = (total_occ / total_area * 100) if total_area > 0 else 0
        approach_payloads.append({
            "approach_id": approach['approach_id'],
            "lanes": lane_data,
            "total_density": round(app_density, 2),
            "total_count": sum(l['count'] for l in lane_data),
            "graph_edge_id": approach['lanes'][0].get('graph_edge_id')
        })

    # ---- Visualization: draw EVERY lane polygon, not just the first ----
    for approach in intersection_map['approaches']:
        for lane in approach['lanes']:
            pts = np.array(lane['polygon_coords'], dtype=np.int32)
            cv2.polylines(frame, [pts], True, (0, 255, 0), 2)
            M = cv2.moments(pts)
            if M['m00'] != 0:
                cx = int(M['m10'] / M['m00'])
                cy = int(M['m01'] / M['m00'])
                # find this lane's density to label it
                for ap in approach_payloads:
                    if ap['approach_id'] == approach['approach_id']:
                        for ld in ap['lanes']:
                            if ld['lane_id'] == lane['lane_id']:
                                cv2.putText(frame,
                                            f"{lane['lane_id']}: {ld['density']}%",
                                            (cx - 40, cy), cv2.FONT_HERSHEY_SIMPLEX,
                                            0.7, (0, 0, 255), 2)

    for box in results[0].boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
        cv2.putText(frame, "Car", (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)

    display = cv2.resize(frame, (0, 0), fx=scale_factor, fy=scale_factor)
    cv2.imshow('IRIS Edge', display)

    frame_count += 1
    # Send periodically, but never while the previous request is still waiting
    if frame_count % config.get('send_interval_frames', 30) == 0 and not (sender and sender.is_alive()):
        # FIX: compute top-level aggregate so the frontend's existing
        # density_score / vehicle_count fields keep working
        max_density = max((a['total_density'] for a in approach_payloads), default=0.0)
        total_count = sum(a['total_count'] for a in approach_payloads)
        payload = {
            "intersection_id": intersection_map['intersection_id'],
            "latitude": intersection_map['latitude'],
            "longitude": intersection_map['longitude'],
            "density_score": round(max_density, 2),   # ← top-level for frontend
            "vehicle_count": total_count,             # ← top-level for frontend
            "approaches": approach_payloads,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        sender = threading.Thread(target=send_to_backend_async, args=(payload,), daemon=True)
        sender.start()

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
