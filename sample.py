import cv2
from ultralytics import YOLO
import numpy as np

# 1. Load the pre-trained YOLOv8 model
model = YOLO('yolov8n.pt') 

# 2. Open the 4K video feed
video_path = '4K Road Traffic Video 10 Minutes of Heavy Traffic Noise in New B.mp4'
cap = cv2.VideoCapture(video_path)

# Get the original frame dimensions to create our masks
ret, first_frame = cap.read()
if not ret:
    print("Error: Could not read video.")
    exit()

frame_height, frame_width = first_frame.shape[:2]

# --- CRITICAL: REPLACE THESE WITH YOUR 4K COORDINATES FROM find_roi.py ---
roi_polygon = np.array([
    [944, 814],
    [1530, 782],
    [1918, 984],
    [880, 1074]
], dtype=np.int32)

# 3. Create the permanent ROI Mask (Do this ONCE outside the loop)
# Create a completely black image the same size as the video frame
roi_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)
# Fill the polygon area with solid white (255)
cv2.fillPoly(roi_mask, [roi_polygon], 255)
# Count the total white pixels in the ROI. This is our absolute denominator.
total_roi_pixels = cv2.countNonZero(roi_mask)
print(f"Total ROI Pixels: {total_roi_pixels}")

# Classes we care about (COCO dataset class IDs)
vehicle_classes = [2, 3, 5, 7] # Car, Motorcycle, Bus, Truck

# Reset video to start from the beginning
cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    # 4. Run YOLO inference (Filtering only for vehicles)
    results = model(frame, classes=vehicle_classes, verbose=False)
    
    # 5. Create a blank "Vehicle Mask" for THIS specific frame
    vehicle_mask = np.zeros((frame_height, frame_width), dtype=np.uint8)

    # 6. Filter detections and draw onto the Vehicle Mask
    for box in results[0].boxes:
        # Get bounding box coordinates
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        
        # Calculate the exact center point of the vehicle
        center_x = int((x1 + x2) / 2)
        center_y = int((y1 + y2) / 2)
        
        # Check if the center of the vehicle is inside our ROI polygon
        # pointPolygonTest returns >= 0 if inside or on the edge
        if cv2.pointPolygonTest(roi_polygon, (center_x, center_y), False) >= 0:
            # Draw a FILLED white rectangle on the vehicle mask
            # thickness=-1 means it fills the box, preventing double-counting overlaps
            cv2.rectangle(vehicle_mask, (x1, y1), (x2, y2), 255, -1)

    # 7. Clip the Vehicle Mask to the ROI Mask
    # This uses a bitwise AND. Any white pixels from the vehicles that fall 
    # OUTSIDE the ROI polygon are instantly turned black (ignored).
    clipped_mask = cv2.bitwise_and(vehicle_mask, roi_mask)
    
    # Count the remaining white pixels (the actual occupied space inside the lane)
    occupied_pixels = cv2.countNonZero(clipped_mask)

    # 8. Calculate the True Density Score
    # Because occupied_pixels is a strict subset of total_roi_pixels, 
    # it is mathematically impossible for this to exceed 100%.
    if total_roi_pixels > 0:
        density_score = (occupied_pixels / total_roi_pixels) * 100
    else:
        density_score = 0

    # 9. Visualize the results
    # Get the frame with YOLO bounding boxes drawn
    annotated_frame = results[0].plot()
    
    # Draw the ROI polygon on the visual frame (Thick green line)
    cv2.polylines(annotated_frame, [roi_polygon], isClosed=True, color=(0, 255, 0), thickness=4)
    
    # Display the density score on the screen (Large red text for 4K)
    cv2.putText(annotated_frame, f"Density: {density_score:.2f}%", (100, 100), 
                cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 4)

    # 10. Resize the frame for display so it fits on your monitor
    # Scale down to 50% (0.5) of the original 4K size
    display_frame = cv2.resize(annotated_frame, (0, 0), fx=0.5, fy=0.5)

    # Show the resized video feed
    cv2.imshow('IRIS Traffic Monitor (Pixel Masking)', display_frame)

    # Press 'q' to quit
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Clean up
cap.release()
cv2.destroyAllWindows()
