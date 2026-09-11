import os
import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Dict, Any, Optional, Union

class BaseOCREngine:
    """Base interface for Manga OCR engines."""
    def extract(self, img: np.ndarray) -> List[Tuple[List[List[float]], str, float]]:
        """
        Takes a BGR or Grayscale numpy image.
        Returns a list of tuples:
        [ ( [[x1, y1], [x2, y2], [x3, y3], [x4, y4]], text, confidence_score ) ]
        """
        raise NotImplementedError


class RapidOCREngine(BaseOCREngine):
    """Secondary (Fallback) Engine: RapidOCR with onnxruntime."""
    def __init__(self, use_cls: bool = False):
        self.use_cls = use_cls
        self._engine = None

    def _ensure_engine(self):
        if self._engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
                self._engine = RapidOCR(use_cls=self.use_cls)
            except Exception as e:
                print(f"[RapidOCREngine] Failed to initialize RapidOCR: {e}")
                self._engine = False
        return self._engine if self._engine is not False else None

    def extract(self, img: np.ndarray) -> List[Tuple[List[List[float]], str, float]]:
        engine = self._ensure_engine()
        if not engine:
            return []
        try:
            results, _ = engine(img)
            return results or []
        except Exception as e:
            print(f"[RapidOCREngine] Extraction error: {e}")
            return []


class PaddleOCREngine(BaseOCREngine):
    """Primary OCR Engine: PaddleOCR with GPU & angle detection support."""
    def __init__(self, lang: str = "en", use_gpu: bool = False):
        self.lang = lang
        self.use_gpu = use_gpu
        self._engine = None

    def _ensure_engine(self):
        if self._engine is None:
            try:
                from paddleocr import PaddleOCR
                self._engine = PaddleOCR(use_angle_cls=True, lang=self.lang, use_gpu=self.use_gpu, show_log=False)
                print(f"[PaddleOCREngine] Initialized PaddleOCR (lang={self.lang}, gpu={self.use_gpu})")
            except Exception as e:
                # PaddleOCR is not installed or dependencies are missing; graceful fallback
                self._engine = False
        return self._engine if self._engine is not False else None

    def is_available(self) -> bool:
        return self._ensure_engine() is not None

    def extract(self, img: np.ndarray) -> List[Tuple[List[List[float]], str, float]]:
        engine = self._ensure_engine()
        if not engine:
            return []
        try:
            raw_res = engine.ocr(img, cls=True)
            if not raw_res or not raw_res[0]:
                return []
            formatted = []
            for line in raw_res[0]:
                box = line[0] # [[x1, y1], [x2, y2], [x3, y3], [x4, y4]]
                text = line[1][0]
                score = float(line[1][1])
                formatted.append((box, text, score))
            return formatted
        except Exception as e:
            print(f"[PaddleOCREngine] Extraction error: {e}")
            return []


