import os
from PIL import Image, ImageOps
import torch

try:
    from diffusers import StableDiffusionImg2ImgPipeline
    DIFFUSERS_AVAILABLE = True
except ImportError:
    DIFFUSERS_AVAILABLE = False

class ColorizationEngine:
    def __init__(self):
        self.pipeline = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.initialized = False

    def initialize(self):
        if self.initialized:
            return
            
        print(f"[ColorizationEngine] Initializing on {self.device}...")
        if DIFFUSERS_AVAILABLE:
            try:
                # We use a standard stable diffusion img2img pipeline.
                # In production for manga, models like 'lllyasviel/ControlNet' or specific Manga GANs are preferred.
                # Here we use a generic placeholder for the architecture.
                print("[ColorizationEngine] Loading StableDiffusionImg2ImgPipeline...")
                model_id = "runwayml/stable-diffusion-v1-5" 
                self.pipeline = StableDiffusionImg2ImgPipeline.from_pretrained(model_id, torch_dtype=torch.float16 if self.device == "cuda" else torch.float32)
                self.pipeline = self.pipeline.to(self.device)
                # Disable safety checker for speed in local anime contexts (optional)
                self.pipeline.safety_checker = None
                print("[ColorizationEngine] Pipeline loaded successfully.")
            except Exception as e:
                print(f"[ColorizationEngine] Failed to load diffusers pipeline: {e}. Falling back to mock colorization.")
                self.pipeline = None
        else:
            print("[ColorizationEngine] 'diffusers' not found. Falling back to mock heuristic colorization (sepia). Please `pip install diffusers accelerate` for AI colorization.")
            
        self.initialized = True

    def colorize_image(self, image_path: str) -> str:
        """
        Colorizes a black and white manga page and saves it alongside the original.
        Returns the path to the colorized image.
        """
        self.initialize()
        
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at {image_path}")

        print(f"[ColorizationEngine] Colorizing {image_path}...")
        image = Image.open(image_path).convert("RGB")
        
        if self.pipeline is not None:
            # AI Inference
            prompt = "full color manga page, vibrant colors, anime style, high quality"
            negative_prompt = "monochrome, grayscale, black and white, blurry, bad anatomy"
            # Lower strength means it stays closer to the original lines
            result = self.pipeline(prompt=prompt, negative_prompt=negative_prompt, image=image, strength=0.4, num_inference_steps=20)
            colorized_image = result.images[0]
        else:
            # Fallback mock colorization: a simple sepia/tint map to prove the pipeline works
            gray = image.convert("L")
            colorized_image = ImageOps.colorize(gray, black="blue", white="lightyellow", mid="red")
            
        # Determine output path
        directory = os.path.dirname(image_path)
        filename = os.path.basename(image_path)
        name, ext = os.path.splitext(filename)
        color_filename = f"{name}_color.jpg"
        color_path = os.path.join(directory, color_filename)
        
        colorized_image.convert("RGB").save(color_path, format="JPEG", quality=92)
        
        print(f"[ColorizationEngine] Colorized image saved to {color_path}")
        return color_path

colorization_engine = ColorizationEngine()
