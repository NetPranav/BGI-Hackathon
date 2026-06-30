"""
Central configuration for the AI Infrastructure Intelligence Engine — Phase 1.
Loads from default.yaml with .env overrides via Pydantic.

Architecture: Backend receives data from Jetson/ROS.
Backend does NOT control drone movement.
"""

import os
from pathlib import Path

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings

# ── Path constants ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
DATA_DIR = BASE_DIR / "data"
MISSIONS_DIR = DATA_DIR / "missions"
RECORDINGS_DIR = DATA_DIR / "recordings"
LOGS_DIR = DATA_DIR / "logs"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
RECONSTRUCTIONS_DIR = DATA_DIR / "reconstructions"

# ── Load YAML defaults ─────────────────────────────────────────
_yaml_path = Path(__file__).parent / "default.yaml"
_yaml: dict = {}
if _yaml_path.exists():
    with open(_yaml_path, "r") as f:
        _yaml = yaml.safe_load(f) or {}

_network = _yaml.get("network", {})
_video = _yaml.get("video", {})
_recording = _yaml.get("recording", {})
_telemetry = _yaml.get("telemetry", {})
_inspection = _yaml.get("inspection", {})
_mission = _yaml.get("mission", {})
_database = _yaml.get("database", {})
_server = _yaml.get("server", {})
_logging = _yaml.get("logging", {})
_simulator = _yaml.get("simulator", {})


