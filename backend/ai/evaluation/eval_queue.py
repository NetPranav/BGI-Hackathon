import asyncio
import logging
import os
import json
from dataclasses import dataclass

from backend.ai.evaluation.nim_client import NimVisionClient

logger = logging.getLogger(__name__)

@dataclass
class EvalTask:
    image_path: str
    class_name: str
    metadata_path: str

class EvalQueue:
    """
    A sequential background queue to process images using NVIDIA NIM API.
    Ensures that we do NOT hit the 40 RPS rate limit by processing exactly 1-by-1
    with a mandatory delay between requests.
    """
    def __init__(self, delay_seconds: float = 2.0):
        self._queue = asyncio.Queue()
        self._delay = delay_seconds
        self._nim = NimVisionClient()
        self._running = False
        self._worker_task = None
        
    def start(self):
        """Starts the background worker loop."""
        if not self._running:
            self._running = True
            self._worker_task = asyncio.create_task(self._worker_loop())
            logger.info("Evaluation Queue worker started.")
            
    def stop(self):
        """Stops the worker loop safely."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            
    def enqueue(self, task: EvalTask):
        """Adds an image to be processed sequentially."""
        self._queue.put_nowait(task)
        logger.debug(f"Enqueued evaluation task for: {task.image_path}")

    async def _worker_loop(self):
        while self._running:
            try:
                task: EvalTask = await self._queue.get()
                
                # Check if we have API key before processing
                if not self._nim.api_key:
                    logger.warning("No NIM API key found. Skipping evaluation task.")
                    self._queue.task_done()
                    await asyncio.sleep(self._delay)
                    continue
                
                logger.info(f"Processing NIM evaluation for {task.class_name} at {task.image_path}")
                analysis = await self._nim.analyze_defect(task.image_path, task.class_name)
                
                if analysis:
                    # Save analysis to the JSON metadata file directly so it's loaded by the Project Builder
                    await self._save_to_metadata(task.metadata_path, analysis)
                
                self._queue.task_done()
                
                # Mandatory delay to prevent rate limit (40 requests / second constraint handling)
                await asyncio.sleep(self._delay)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in EvalQueue worker loop: {e}", exc_info=True)
                await asyncio.sleep(self._delay)
                
    async def _save_to_metadata(self, metadata_path: str, analysis: str):
        """Appends the NIM analysis directly into the snapshot JSON file."""
        try:
            if not os.path.exists(metadata_path):
                return
                
            with open(metadata_path, "r") as f:
                data = json.load(f)
                
            data["nim_analysis"] = analysis
            
            with open(metadata_path, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Successfully saved NIM analysis to {metadata_path}")
        except Exception as e:
            logger.error(f"Failed to save NIM analysis to metadata: {e}")

# Global instance
eval_queue = EvalQueue()
