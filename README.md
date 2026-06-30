# SkyInspect AI — Drone Infrastructure Inspection Platform

Phase 1: Live AI Inspection Core

## Quick Start

### Backend

```bash
cd backend
pip install -r requirements.txt
# Place a test video as backend/test_video.mp4 (or set STREAM_SOURCE env var)
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 to access the dashboard.

## Architecture

```
Drone Camera → RTSP Stream → Backend Video Receiver → YOLOv8 Detection
→ Evidence Capture → SQLite Storage → WebSocket → React Dashboard
```

## Configuration

Set environment variables or create `backend/.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `STREAM_SOURCE` | `test_video.mp4` | RTSP URL or local video file |
| `YOLO_MODEL_PATH` | `models/yolov8m.pt` | Path to YOLO weights |
| `DETECTION_CONFIDENCE` | `0.45` | Minimum confidence threshold |
| `INFERENCE_INTERVAL` | `3` | Process every Nth frame |
| `DEVICE` | `0` | CUDA device (`0` for GPU, `cpu` for CPU) |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/telemetry` | Receive drone telemetry |
| GET | `/api/telemetry/latest` | Latest telemetry |
| GET | `/api/detections/recent` | Recent detections |
| GET | `/api/detections/counts` | Issue counts by type |
| GET | `/api/stream/status` | Stream & model status |
| WS | `/ws/video` | Live annotated video |
| WS | `/ws/telemetry` | Live telemetry |
| WS | `/ws/detections` | Live detection alerts |
