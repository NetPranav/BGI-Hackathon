"""
AI Infrastructure Intelligence Engine — Phase 1
=================================================
Core Communication & Streaming Foundation.

ARCHITECTURAL RULE:
    The backend does NOT control drone navigation.
    The backend RECEIVES data from Jetson/ROS.
    The backend is the high-level AI intelligence and reconstruction engine.

Phase 1 Focus:
    - Stable video streaming reception
    - Synchronized telemetry reception
    - Inspection state reception
    - Mission recording
    - Unified world model
    - System health monitoring
    - Development simulator
"""

import asyncio
import logging
import math
import random
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import routes_inspection, routes_mission
from backend.api import (
    routes_system, routes_stream, routes_vision, 
    routes_telemetry, routes_reconstruction, routes_global_twin,
    routes_playback, routes_projects
)
from backend.communication.connection_manager import JetsonConnectionManager
from backend.communication.health_monitor import HealthMonitor
from backend.config.settings import settings
from backend.database.session import init_db
from backend.frontend_bridge.scene_state import SceneStateEngine
from backend.inspection.service import InspectionService
from backend.mission.recorder import MissionRecorder
from backend.streaming.frame_buffer import FrameBuffer
from backend.streaming.receiver import StreamReceiver
from backend.telemetry.service import TelemetryService
from backend.utils.logging_config import setup_logging
from backend.websocket.manager import WSChannel, ws_manager
from backend.world_model.core import WorldModel

# ── Phase 2 AI Engine Imports ───────────────────────────────────
from backend.ai.alerts.alert_engine import AlertEngine
from backend.ai.depth.depth_engine import DepthEngine
from backend.ai.fusion.fusion_engine import FusionEngine
from backend.ai.inference.model_manager import ModelManager
from backend.ai.inference.pipeline import InferencePipeline
from backend.ai.issue_registry.registry import IssueRegistry
from backend.ai.overlays.overlay_generator import OverlayGenerator
from backend.ai.segmentation.mask_engine import MaskEngine
from backend.ai.snapshots.snapshot_engine import SnapshotEngine
from backend.ai.tracking.tracker import IssueTracker
from backend.ai.vlm.scene_narrator import SceneNarrator

# ── Phase 4: Reconstruction Engine Imports ──────────────────────
from backend.reconstruction.scheduler import GPUScheduler, ReconstructionScheduler
from backend.digital_twin.registry import DigitalTwinRegistry

# ── Phase 5: Global Twin Imports ────────────────────────────────
from backend.global_twin.alignment.engine import GlobalAlignmentEngine
from backend.global_twin.scene_graph.manager import SceneGraphManager
from backend.global_twin.gaussian_merge.renderer import GaussianMergeManager
from backend.global_twin.issue_projection.projector import IssueProjector

# ── Logging ─────────────────────────────────────────────────────
setup_logging(level=settings.log_level, file_logging=settings.log_file_enabled)
logger = logging.getLogger("backend.main")

# ── Shared Systems ──────────────────────────────────────────────
world_model = WorldModel()
frame_buffer = FrameBuffer(maxlen=settings.video_buffer_size)

# Services that depend on world model
telemetry_service = TelemetryService(world_model)
inspection_service = InspectionService(world_model)
connection_manager = JetsonConnectionManager(world_model, timeout=10.0)
health_monitor = HealthMonitor(
    world_model,
    stream_threshold=5.0,
    telemetry_threshold=settings.telemetry_stale_threshold,
    connection_timeout=10.0,
)
mission_recorder = MissionRecorder(world_model)
scene_engine = SceneStateEngine(world_model)

stream_receiver: StreamReceiver | None = None
reconstruction_scheduler = None
twin_registry = None
global_alignment_engine = None
scene_graph_manager = None
gaussian_merge_manager = None
issue_projector = None

# ── Phase 2: AI Engine Components ───────────────────────────────
model_manager = ModelManager(settings)
issue_tracker = IssueTracker(
    iou_threshold=settings.tracking_iou_threshold,
    max_lost=settings.tracking_max_lost,
    min_hits=settings.tracking_min_hits,
)
mask_engine = MaskEngine(method=settings.segmentation_method)
depth_engine = DepthEngine(model_name=settings.depth_model, device=model_manager.device)
scene_narrator = SceneNarrator(provider=settings.vlm_provider, api_url=settings.vlm_api_url)
fusion_engine = FusionEngine()
overlay_generator = OverlayGenerator(
    enable_boxes=settings.overlay_boxes,
    enable_labels=settings.overlay_labels,
    enable_tracking_ids=settings.overlay_tracking_ids,
    enable_masks=settings.overlay_masks,
)
issue_registry = IssueRegistry()
alert_engine = AlertEngine(
    cooldown=settings.alert_cooldown,
    confidence_threshold=settings.snapshot_confidence_threshold,
)
import os
snapshot_engine = SnapshotEngine(
    base_dir=os.path.join("data", "missions"),
    confidence_threshold=settings.snapshot_confidence_threshold,
    cooldown=settings.snapshot_cooldown,
)

