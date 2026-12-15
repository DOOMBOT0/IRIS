import cv2
from ultralytics import YOLO
import numpy as np

# --- CONFIGURATION ---
video_path = 'Road traffic video for object recognition.mp4'
model = YOLO('yolov8n.pt') 
vehicle_classes = [2, 3, 5, 7] # Car, Motorcycle, Bus, Truck
scale_factor = 0.5 # Shrinks 4K to 50% for display

cap = cv2.VideoCapture(video_path)
ret, first_frame = cap.read()
if not ret:
    print("Error: Could not read video.")
    exit()

frame_height, frame_width = first_frame.shape[:2]
display_frame = cv2.resize(first_frame, (0, 0), fx=scale_factor, fy=scale_factor)

clicked_points_original = []

# --- MOUSE CALLBACK FOR PHASE 1 ---
def click_event(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        # Scale coordinates back to original 4K resolution
        true_x = int(x / scale_factor)
        true_y = int(y / scale_factor)
        clicked_points_original.append((true_x, true_y))
        
        print(f"Clicked (True 4K): [{true_x}, {true_y}]")
        
        # Draw visual feedback on the shrunk display frame
        cv2.circle(display_frame, (x, y), 5, (0, 0, 255), -1)
        if len(clicked_points_original) >= 2:
            last_true = clicked_points_original[-2]
            last_scaled_x = int(last_true[0] * scale_factor)
            last_scaled_y = int(last_true[1] * scale_factor)
            cv2.line(display_frame, (last_scaled_x, last_scaled_y), (x, y), (0, 255, 0), 2)
            
        cv2.imshow('Phase 1: Select ROI (P=Confirm, C=Clear, Q=Quit)', display_frame)

# ==========================================
# PHASE 1: ROI SELECTION
# ==========================================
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
            print(f"ROI Confirmed with {len(clicked_points_original)} points. Starting Phase 2...")
        else:
            print("Please click at least 3 points.")

cv2.destroyWindow(window_name_p1)

# ==========================================
# PHASE 2: YOLO PROCESSING & DENSITY CALC
# ==========================================

# 1. Create the permanent ROI Mask
roi_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)
cv2.fillPoly(roi_mask, [roi_polygon], 255)
total_roi_pixels = cv2.countNonZero(roi_mask)

# 2. Reset video to start from the beginning
cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

print("\n--- PHASE 2: PROCESSING ---")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    # Run YOLO inference
    results = model(frame, classes=vehicle_classes, verbose=False)
    
    # Create blank Vehicle Mask for this frame
    vehicle_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)

    # Filter detections and draw onto Vehicle Mask
    for box in results[0].boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        center_x = int((x1 + x2) / 2)
        center_y = int((y1 + y2) / 2)
        
        # Check if vehicle center is inside the ROI
        if cv2.pointPolygonTest(roi_polygon, (center_x, center_y), False) >= 0:
            # Draw filled white rectangle (prevents double counting overlaps)
            cv2.rectangle(vehicle_mask, (x1, y1), (x2, y2), 255, -1)

    # Clip Vehicle Mask to ROI Mask
    clipped_mask = cv2.bitwise_and(vehicle_mask, roi_mask)
    occupied_pixels = cv2.countNonZero(clipped_mask)

    # Calculate True Density Score
    if total_roi_pixels > 0:
        density_score = (occupied_pixels / total_roi_pixels) * 100
    else:
        density_score = 0

    # Visualize results
    annotated_frame = results[0].plot()
    cv2.polylines(annotated_frame, [roi_polygon], isClosed=True, color=(0, 255, 0), thickness=4)
    cv2.putText(annotated_frame, f"Density: {density_score:.2f}%", (100, 100), 
                cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 4)

    # Resize for display
    display_frame_p2 = cv2.resize(annotated_frame, (0, 0), fx=scale_factor, fy=scale_factor)
    cv2.imshow('Phase 2: IRIS Traffic Monitor', display_frame_p2)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Clean up
cap.release()
cv2.destroyAllWindows()
