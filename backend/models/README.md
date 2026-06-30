# YOLO Model Weights

Place your YOLOv8 `.pt` weight files in this directory.

## Default

The system will attempt to load `yolov8m.pt` on startup.
If no custom model is present, it will auto-download the pretrained
YOLOv8-medium model from Ultralytics on first run.

## Custom Models

To use a fine-tuned model for infrastructure inspection classes
(crack, rust, leakage, pillar, pipe, helmet, no_helmet),
place your `best.pt` here and update `YOLO_MODEL_PATH` in `.env`
or `config.py`.