inference_pipeline = InferencePipeline(
    frame_buffer=frame_buffer,
    world_model=world_model,
    model_manager=model_manager,
    tracker=issue_tracker,
    mask_engine=mask_engine,
    depth_engine=depth_engine,
    narrator=scene_narrator,
    fusion_engine=fusion_engine,
    overlay_generator=overlay_generator,
    issue_registry=issue_registry,
    alert_engine=alert_engine,
    snapshot_engine=snapshot_engine,
    ws_manager=ws_manager,
    settings=settings,
)

# ── Jetson Simulator (development mode) ────────────────────────

_SIM_STRUCTURES = ["pillar_001", "pillar_002", "wall_001", "beam_001", "pipe_001"]
_SIM_MODES = ["rotation_scan", "detail_scan", "in_progress"]


async def _jetson_simulator():
    """
    Generates realistic simulated telemetry, inspection states,
    and structure updates. Active when settings.simulator_enabled is True.
    """
    logger.info("Jetson simulator started (interval=%dms)", settings.simulator_interval_ms)
    interval = settings.simulator_interval_ms / 1000.0

    # Simulated state
    battery = 87.0
    lat, lon = 19.0760, 72.8777  # Mumbai
    altitude = 15.0
    yaw = 0.0
    speed_x, speed_y = 1.2, 0.3

    # Inspection simulation
    current_target_idx = 0
    inspection_timer = 0
    inspection_active = False

    while True:
        try:
            # ── Telemetry simulation ────────────────────────────
            battery = max(0, battery - random.uniform(0.001, 0.005))
            lat += random.uniform(-0.00001, 0.00001)
            lon += random.uniform(-0.00001, 0.00001)
            altitude += random.uniform(-0.1, 0.1)
            altitude = max(2, min(50, altitude))
            speed_x = max(-3, min(3, speed_x + random.uniform(-0.1, 0.1)))
            speed_y = max(-3, min(3, speed_y + random.uniform(-0.1, 0.1)))
            yaw = (yaw + random.uniform(-2, 2)) % 360

            telemetry_service.update({
                "battery": round(battery, 1),
                "altitude": round(altitude, 1),
                "velocity": [round(speed_x, 2), round(speed_y, 2), 0.0],
                "yaw": round(yaw, 1),
                "gps": {"lat": round(lat, 7), "lon": round(lon, 7)},
                "flight_mode": "GUIDED",
                "optical_flow_active": True,
            })
            connection_manager.heartbeat()

            # Broadcast telemetry
            telem_data = telemetry_service.get_latest()
            if telem_data:
                await ws_manager.broadcast_json(WSChannel.TELEMETRY, telem_data)

            # ── Inspection simulation (telemetry only) ──────────────
            # NOTE: Structure registration disabled — structures are now
            # tracked by the real AI vision pipeline, not the simulator.
            inspection_timer += 1

            await asyncio.sleep(interval)

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Simulator error: %s", exc)
            await asyncio.sleep(interval)

    logger.info("Jetson simulator stopped.")


# ── Telemetry Batch Writer (background) ────────────────────────

async def _telemetry_batch_writer():
    """Periodically flushes buffered telemetry to the database."""
    from backend.database.session import SessionLocal
    from backend.database import crud
    
    logger.info("Telemetry batch writer started.")
    while True:
        try:
            buffer = telemetry_service.pop_buffer()
            if buffer:
                async with SessionLocal() as db:
                    await crud.create_telemetry_batch(db, buffer)
            await asyncio.sleep(1.5)  # flush every 1.5 seconds
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Telemetry batch writer error: %s", exc)
            await asyncio.sleep(1.5)


# ── Mission Frame Recorder (background) ────────────────────────

