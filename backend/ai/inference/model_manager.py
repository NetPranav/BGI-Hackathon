"""
Model Manager — Phase 2
Centralized model loader handling YOLO, Depth, SAM models.
Lazy initialization, GPU allocation, health status.
"""
import logging
import torch
logger = logging.getLogger(__name__)

class ModelManager:
    def __init__(self, settings):
        self._settings = settings
        self._device = f"cuda:{settings.ai_gpu_device}" if torch.cuda.is_available() else "cpu"
        self._models: dict[str, object] = {}
        self._status: dict[str, str] = {}
        logger.info("ModelManager initialized (device=%s, VRAM=%.1fGB)",
                     self._device,
                     torch.cuda.get_device_properties(0).total_memory / 1024**3
                     if torch.cuda.is_available() else 0)

    @property
    def device(self) -> str:
        return self._device

    def load_yolo(self):
        from backend.ai.detectors.yolo_engine import DetectionEngine
        engine = DetectionEngine(
            model_path=self._settings.yolo_model_path,
            confidence=self._settings.yolo_confidence,
            iou_threshold=self._settings.yolo_iou_threshold,
            max_detections=self._settings.yolo_max_detections,
            device=self._device,
        )
        engine.load()
        self._models["yolo"] = engine
        self._status["yolo"] = "loaded" if engine.is_loaded else "failed"
        return engine

    def load_depth(self):
        from backend.ai.depth.depth_engine import DepthEngine
        engine = DepthEngine(model_name=self._settings.depth_model, device=self._device)
        if self._settings.depth_enabled:
            engine.load()
        self._models["depth"] = engine
        self._status["depth"] = "loaded" if engine.is_loaded else "standby"
        return engine

    # ── Phase 4: Infrastructure Understanding Models ──────────────
    
    def load_grounding_dino(self):
        from backend.ai.infrastructure.grounding_dino.engine import GroundingDINOEngine
        engine = GroundingDINOEngine(
            model_name=self._settings.grounding_dino_model,
            prompts=self._settings.structure_prompts,
            device=self._device
        )
        if self._settings.enable_grounding_dino:
            engine.load()
        self._models["grounding_dino"] = engine
        self._status["grounding_dino"] = "loaded" if engine.is_loaded else "standby"
        return engine

    def load_sam2(self):
        from backend.ai.infrastructure.sam2.engine import SAM2Engine
        engine = SAM2Engine(
            model_name=self._settings.sam2_model,
            device=self._device
        )
        if self._settings.enable_sam2:
            engine.load()
        self._models["sam2"] = engine
        self._status["sam2"] = "loaded" if engine.is_loaded else "standby"
        return engine

    def load_clip(self):
        from backend.ai.infrastructure.clip_embeddings.engine import CLIPEngine
        engine = CLIPEngine(
            model_name=self._settings.clip_model,
            device=self._device
        )
        if self._settings.enable_clip_embeddings:
            engine.load()
        self._models["clip"] = engine
        self._status["clip"] = "loaded" if engine.is_loaded else "standby"
        return engine

    def get_model(self, name: str):
        return self._models.get(name)

    def get_health(self) -> dict:
        gpu_info = {}
        if torch.cuda.is_available():
            gpu_info = {
                "name": torch.cuda.get_device_name(0),
                "memory_allocated_mb": round(torch.cuda.memory_allocated(0) / 1024**2, 1),
                "memory_total_mb": round(torch.cuda.get_device_properties(0).total_memory / 1024**2, 1),
            }
        return {
            "device": self._device, "cuda_available": torch.cuda.is_available(),
            "gpu": gpu_info, "models": dict(self._status),
        }
