"""
Inference Pipeline — Phase 8 (Grounded-SAM-2 Migration)
=======================================================
Master orchestrator: continuously pops frames, runs the full AI stack,
updates WorldModel, and broadcasts via WebSocket.
"""
import asyncio
import logging
import time
logger = logging.getLogger(__name__)

class InferencePipeline:
    def __init__(self, frame_buffer, world_model, model_manager,
                 tracker, mask_engine, depth_engine, narrator,
                 fusion_engine, overlay_generator, issue_registry,
                 alert_engine, snapshot_engine, ws_manager, settings):
        self._buffer = frame_buffer
        self._world = world_model
        self._models = model_manager
        self._tracker = tracker
        self._mask = mask_engine
        self._depth = depth_engine
        self._narrator = narrator
        self._fusion = fusion_engine
        self._overlay = overlay_generator
        self._registry = issue_registry
        self._alerts = alert_engine
        self._snapshots = snapshot_engine
        self._ws = ws_manager
        self._settings = settings
        self._running = False
        self._last_frame_id = -1
        self._inference_count = 0
        
        # Load the real Grounded SAM 2 Adapter
        from backend.app.infrastructure.grounded_sam_adapter.adapter import GroundedSAMAdapter
        self._gsam_adapter = GroundedSAMAdapter(device="cuda")
        
        # We don't block the startup; models will load asynchronously or on first use,
        # but calling initialize here gets them into memory.
        self._gsam_adapter.initialize_models()

        from backend.ai.detectors.confirmation.engine import DetectionConfirmationEngine
        self._confirmation = DetectionConfirmationEngine(
            confirmation_threshold=getattr(settings, "tracking_min_hits", 3)
        )
        
        from backend.ai.infrastructure.structure_tracking.engine import StructureTrackingEngine
        self._infra_tracker = StructureTrackingEngine(
            method=getattr(settings, "structure_tracking_method", "bytetrack"),
            smoothing=getattr(settings, "smoothing_factor", 0.7)
        )

    async def start(self):
        """Start the inference loop."""
        self._running = True
        interval = 1.0 / self._settings.max_inference_fps

        logger.info("InferencePipeline started (max_fps=%d, device=%s)",
                     self._settings.max_inference_fps, self._models.device)

        while self._running:
            try:
                t0 = time.time()

                # 1. Get latest frame
                packet = self._buffer.get_for_inference()
                if packet is None or packet.frame_id == self._last_frame_id:
                    await asyncio.sleep(0.05)
                    continue
                
                frame = packet.frame
                frame_id = packet.frame_id
                telemetry = packet.telemetry_snapshot

                # Log frame dimensions once at startup for resolution debugging
                if self._inference_count == 0:
                    logger.info(
                        "First inference frame: shape=%s, dtype=%s",
                        frame.shape, frame.dtype,
                    )

                # Detect video restart / new mission (frame ID reset)
                if self._last_frame_id != -1 and frame_id < self._last_frame_id:
                    logger.warning(f"Video restart detected (Frame {self._last_frame_id} -> {frame_id})! Clearing AI memory...")
                    self._confirmation.reset()
                    self._infra_tracker.reset()
                    if hasattr(self._registry, "reset"):
                        self._registry.reset()
                    self._world.clear_ai_state()

                self._last_frame_id = frame_id

                # 1. Run YOLO (Crack Detection Model) for Fast Defect Detection
                defect_detections = []
                yolo_engine = self._models.get_model("yolo")
                if yolo_engine and getattr(yolo_engine, "is_loaded", False):
                    # The crack model returns bounding boxes for defects
                    defect_detections = await asyncio.get_event_loop().run_in_executor(
                        None, yolo_engine.detect, frame
                    )
                    
                    # Ensure the type is set to defect
                    for d in defect_detections:
                        d["type"] = "defect"
                        # Sometimes YOLO crack models output 'crack' as class 0, ensure it's named properly
                        if d.get("class_name") in ["0", "1", "2"]:
                            d["class_name"] = "crack"

                # 2. Run Grounded SAM 2 for Infrastructure Context ONLY
                infra_detections = []
                structure_prompt = self._settings.structure_prompts.lower()
                
                run_dino_this_frame = (self._inference_count % getattr(self._settings, "grounding_dino_interval", 3) == 0)

                if run_dino_this_frame and self._gsam_adapter.is_loaded and structure_prompt:
                    # Use stricter thresholds to avoid massive false positive "pillars" on walls
                    infra_detections = await asyncio.get_event_loop().run_in_executor(
                        None, self._gsam_adapter.detect_and_segment, frame, structure_prompt, 0.45, 0.35
                    )
                    
                    for d in infra_detections:
                        d["type"] = "infrastructure"

                # Track Infrastructure to stabilize Grounded SAM-2 detections
                self._infra_tracker.update_with_detections(infra_detections)
                ui_tracked_structures = self._infra_tracker.predict_next_frame()

                # Track Defects across frames
                raw_tracked_defects = self._tracker.update(defect_detections)
                tracked_defects = self._confirmation.process_detections(frame_id, raw_tracked_defects)
                self._registry.update(tracked_defects)

                # ── SPATIAL ASSOCIATION ALGORITHM ──
                for defect in tracked_defects:
                    best_overlap = 0.0
                    best_structure = None
                    dx1, dy1, dx2, dy2 = defect.get("bbox", [0, 0, 0, 0])
                    defect_area = max(0, dx2 - dx1) * max(0, dy2 - dy1)
                    
                    if defect_area > 0:
                        for struct in ui_tracked_structures:
                            sx1, sy1, sx2, sy2 = struct.get("bbox", [0, 0, 0, 0])
                            
                            # Calculate Intersection Over Area (IoA)
                            ix1 = max(dx1, sx1)
                            iy1 = max(dy1, sy1)
                            ix2 = min(dx2, sx2)
                            iy2 = min(dy2, sy2)
                            
                            if ix2 > ix1 and iy2 > iy1:
                                inter_area = (ix2 - ix1) * (iy2 - iy1)
                                overlap = inter_area / defect_area
                                
                                # If defect is > 30% inside the structure bounding box
                                if overlap > 0.3 and overlap > best_overlap:
                                    best_overlap = overlap
                                    best_structure = struct.get("class_name", "unknown")
                    
                    if best_structure:
                        defect["parent_structure"] = best_structure

                all_ui_detections = ui_tracked_structures + tracked_defects

                scene_summary = ""
                if self._settings.vlm_enabled:
                    scene_summary = self._narrator.narrate(tracked_defects, telemetry)

                new_alerts = self._alerts.process(tracked_defects)

                if self._settings.snapshots_enabled:
                    mission = self._world.get_mission()
                    mid = mission.get("mission_id")
                    await asyncio.get_event_loop().run_in_executor(
                        None, self._snapshots.process, frame, tracked_defects, telemetry, mid
                    )

                # FUSION — merge everything for the UI
                fused = self._fusion.fuse(
                    frame_id=frame_id, detections=all_ui_detections, tracked=tracked_defects,
                    masks=[], depth=[], scene_summary=scene_summary,
                    telemetry=telemetry, alerts=new_alerts,
                )

                # UPDATE WORLD MODEL
                self._world.update_ai_state(
                    detections=self._strip_runtime_masks(all_ui_detections),
                    tracked_issues=tracked_defects,
                    scene_summary=scene_summary, alerts=new_alerts,
                )

                for s in ui_tracked_structures:
                    self._world.update_structure(s.get("structure_id", ""), {
                        "type": s["class_name"],
                        "confidence": round(s.get("tracking_confidence", s.get("confidence", 1.0)), 2),
                    })
                    
                for t in tracked_defects:
                    if t.get("confirmed"):
                        iid = t.get("issue_id", t.get("detection_id", ""))
                        self._world.update_structure(iid, {
                            "type": t.get("class_name", "defect"),
                            "confidence": round(t.get("confidence", 0), 2),
                        })

                # Save all tracked detections to detections.jsonl for ProjectBuilder
                mission = self._world.get_mission()
                mid = mission.get("mission_id")
                if mid and tracked_defects:
                    import os, json
                    dets_file = os.path.join(self._settings.data_dir, "missions", mid, "detections.jsonl")
                    try:
                        with open(dets_file, "a") as f:
                            for det in tracked_defects:
                                row = det.copy()
                                row["frame"] = frame_id
                                # Ensure NumPy types are converted if any
                                f.write(json.dumps(row) + "\n")
                    except Exception:
                        pass

                # Broadcast to UI
                overlay = self._overlay.generate(fused)
                from backend.websocket.manager import WSChannel
                await self._ws.broadcast_json(WSChannel.DETECTIONS, overlay)
                if new_alerts:
                    await self._ws.broadcast_json(WSChannel.ALERTS, {"alerts": new_alerts})
                if scene_summary:
                    await self._ws.broadcast_json(WSChannel.SCENE_SUMMARY,
                                                   {"summary": scene_summary, "frame_id": frame_id})
                                                   
                self._inference_count += 1
                elapsed = time.time() - t0
                
                if self._inference_count % 50 == 0:
                    logger.info(
                        "Pipeline #%d — %.0fms total, Infra_Tracks: %d, Defect_Tracks: %d",
                        self._inference_count, elapsed * 1000, len(ui_tracked_structures), len(tracked_defects)
                    )

                sleep_time = max(0, interval - elapsed)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)

            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("Pipeline error: %s", exc, exc_info=True)
                await asyncio.sleep(0.5)

        logger.info("InferencePipeline stopped (%d frames processed)", self._inference_count)

    def stop(self):
        self._running = False

    def get_status(self) -> dict:
        return {
            "running": self._running,
            "frames_processed": self._inference_count,
            "active_defect_tracks": self._tracker.track_count,
            "active_infra_tracks": len(self._infra_tracker.active_tracks) if self._infra_tracker else 0,
            "total_issues": self._registry.count,
            "device": self._models.device,
        }

    @staticmethod
    def _strip_runtime_masks(detections: list[dict]) -> list[dict]:
        safe = []
        for det in detections:
            clean = {k: v for k, v in det.items() if k != "mask"}
            safe.append(clean)
        return safe