class CompositeOCREngine:
    """
    Composite OCR Engine orchestrating Primary (PaddleOCR) and Secondary (RapidOCR).
    Automatically evaluates results and falls back to RapidOCR if PaddleOCR is unavailable,
    fails, or yields low confidence.
    """
    def __init__(self):
        self.primary_engine = PaddleOCREngine()
        self.fallback_engine = RapidOCREngine(use_cls=False)
        self.last_engine_used: str = "None"

    def extract_text(self, image_source: Union[str, Path, np.ndarray], force_engine: Optional[str] = None, silent: bool = False) -> List[Tuple[List[List[float]], str, float]]:
        # Load image if file path
        if isinstance(image_source, (str, Path)):
            img = cv2.imread(str(image_source))
            if img is None:
                raise FileNotFoundError(f"Cannot read image: {image_source}")
        elif isinstance(image_source, np.ndarray):
            img = image_source
        else:
            raise TypeError("image_source must be a file path or numpy ndarray")

        # 1. Force engine override if specified
        if force_engine == "rapidocr":
            results = self.fallback_engine.extract(img)
            self.last_engine_used = "RapidOCR (forced)"
            if not silent:
                avg_score = (sum(r[2] for r in results) / len(results)) if results else 0.0
                print(f"[CompositeOCREngine] Used OCR Engine: RapidOCR (forced) -> {len(results)} text items extracted (avg confidence: {avg_score:.2f}).")
            return results
        if force_engine == "paddleocr":
            if self.primary_engine.is_available():
                results = self.primary_engine.extract(img)
                self.last_engine_used = "PaddleOCR (forced)"
                if not silent:
                    avg_score = (sum(r[2] for r in results) / len(results)) if results else 0.0
                    print(f"[CompositeOCREngine] Used OCR Engine: PaddleOCR (forced) -> {len(results)} text items extracted (avg confidence: {avg_score:.2f}).")
                return results
            if not silent:
                print("[CompositeOCREngine] PaddleOCR requested but unavailable, falling back to RapidOCR.")
            results = self.fallback_engine.extract(img)
            self.last_engine_used = "RapidOCR (forced PaddleOCR unavailable)"
            if not silent:
                avg_score = (sum(r[2] for r in results) / len(results)) if results else 0.0
                print(f"[CompositeOCREngine] Used OCR Engine: RapidOCR (fallback after forced PaddleOCR unavailable) -> {len(results)} text items extracted (avg confidence: {avg_score:.2f}).")
            return results

        # 2. Try Primary (PaddleOCR)
        if self.primary_engine.is_available():
            try:
                results = self.primary_engine.extract(img)
                if results:
                    avg_score = sum(r[2] for r in results) / len(results)
                    # If PaddleOCR confidence is solid (>= 0.55), use it
                    if avg_score >= 0.55:
                        self.last_engine_used = "PaddleOCR (Primary)"
                        if not silent:
                            print(f"[CompositeOCREngine] Used OCR Engine: PaddleOCR (Primary) -> {len(results)} text items extracted (avg confidence: {avg_score:.2f}).")
                        return results
                    if not silent:
                        print(f"[CompositeOCREngine] PaddleOCR confidence low ({avg_score:.2f} < 0.55), triggering RapidOCR fallback.")
                else:
                    if not silent:
                        print("[CompositeOCREngine] PaddleOCR returned 0 items, triggering RapidOCR fallback.")
            except Exception as e:
                if not silent:
                    print(f"[CompositeOCREngine] Primary OCR exception: {e}, falling back to RapidOCR.")

        # 3. Secondary Fallback: RapidOCR
        results = self.fallback_engine.extract(img)
        avg_score = (sum(r[2] for r in results) / len(results)) if results else 0.0
        reason = "Primary unavailable" if not self.primary_engine.is_available() else "Primary fallback"
        self.last_engine_used = f"RapidOCR ({reason})"
        if not silent:
            print(f"[CompositeOCREngine] Used OCR Engine: RapidOCR ({reason}) -> {len(results)} text items extracted (avg confidence: {avg_score:.2f}).")
        return results

    def __call__(self, image_source: Union[str, Path, np.ndarray], force_engine: Optional[str] = None):
        """Allows calling composite_ocr_engine(img) returning (results, None) for drop-in compatibility."""
        return self.extract_text(image_source, force_engine=force_engine), None

    def extract_with_rotation_voting(self, crop: np.ndarray) -> Tuple[List[Tuple[List[List[float]], str, float]], int]:
        """
        Runs multi-angle rotation OCR (0°, 90°, 270°) on vertical or ambiguous text crops
        and returns (best_results, best_rotation_degrees).
        """
        h, w = crop.shape[:2]
        rotations = [
            (0, crop),
            (90, cv2.rotate(crop, cv2.ROTATE_90_CLOCKWISE)),
            (270, cv2.rotate(crop, cv2.ROTATE_90_COUNTERCLOCKWISE))
        ]

        best_rot = 0
        best_results = []
        best_score = -1.0

        for rot_deg, rot_img in rotations:
            results = self.extract_text(rot_img, silent=True)
            if not results:
                continue
            # Calculate aggregate score (weight text length and confidence)
            total_chars = sum(len(r[1].strip()) for r in results)
            avg_conf = sum(r[2] for r in results) / len(results)
            score = avg_conf * min(1.0, total_chars / 5.0)

            if score > best_score:
                best_score = score
                best_results = results
                best_rot = rot_deg

        print(f"[CompositeOCREngine] Rotation voting completed: Best angle {best_rot}° using {self.last_engine_used} -> {len(best_results)} items (score: {best_score:.2f}).")
        return best_results, best_rot

composite_ocr_engine = CompositeOCREngine()