class Settings(BaseSettings):
    """Application settings — YAML defaults with env-var overrides."""

    # ── Network / Tailscale ─────────────────────────────────────
    tailscale_enabled: bool = _network.get("tailscale_enabled", True)
    jetson_tailscale_ip: str = _network.get("jetson_tailscale_ip", "100.x.x.x")

    # ── Video Stream ────────────────────────────────────────────
    video_source_type: str = _video.get("source_type", "RTSP")
    gstreamer_port: int = 5000
    rtsp_url: str = _video.get("rtsp_url", "rtsp://100.x.x.x:8554/live")
    video_file_source: str = str(BASE_DIR / _video.get("file_source", "bridge_video.mp4"))
    video_buffer_size: int = _video.get("buffer_size", 60)
    video_target_fps: int = _video.get("target_fps", 30)
    video_reconnect_base: float = _video.get("reconnect_base_seconds", 1.0)
    video_reconnect_max: float = _video.get("reconnect_max_seconds", 30.0)

    # ── Recording ───────────────────────────────────────────────
    recording_enabled: bool = _recording.get("enabled", True)
    recording_output_dir: str = str(DATA_DIR / _recording.get("output_dir", "recordings"))
    recording_video_codec: str = _recording.get("video_codec", "mp4v")
    recording_video_fps: float = _recording.get("video_fps", 10.0)
    recording_snapshot_interval: int = _recording.get("snapshot_interval", 5)

    # ── Telemetry ───────────────────────────────────────────────
    telemetry_ws_url: str = _telemetry.get("ws_url", "ws://100.x.x.x:8765")
    telemetry_stale_threshold: float = _telemetry.get("stale_threshold_seconds", 3.0)
    telemetry_timeout: float = _telemetry.get("timeout_seconds", 3.0)

    # ── Inspection ──────────────────────────────────────────────
    inspection_ws_url: str = _inspection.get("ws_url", "ws://100.x.x.x:8766")
    inspection_stale_threshold: float = _inspection.get("stale_threshold_seconds", 5.0)

    # ── Mission ─────────────────────────────────────────────────
    missions_dir: str = str(MISSIONS_DIR)
    mission_frame_interval: int = _mission.get("frame_interval", 3)
    mission_video_fps: float = _mission.get("video_fps", 10.0)
    mission_video_codec: str = _mission.get("video_codec", "avc1")

    # ── Database ────────────────────────────────────────────────
    database_url: str = (
        _database.get("url_override", "")
        or f"sqlite+aiosqlite:///{DATA_DIR / 'app.db'}"
    )

    # ── Server ──────────────────────────────────────────────────
    host: str = _server.get("host", "0.0.0.0")
    port: int = _server.get("port", 8000)
    cors_origins: list[str] = Field(
        default=_server.get("cors_origins", ["http://localhost:5173", "http://localhost:3000"])
    )

    # ── Logging ─────────────────────────────────────────────────
    log_level: str = _logging.get("level", "INFO")
    log_file_enabled: bool = _logging.get("file_logging", True)

    # ── Simulator ───────────────────────────────────────────────
    simulator_enabled: bool = _simulator.get("enabled", True)
    simulator_interval_ms: int = _simulator.get("interval_ms", 500)

    # ── AI Vision Engine (Phase 2) ─────────────────────────────
    ai_enabled: bool = _yaml.get("ai", {}).get("enabled", True)
    ai_gpu_device: int = _yaml.get("ai", {}).get("gpu_device", 0)

    # YOLO
    yolo_model_path: str = str(BASE_DIR / _yaml.get("ai", {}).get("yolo", {}).get("model_path", "crack.pt"))
    yolo_confidence: float = _yaml.get("ai", {}).get("yolo", {}).get("confidence", 0.35)
    yolo_iou_threshold: float = _yaml.get("ai", {}).get("yolo", {}).get("iou_threshold", 0.45)
    yolo_max_detections: int = _yaml.get("ai", {}).get("yolo", {}).get("max_detections", 50)

    # Tracking
    tracker_type: str = _yaml.get("ai", {}).get("tracking", {}).get("type", "iou")
    tracking_iou_threshold: float = _yaml.get("ai", {}).get("tracking", {}).get("iou_threshold", 0.3)
    tracking_max_lost: int = _yaml.get("ai", {}).get("tracking", {}).get("max_lost", 30)
    tracking_min_hits: int = _yaml.get("ai", {}).get("tracking", {}).get("min_hits", 3)

    # Segmentation
    segmentation_enabled: bool = _yaml.get("ai", {}).get("segmentation", {}).get("enabled", True)
    segmentation_method: str = _yaml.get("ai", {}).get("segmentation", {}).get("method", "contour")

    # Depth
    depth_enabled: bool = _yaml.get("ai", {}).get("depth", {}).get("enabled", False)
    depth_model: str = _yaml.get("ai", {}).get("depth", {}).get("model", "depth_anything_v2_vits")

    # VLM
    vlm_enabled: bool = _yaml.get("ai", {}).get("vlm", {}).get("enabled", True)
    vlm_provider: str = _yaml.get("ai", {}).get("vlm", {}).get("provider", "template")
    vlm_model: str = _yaml.get("ai", {}).get("vlm", {}).get("model", "qwen2-vl")
    vlm_api_url: str = _yaml.get("ai", {}).get("vlm", {}).get("api_url", "")

    # Snapshots
    snapshots_enabled: bool = _yaml.get("ai", {}).get("snapshots", {}).get("enabled", True)
    snapshot_confidence_threshold: float = _yaml.get("ai", {}).get("snapshots", {}).get("confidence_threshold", 0.65)
    snapshot_cooldown: int = _yaml.get("ai", {}).get("snapshots", {}).get("cooldown_seconds", 10)

    # Alerts
    alerts_enabled: bool = _yaml.get("ai", {}).get("alerts", {}).get("enabled", True)
    alert_cooldown: int = _yaml.get("ai", {}).get("alerts", {}).get("cooldown_seconds", 30)

    # Overlay
    overlay_boxes: bool = _yaml.get("ai", {}).get("overlay", {}).get("enable_boxes", True)
    overlay_labels: bool = _yaml.get("ai", {}).get("overlay", {}).get("enable_labels", True)
    overlay_tracking_ids: bool = _yaml.get("ai", {}).get("overlay", {}).get("enable_tracking_ids", True)
    overlay_masks: bool = _yaml.get("ai", {}).get("overlay", {}).get("enable_masks", True)

    # Performance
    max_inference_fps: int = _yaml.get("ai", {}).get("performance", {}).get("max_inference_fps", 15)
    inference_queue_size: int = _yaml.get("ai", {}).get("performance", {}).get("inference_queue_size", 4)

    # ── Infrastructure Understanding (Phase 4 - DINO/SAM) ──────────
    enable_grounding_dino: bool = Field(default=True)
    grounding_dino_model: str = Field(default="groundingdino_swint_ogc")
    grounding_dino_interval: int = Field(default=3)
    
    enable_sam2: bool = Field(default=True)
    sam2_model: str = Field(default="sam2_hiera_large.pt")
    
    enable_clip_embeddings: bool = Field(default=True)
    clip_model: str = Field(default="ViT-B-32")
    
    structure_tracking_method: str = Field(default="bytetrack")
    mask_tracking_enabled: bool = Field(default=True)
    
    structure_prompts: str = Field(default="pillar. wall. beam. pipe.")
    defect_prompts: str = Field(default="crack. damage. corrosion. rust. leakage.")
    structure_detection_fps: int = Field(default=3)

    # ── Phase 6: Production-Grade Tracking & Inference ─────────────
    mask_smoothing_enabled: bool = Field(default=True)
    smoothing_factor: float = Field(default=0.7)
    tracking_fps: int = Field(default=30)
    
    enable_tiled_inference: bool = Field(default=True)
    tile_size: int = Field(default=640)
    tile_overlap: float = Field(default=0.2)
    defect_confidence_confirmation: int = Field(default=10)

    # Reconstruction / Digital Twin Engine (Phase 4)
    data_dir: str = Field(default=str(DATA_DIR))
    reconstructions_dir: str = Field(default=str(RECONSTRUCTIONS_DIR))
    colmap_bin: str = Field(default=str(BASE_DIR.parent / "reconstruction_tools" / "colmap" / "bin" / "colmap.exe"))
    openmvs_bin_dir: str = Field(default=str(BASE_DIR.parent / "reconstruction_tools" / "openmvs" / "bin"))
    gaussian_repo_dir: str = Field(default=str(BASE_DIR.parent / "reconstruction_tools" / "gaussian-splatting"))
    gaussian_python: str = Field(default="")
    gaussian_iterations: int = Field(default=7000)
    reconstruction_max_retries: int = Field(default=1)
    reconstruction_command_timeout: int = Field(default=7200)
    reconstruction_frame_width: int = Field(default=1280)
    reconstruction_min_frames: int = Field(default=20)
    reconstruction_use_openmvs: bool = Field(default=True)
    reconstruction_use_gaussian: bool = Field(default=False)

    @property
    def stream_source(self) -> str:
        """Resolve actual video source based on source type."""
        source_type = self.video_source_type.upper()
        if source_type == "RTSP":
            return self.rtsp_url
        elif source_type == "GSTREAMER":
            return f"gstreamer:{self.gstreamer_port}"
        return self.video_file_source

    class Config:
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()

# ── Ensure directories exist ────────────────────────────────────
for d in [DATA_DIR, MISSIONS_DIR, RECORDINGS_DIR, LOGS_DIR, SNAPSHOTS_DIR, RECONSTRUCTIONS_DIR]:
    os.makedirs(d, exist_ok=True)
