import os
from PIL import Image
import torch
from transformers import pipeline

class DepthEngine:
    def __init__(self):
        self.pipeline = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

    def initialize(self):
        if self.pipeline is None:
            print(f"[DepthEngine] Loading depth-estimation pipeline on {self.device}...")
            # We use a lightweight depth model that gives excellent results for 2.5D parallax
            self.pipeline = pipeline(task="depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=self.device)
            print("[DepthEngine] Depth pipeline loaded successfully.")

    def generate_depth_map(self, image_path: str) -> str:
        """
        Generates a grayscale depth map for the given image and saves it alongside the original.
        Returns the path to the generated depth map.
        """
        self.initialize()
        
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at {image_path}")

        print(f"[DepthEngine] Generating depth map for {image_path}...")
        image = Image.open(image_path).convert("RGB")
        
        # Run inference
        result = self.pipeline(image)
        depth_image = result["depth"]
        
        # Determine output path
        directory = os.path.dirname(image_path)
        filename = os.path.basename(image_path)
        name, ext = os.path.splitext(filename)
        depth_filename = f"{name}_depth.jpg"
        depth_path = os.path.join(directory, depth_filename)
        
        # Save as JPEG grayscale
        depth_image.convert("L").save(depth_path, format="JPEG", quality=90)
        
        print(f"[DepthEngine] Depth map saved to {depth_path}")
        return depth_path

depth_engine = DepthEngine()
