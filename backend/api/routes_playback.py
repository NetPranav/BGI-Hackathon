"""
Playback Controller API
=======================
Handles deterministic replay logic for the video stream.
"""

from fastapi import APIRouter
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

world_model = None
inference_pipeline = None

def init_playback(wm, pipeline):
    global world_model, inference_pipeline
    world_model = wm
    inference_pipeline = pipeline

@router.post("/retry")
def retry_inspection():
    """
    Clears all AI tracking state, resets the World Model, and unpauses the video receiver.
    """
    if world_model:
        logger.info("Received Retry command from frontend.")
        world_model.hard_reset()
        
        # If the inference pipeline has an internal tracker, we should reset it too.
        if inference_pipeline and hasattr(inference_pipeline, "_infra_tracker"):
            # Reset Phase 6 smoothing buffers
            if hasattr(inference_pipeline._infra_tracker, "smoothing_engine"):
                inference_pipeline._infra_tracker.smoothing_engine.reset()
            # Clear internal active tracks
            inference_pipeline._infra_tracker.active_tracks.clear()
            
        if inference_pipeline and hasattr(inference_pipeline, "_confirmation"):
            inference_pipeline._confirmation._candidates.clear()
            
        return {"status": "success", "message": "Inspection reset. Video restarting."}
    return {"status": "error", "message": "World Model not initialized."}
