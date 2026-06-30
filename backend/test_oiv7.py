from ultralytics import YOLO

model = YOLO("yolov8n-oiv7.pt")
classes = model.names

# Search for relevant classes
targets = ["pillar", "wall", "beam", "bridge", "concrete", "structure", "building", "person"]
found = {}
for k, v in classes.items():
    name = v.lower()
    for t in targets:
        if t in name:
            found[v] = k

print("Found relevant classes:", found)
