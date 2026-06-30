import cv2
import numpy as np

def test_infra_detector():
    cap = cv2.VideoCapture("backend/bridge_video.mp4")
    ret, frame = cap.read()
    if not ret:
        print("Failed to read video")
        return
        
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    lower = np.array([0, 0, 40])
    upper = np.array([180, 50, 255])
    mask = cv2.inRange(hsv, lower, upper)
    
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    h, w = frame.shape[:2]
    dets = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < 20000:
            continue
        bx, by, bw, bh = cv2.boundingRect(c)
        aspect = bw/bh
        cls = None
        if aspect < 0.8 and bh > h*0.3:
            cls = "pillar"
        elif aspect > 3.0 and bw > w*0.4:
            cls = "beam"
        elif area > w*h*0.2:
            cls = "wall"
            
        if cls:
            dets.append((cls, area, aspect))
            
    print(f"Found {len(dets)} infra objects:", dets)
    
test_infra_detector()
