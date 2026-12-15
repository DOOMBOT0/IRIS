import cv2 as cv
import numpy as np

cap = cv.VideoCapture('VID_20260828_181138.mp4')

if not cap.isOpened():
    print("Cannot open camera.")
    exit()

while True:
    ret,frame = cap.read()
    
    if not ret:
        print("Can't receive signal from input(stream end?). Exiting...")
        break
    
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    
    cv.imshow('frame', gray)
    if cv.waitKey(1) == ord('q'):
        break
    

cap.release()
cv.destroyAllWindows()