async def _mission_frame_recorder():
    """Records frames to active mission from the frame buffer."""
    logger.info("Mission frame recorder started.")
    while True:
        try:
            if mission_recorder.is_recording:
                packet = frame_buffer.get_latest()
                if packet is not None:
                    # Copy the frame so we don't modify the raw buffer frame
                    frame_copy = packet.frame.copy()
                    
                    # Fetch current AI detections from the world model
                    ai_state = world_model.get_ai_state()
                    import cv2
                    
                    # Bake the bounding boxes and labels directly into the frame
                    for det in ai_state.get("detections", []):
                        bbox = det.get("bbox", [0, 0, 0, 0])
                        if len(bbox) == 4:
                            x1, y1, x2, y2 = map(int, bbox)
                            color_list = det.get("color", [0, 255, 255])
                            color = tuple(map(int, color_list))
                            
                            # Draw Rectangle
                            cv2.rectangle(frame_copy, (x1, y1), (x2, y2), color, 2)
                            
                            # Draw Label
                            label = f"{det.get('class_name', 'object')} {int(det.get('confidence', 0)*100)}%"
                            cv2.putText(frame_copy, label, (x1, max(10, y1 - 5)),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

                    mission_recorder.record_frame(
                        frame=frame_copy,
                        frame_number=packet.frame_id,
                        telemetry=packet.telemetry_snapshot,
                    )
            await asyncio.sleep(0.1)  # 10 FPS recording rate
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Mission recorder error: %s", exc)
            await asyncio.sleep(0.5)


# ── Lifespan ────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global stream_receiver, reconstruction_scheduler, twin_registry
    global global_alignment_engine, scene_graph_manager, gaussian_merge_manager, issue_projector

    logger.info("=" * 64)
    logger.info("  SkyInspect AI — Phase 1: Communication Foundation")
    logger.info("  AI Infrastructure Intelligence Engine")
    logger.info("  Backend RECEIVES from Jetson — does NOT control drone")
    logger.info("=" * 64)

    # 1. Database
    await init_db()
    logger.info("✓ Database initialized")

    # 2. World Model
    logger.info("✓ World Model active — central intelligence memory")

    # 3. Stream receiver
    stream_receiver = StreamReceiver(frame_buffer, world_model)
    stream_receiver.start()
    logger.info("✓ Stream receiver started")

    # 4. Inject dependencies into routes
    routes_telemetry.set_telemetry_deps(telemetry_service, connection_manager)
    routes_inspection.set_inspection_deps(inspection_service, world_model)
    routes_mission.set_mission_recorder(mission_recorder)
    routes_mission.set_issue_registry(issue_registry)
    routes_mission.set_issue_tracker(issue_tracker)
    routes_mission.set_world_model(world_model)
    routes_stream.set_stream_components(stream_receiver, frame_buffer, world_model)
    routes_system.set_system_deps(world_model, scene_engine)
    routes_vision.set_vision_deps(world_model, inference_pipeline)
    
    twin_registry = DigitalTwinRegistry(storage_dir=os.path.join(settings.data_dir, "twins_registry"))
    twin_registry.load_registry()
    
    gpu_scheduler = GPUScheduler()
    reconstruction_scheduler = ReconstructionScheduler(
        world_model=world_model,
        registry=twin_registry,
        gpu_scheduler=gpu_scheduler,
        settings=settings,
        ws_manager=ws_manager,
    )
    
    global_alignment_engine = GlobalAlignmentEngine()
    scene_graph_manager = SceneGraphManager()
    gaussian_merge_manager = GaussianMergeManager()
    issue_projector = IssueProjector()

    # Phase 9: Clip Recorder for masked 3D reconstruction
    from backend.reconstruction.clip_recorder import ClipRecorder
    clip_recorder = ClipRecorder(
        frame_buffer=frame_buffer,
        gsam_adapter=inference_pipeline._gsam_adapter,
        world_model=world_model,
    )

    # Wire up dependencies for Phase 4 routes
    routes_reconstruction.init_routes(world_model, reconstruction_scheduler, twin_registry, recorder=clip_recorder)
    
    # Wire up dependencies for Phase 5 routes
    routes_global_twin.init_routes(world_model, scene_graph_manager, gaussian_merge_manager, issue_projector)
    
    # Wire up dependencies for Phase 10 Project Dashboard
    routes_projects.init_routes(reconstruction_scheduler)
    
    # Wire up dependencies for Phase 7 Playback
    routes_playback.init_playback(world_model, inference_pipeline)
    
    logger.info("✓ API routes configured")

    # 5. Background tasks
    tasks = []

    # Health monitor
    await health_monitor.start()
    logger.info("✓ Health monitor started")

    # Mission frame recorder
    mission_task = asyncio.create_task(_mission_frame_recorder())
    tasks.append(mission_task)
    logger.info("✓ Mission frame recorder started")

    # Telemetry batch writer
    telemetry_writer_task = asyncio.create_task(_telemetry_batch_writer())
    tasks.append(telemetry_writer_task)
    logger.info("✓ Telemetry batch writer started")

    # Jetson simulator (if enabled)
    if settings.simulator_enabled:
        sim_task = asyncio.create_task(_jetson_simulator())
        tasks.append(sim_task)
        logger.info("✓ Jetson simulator started (generating fake data)")
    else:
        logger.info("○ Simulator disabled — awaiting real Jetson connection")

    # Phase 2: Inference Pipeline
    if settings.ai_enabled:
        from backend.ai.evaluation.eval_queue import eval_queue
        eval_queue.start()
        logger.info("✓ NVIDIA NIM Evaluation Queue started")

        # Load AI models into GPU memory
        logger.info("Loading AI models to GPU...")
        await asyncio.get_event_loop().run_in_executor(None, model_manager.load_yolo)
        await asyncio.get_event_loop().run_in_executor(None, model_manager.load_grounding_dino)
        await asyncio.get_event_loop().run_in_executor(None, model_manager.load_sam2)
        await asyncio.get_event_loop().run_in_executor(None, model_manager.load_clip)
        if settings.depth_enabled:
            await asyncio.get_event_loop().run_in_executor(None, model_manager.load_depth)

        ai_task = asyncio.create_task(inference_pipeline.start())
        tasks.append(ai_task)
        logger.info("✓ Phase 2 AI Inference Pipeline started")
    else:
        logger.info("○ AI Vision Engine disabled in config")

    # Phase 4: Reconstruction Pipeline
    recon_task = asyncio.create_task(reconstruction_scheduler.start())
    tasks.append(recon_task)
    logger.info("✓ Phase 4 Reconstruction Scheduler started")

    logger.info("=" * 64)
    logger.info("  Backend ready — http://%s:%s", settings.host, settings.port)
    logger.info("  World Model: active | Simulator: %s",
                "on" if settings.simulator_enabled else "off")
    logger.info("  Tailscale: %s | Source: %s",
                "enabled" if settings.tailscale_enabled else "disabled",
                settings.video_source_type)
    logger.info("=" * 64)

    yield

    # ── Shutdown ────────────────────────────────────────────────
    logger.info("Shutting down…")
    inference_pipeline.stop()
    if settings.ai_enabled:
        from backend.ai.evaluation.eval_queue import eval_queue
        eval_queue.stop()
    reconstruction_scheduler.stop()
    for task in tasks:
        task.cancel()
    await health_monitor.stop()
    if stream_receiver:
        stream_receiver.stop()
    logger.info("Backend stopped.")


# ── App ─────────────────────────────────────────────────────────

app = FastAPI(
    title="SkyInspect AI — Phase 2 Live AI Engine",
    description="Multimodal AI Infrastructure Intelligence Engine",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(routes_telemetry.router)
app.include_router(routes_stream.router)
app.include_router(routes_inspection.router)
app.include_router(routes_mission.router)
app.include_router(routes_system.router)
app.include_router(routes_vision.router, tags=["vision"])
app.include_router(routes_telemetry.router, prefix="/api/telemetry", tags=["telemetry"])
app.include_router(routes_reconstruction.router, prefix="/api/reconstruction", tags=["reconstruction"])
app.include_router(routes_global_twin.router, prefix="/api/global-twin", tags=["global_twin"])
app.include_router(routes_playback.router, prefix="/api/playback", tags=["playback"])
app.include_router(routes_projects.router, prefix="/api/projects", tags=["projects"])

# Serve reconstruction assets (PLY, OBJ files)
from starlette.staticfiles import StaticFiles
_data_dir = Path(settings.data_dir)
_data_dir.mkdir(parents=True, exist_ok=True)
(_data_dir / "clips").mkdir(parents=True, exist_ok=True)
(_data_dir / "reconstructions").mkdir(parents=True, exist_ok=True)
(_data_dir / "projects").mkdir(parents=True, exist_ok=True)
app.mount("/data", StaticFiles(directory=str(_data_dir)), name="reconstruction_data")


@app.get("/")
async def root():
    return {
        "service": "SkyInspect AI",
        "phase": 2,
        "role": "Multimodal AI Infrastructure Intelligence Engine",
        "status": "running",
        "stream": stream_receiver.status if stream_receiver else "not_started",
        "connection": world_model.get_connection(),
        "health": world_model.get_health(),
        "mission": world_model.get_mission(),
        "inspection": world_model.get_inspection(),
        "structures_count": len(world_model.get_structures()),
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
