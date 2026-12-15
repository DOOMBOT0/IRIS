import cv2
import numpy as np

# 1. Load your video
video_path = '4K Road Traffic Video 10 Minutes of Heavy Traffic Noise in New B.mp4'
cap = cv2.VideoCapture(video_path)

ret, frame = cap.read()
if not ret:
    print("Error: Could not read video frame.")
    exit()

# 2. Define a scale factor (0.5 = 50% of original 4K size, fits nicely on most screens)
scale_factor = 0.5

# Create a resized version FOR DISPLAY ONLY
display_frame = cv2.resize(frame, (0, 0), fx=scale_factor, fy=scale_factor)

# This list will store the TRUE 4K coordinates
clicked_points_original = []

# 3. Define the Mouse Callback Function
def click_event(event, x, y, flags, param):
    global clicked_points_original, display_frame
    
    if event == cv2.EVENT_LBUTTONDOWN:
        # CRITICAL FIX: Scale the clicked coordinates BACK UP to the original 4K resolution
        true_x = int(x / scale_factor)
        true_y = int(y / scale_factor)
        
        clicked_points_original.append((true_x, true_y))
        print(f"Clicked at (True 4K Coordinates): [{true_x}, {true_y}]")
        
        # Draw the red circle on the DISPLAY frame using the scaled (x, y) so it looks visually correct
        cv2.circle(display_frame, (x, y), 5, (0, 0, 255), -1)
        
        # Draw green lines connecting the points
        if len(clicked_points_original) >= 2:
            last_true = clicked_points_original[-2]
            last_scaled_x = int(last_true[0] * scale_factor)
            last_scaled_y = int(last_true[1] * scale_factor)
            cv2.line(display_frame, (last_scaled_x, last_scaled_y), (x, y), (0, 255, 0), 2)
            
        # Refresh the display
        cv2.imshow('Click 4 corners, then press P to print, Q to quit', display_frame)

# 4. Attach the callback
window_name = 'Click 4 corners, then press P to print, Q to quit'
cv2.namedWindow(window_name, cv2.WINDOW_NORMAL) # Allows manual resizing if needed
cv2.setMouseCallback(window_name, click_event)

print("\n--- INSTRUCTIONS ---")
print("1. Click the 4 corners of the traffic lane you want to monitor (in order).")
print("2. Press 'P' to print the final polygon array to the terminal.")
print("3. Press 'C' to clear your clicks and start over.")
print("4. Press 'Q' to quit.\n")

# 5. Main loop
while True:
    cv2.imshow(window_name, display_frame)
    key = cv2.waitKey(1) & 0xFF
    
    if key == ord('q'): # Quit
        break
    elif key == ord('p'): # Print the coordinates
        if len(clicked_points_original) >= 3:
            # Format the points exactly as needed for your main IRIS script
            polygon_str = "roi_polygon = np.array([\n    [" + "],\n    [".join([f"{x}, {y}" for x, y in clicked_points_original]) + "]\n], dtype=np.int32)"
            print("\n--- COPY THIS INTO YOUR MAIN SCRIPT ---")
            print(polygon_str)
            print("-----------------------------------------\n")
        else:
            print("Please click at least 3 points to form a polygon.")
    elif key == ord('c'): # Clear points
        clicked_points_original = []
        # Reload the frame to clear the drawn circles/lines
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, frame = cap.read()
        display_frame = cv2.resize(frame, (0, 0), fx=scale_factor, fy=scale_factor)
        print("Points cleared. Start clicking again.")

cap.release()
cv2.destroyAllWindows()
