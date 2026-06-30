"""
Grounded-SAM-2 Adapter
======================
Real implementation using Grounding DINO and SAM 2 Image Predictor.
"""

import logging
import os
import sys
import numpy as np
import cv2
import torch
from typing import List, Dict, Any, Tuple
from torchvision.ops import box_convert

# Add the external repository to Python path
EXTERNAL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "external", "grounded_sam2")
if EXTERNAL_DIR not in sys.path:
    sys.path.insert(0, EXTERNAL_DIR)

# We can now import from grounding_dino and sam2
try:
    from sam2.build_sam import build_sam2
    from sam2.sam2_image_predictor import SAM2ImagePredictor
    from grounding_dino.groundingdino.util.inference import load_model, predict
except ImportError as e:
    logging.error(f"Failed to import Grounded-SAM-2 modules: {e}")

logger = logging.getLogger(__name__)

class GroundedSAMAdapter:
    def __init__(self, device: str = "cuda"):
        self.device = device if torch.cuda.is_available() else "cpu"
        self.dino_model = None
        self.sam2_predictor = None
        self.is_loaded = False
        
    def initialize_models(self, sam2_checkpoint: str = "sam2.1_hiera_large.pt", dino_config: str = "GroundingDINO_SwinT_OGC.py", dino_checkpoint: str = "groundingdino_swint_ogc.pth"):
        """
        Loads the Grounding DINO and SAM2 models from the external repository.
        """
        if self.is_loaded:
            return True

        try:
            logger.info(f"Initializing Grounded-SAM-2 Pipeline on {self.device}...")
            
            dino_config_path = os.path.join(EXTERNAL_DIR, "grounding_dino", "groundingdino", "config", dino_config)
            dino_ckpt_path = os.path.join(EXTERNAL_DIR, "gdino_checkpoints", dino_checkpoint)
            
            sam2_config = "configs/sam2.1/sam2.1_hiera_l.yaml"
            sam2_ckpt_path = os.path.join(EXTERNAL_DIR, "checkpoints", sam2_checkpoint)

            # 1. Load Grounding DINO
            logger.info(f"Loading Grounding DINO from {dino_ckpt_path}")
            self.dino_model = load_model(
                model_config_path=dino_config_path, 
                model_checkpoint_path=dino_ckpt_path,
                device=self.device
            )

            # 2. Load SAM 2
            logger.info(f"Loading SAM 2 from {sam2_ckpt_path}")
            sam2_model = build_sam2(sam2_config, sam2_ckpt_path, device=self.device)
            self.sam2_predictor = SAM2ImagePredictor(sam2_model)
            
            self.is_loaded = True
            logger.info("Grounded-SAM-2 Pipeline initialized successfully.")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Grounded-SAM-2: {e}")
            self.is_loaded = False
            return False

    def detect_and_segment(self, frame_bgr: np.ndarray, prompt: str, box_threshold: float = 0.35, text_threshold: float = 0.25) -> List[Dict[str, Any]]:
        """
        Runs Grounding DINO to detect objects based on text prompt,
        then runs SAM 2 to get precise masks for those objects.
        Returns a list of structured detections.
        """
        if not self.is_loaded or self.dino_model is None or self.sam2_predictor is None:
            return []
            
        import grounding_dino.groundingdino.datasets.transforms as T
        from PIL import Image

        # Convert BGR to RGB for inference
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image_pillow = Image.fromarray(frame_rgb)
        
        # Grounding DINO preprocessing
        transform = T.Compose([
            T.RandomResize([800], max_size=1333),
            T.ToTensor(),
            T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ])
        image_transformed, _ = transform(image_pillow, None)
        
        # Run Grounding DINO
        logger.info(f"Running Grounding DINO with prompt: '{prompt}'")
        boxes, confidences, labels = predict(
            model=self.dino_model,
            image=image_transformed,
            caption=prompt,
            box_threshold=box_threshold,
            text_threshold=text_threshold,
            device=self.device
        )
        logger.info(f"Grounding DINO returned {len(boxes)} boxes.")
        
        if len(boxes) == 0:
            return []

        # Convert relative cxcywh boxes to absolute xyxy for SAM2
        h, w, _ = frame_rgb.shape
        boxes = boxes * torch.Tensor([w, h, w, h])
        input_boxes = box_convert(boxes=boxes, in_fmt="cxcywh", out_fmt="xyxy").numpy()
        
        # Run SAM 2
        self.sam2_predictor.set_image(frame_rgb)
        
        torch.autocast(device_type=self.device, dtype=torch.bfloat16).__enter__()
        if torch.cuda.is_available() and torch.cuda.get_device_properties(0).major >= 8:
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
            
        masks, scores, _ = self.sam2_predictor.predict(
            point_coords=None,
            point_labels=None,
            box=input_boxes,
            multimask_output=False,
        )
        
        if masks.ndim == 4:
            masks = masks.squeeze(1)
            
        # Format results
        detections = []
        import uuid
        
        for i, (box, mask, conf, label) in enumerate(zip(input_boxes, masks, confidences.numpy(), labels)):
            # Convert mask to boolean
            binary_mask = mask.astype(bool)
            
            # Extract polygon for overlay
            uint8_mask = (binary_mask * 255).astype(np.uint8)
            contours, _ = cv2.findContours(uint8_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            polygon = []
            if contours:
                largest_contour = max(contours, key=cv2.contourArea)
                if len(largest_contour) > 2:
                    polygon = largest_contour.squeeze().tolist()
                    if isinstance(polygon[0], int): # Only one point
                        polygon = [polygon]
            
            detections.append({
                "detection_id": str(uuid.uuid4())[:8],
                "class_name": label,
                "confidence": round(float(conf), 3),
                "bbox": [round(float(coord), 1) for coord in box],
                "mask": binary_mask,
                "polygon": polygon
            })
            
        return detections

    def clear_cuda_cache(self):
        """Aggressively clear memory to prevent OOM."""
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
