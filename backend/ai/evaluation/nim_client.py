import os
import base64
import logging
import httpx
from typing import Optional

logger = logging.getLogger(__name__)

class NimVisionClient:
    """Client for interacting with NVIDIA NIM Vision API for defect evaluation."""
    
    def __init__(self):
        self.api_key = os.environ.get("NVIDIA_NIM_API_KEY")
        self.url = "https://integrate.api.nvidia.com/v1/chat/completions"
        self.model = "meta/llama-3.2-90b-vision-instruct"
        
        if not self.api_key:
            logger.warning("NVIDIA_NIM_API_KEY not found in environment. NIM evaluations will be skipped.")

    def _encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    async def analyze_defect(self, image_path: str, class_name: str) -> Optional[str]:
        """
        Sends the zoomed-out defect snapshot to NVIDIA NIM and asks for a detailed severity analysis.
        Returns the raw analysis text.
        """
        if not self.api_key:
            return None

        if not os.path.exists(image_path):
            logger.error(f"Image not found for NIM analysis: {image_path}")
            return None

        prompt = (
            f"You are an expert infrastructure and structural inspector. "
            f"I have provided a photo of a detected '{class_name}'. "
            f"Please analyze the severity of this defect based on its visual characteristics. "
            f"Provide a brief, professional summary of the potential risks, and recommend specific "
            f"maintenance or repair actions. Keep your response concise (under 150 words) and "
            f"do not use conversational filler."
        )

        try:
            base64_image = self._encode_image(image_path)
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                        ]
                    }
                ],
                "max_tokens": 512,
                "temperature": 0.2
            }

            # We use httpx for async http requests
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(self.url, headers=headers, json=payload)
                
                if response.status_code != 200:
                    logger.error(f"NVIDIA NIM API error ({response.status_code}): {response.text}")
                    return None
                    
                data = response.json()
                analysis_text = data["choices"][0]["message"]["content"]
                return analysis_text.strip()
                
        except Exception as e:
            logger.error(f"Failed to run NIM evaluation: {e}", exc_info=True)
            return None
