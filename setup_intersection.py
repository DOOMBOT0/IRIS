import cv2
import numpy as np
import json
import yaml
import os

# Fix RTSP UDP transport error
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"

# Load base config
with open('edge_config.yaml', 'r') as f:
    config = yaml.safe_load(f)

cap = cv2.VideoCapture(config['video_source'])
ret, frame = cap.read()
if not ret: exit("Error reading video")

scale_factor = config.get('scale_factor', 0.5)
display_frame = cv2.resize(frame, (0, 0), fx=scale_factor, fy=scale_factor)

# State variables
current_points = []
current_lanes = []
approaches = []
lane_counter = 1

def click_event(event, x, y, flags, param):
    global current_points
    if event == cv2.EVENT_LBUTTONDOWN:
        true_x, true_y = int(x / scale_factor), int(y / scale_factor)
        current_points.append((true_x, true_y))
        cv2.circle(display_frame, (x, y), 5, (0, 255, 255), -1)
        cv2.imshow('Setup', display_frame)

cv2.namedWindow('Setup', cv2.WINDOW_NORMAL)
cv2.setMouseCallback('Setup', click_event)

print("\n=== IRIS INTERSECTION SETUP ===")
print("[Click] Add point to current lane polygon")
print("[l] Finalize current lane")
print("[a] Finalize current approach (group of lanes)")
print("[c] Clear current lane points")
print("[s] Save configuration and exit")

while True:
    cv2.imshow('Setup', display_frame)
    key = cv2.waitKey(1) & 0xFF

    if key == ord('c'):
        current_points = []
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        _, frame = cap.read()
        display_frame = cv2.resize(frame, (0, 0), fx=scale_factor, fy=scale_factor)
        print("Cleared current points.")

    elif key == ord('l'):
        if len(current_points) >= 3:
            lane_id = f"lane_{lane_counter}"
            current_lanes.append({
                "lane_id": lane_id,
                "polygon_coords": current_points
            })
            print(f"✅ Saved {lane_id}")
            current_points = []
            lane_counter += 1
        else:
            print("⚠️ Need at least 3 points for a lane.")

    elif key == ord('a'):
        if current_lanes:
            approach_id = f"approach_{len(approaches) + 1}"
            approaches.append({
                "approach_id": approach_id,
                "lanes": current_lanes
            })
            print(f"🛣️ Saved {approach_id} with {len(current_lanes)} lanes.")
            current_lanes = []
        else:
            print("⚠️ Add at least one lane before finalizing an approach.")

    elif key == ord('s'):
        if current_lanes: 
            approach_id = f"approach_{len(approaches) + 1}"
            approaches.append({"approach_id": approach_id, "lanes": current_lanes})
            
        output = {
            "intersection_id": config['intersection_id'],
            "latitude": config['latitude'],
            "longitude": config['longitude'],
            "approaches": approaches
        }
        
        filename = f"{config['intersection_id'].lower()}_map.json"
        with open(filename, 'w') as f:
            json.dump(output, f, indent=2)
        print(f"💾 Saved topology to {filename}")
        break

cap.release()
cv2.destroyAllWindows()
