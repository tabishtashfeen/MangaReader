import os
from PIL import Image, ImageDraw
import torch

try:
    from transformers import SamModel, SamProcessor
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

class SegmentationEngine:
    def __init__(self):
        self.model = None
        self.processor = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.initialized = False

    def initialize(self):
        if self.initialized:
            return
            
        print(f"[SegmentationEngine] Initializing on {self.device}...")
        if TRANSFORMERS_AVAILABLE:
            try:
                print("[SegmentationEngine] Loading SAM (facebook/sam-vit-base)...")
                self.model = SamModel.from_pretrained("facebook/sam-vit-base").to(self.device)
                self.processor = SamProcessor.from_pretrained("facebook/sam-vit-base")
                print("[SegmentationEngine] Model loaded successfully.")
            except Exception as e:
                print(f"[SegmentationEngine] Failed to load SAM model: {e}. Falling back to heuristic cutout.")
                self.model = None
        else:
            print("[SegmentationEngine] 'transformers' not found. Falling back to mock heuristic cutout. Please `pip install transformers` for real SAM AI.")
            
        self.initialized = True

    def generate_cutout(self, image_path: str) -> dict:
        """
        Segments the main subject from the background.
        Returns paths to the isolated foreground (fg.png) and background (bg.jpg).
        """
        self.initialize()
        
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at {image_path}")

        print(f"[SegmentationEngine] Segmenting {image_path}...")
        image = Image.open(image_path).convert("RGB")
        
        # Output paths
        directory = os.path.dirname(image_path)
        filename = os.path.basename(image_path)
        name, _ = os.path.splitext(filename)
        fg_path = os.path.join(directory, f"{name}_fg.png")
        bg_path = os.path.join(directory, f"{name}_bg.jpg")
        
        if self.model is not None and self.processor is not None:
            # Automatic zero-shot point sampling: Center of the image
            width, height = image.size
            input_points = [[[width // 2, height // 2]]]
            
            inputs = self.processor(image, input_points=input_points, return_tensors="pt").to(self.device)
            with torch.no_grad():
                outputs = self.model(**inputs)
            
            masks = self.processor.image_processor.post_process_masks(
                outputs.pred_masks.cpu(), inputs["original_sizes"].cpu(), inputs["reshaped_input_sizes"].cpu()
            )
            # Take the best mask
            mask = masks[0][0][0].numpy()
            
            # Create foreground (transparent background)
            fg = image.copy().convert("RGBA")
            fg_data = fg.getdata()
            mask_flat = mask.flatten()
            new_fg_data = [
                (p[0], p[1], p[2], 255 if m else 0) for p, m in zip(fg_data, mask_flat)
            ]
            fg.putdata(new_fg_data)
            
            # For background, ideally we would inpaint. For now, just save original
            # (In frontend we can blur it)
            bg = image.copy()
            
            fg.save(fg_path, "PNG")
            bg.save(bg_path, "JPEG", quality=92)
        else:
            # Fallback mock cutout: Extract a center oval
            width, height = image.size
            fg = image.copy().convert("RGBA")
            mask = Image.new("L", image.size, 0)
            draw = ImageDraw.Draw(mask)
            bbox = [width * 0.25, height * 0.15, width * 0.75, height * 0.85]
            draw.ellipse(bbox, fill=255)
            
            fg.putalpha(mask)
            bg = image.copy()
            
            fg.save(fg_path, "PNG")
            bg.save(bg_path, "JPEG", quality=92)
            
        print(f"[SegmentationEngine] Cutout complete. FG: {fg_path}, BG: {bg_path}")
        return {"fg_path": fg_path, "bg_path": bg_path}

segmentation_engine = SegmentationEngine()
