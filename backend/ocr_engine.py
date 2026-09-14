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
    """Primary OCR Engine: PaddleOCR with CPU/GPU and angle detection support (v2 and v3 compatible)."""
    def __init__(self, lang: str = "en", use_gpu: bool = False):
        self.lang = lang
        self.use_gpu = use_gpu
        self._engine = None

    def _ensure_engine(self):
        if self._engine is None:
            try:
                from paddleocr import PaddleOCR
                # Try modern PaddleOCR 3.x constructor first
                try:
                    self._engine = PaddleOCR(
                        lang=self.lang,
                        device="gpu" if self.use_gpu else "cpu",
                        enable_mkldnn=False
                    )
                except (TypeError, ValueError):
                    # Fallback to PaddleOCR 2.x constructor
                    self._engine = PaddleOCR(
                        use_angle_cls=True,
                        lang=self.lang,
                        use_gpu=self.use_gpu,
                        show_log=False
                    )
                print(f"[PaddleOCREngine] Initialized PaddleOCR (lang={self.lang}, gpu={self.use_gpu})")
            except Exception as e:
                print(f"[PaddleOCREngine] PaddleOCR initialization skipped or failed: {e}. Falling back to RapidOCR.")
                self._engine = False
        return self._engine if self._engine is not False else None

    def is_available(self) -> bool:
        return self._ensure_engine() is not None

    def extract(self, img: np.ndarray) -> List[Tuple[List[List[float]], str, float]]:
        engine = self._ensure_engine()
        if not engine:
            return []
        try:
            # Check for predict (v3.x preferred) or ocr (v2.x)
            if hasattr(engine, "predict"):
                raw_res = list(engine.predict(img))
            else:
                raw_res = engine.ocr(img, cls=True)

            if not raw_res:
                return []

            formatted = []
            for item in raw_res:
                if isinstance(item, dict):
                    # PaddleOCR 3.x dict format
                    rec_texts = item.get("rec_texts", [])
                    rec_scores = item.get("rec_scores", [])
                    rec_polys = item.get("rec_polys", [])
                    for poly, text, score in zip(rec_polys, rec_texts, rec_scores):
                        box = poly.tolist() if hasattr(poly, "tolist") else poly
                        formatted.append((box, str(text), float(score)))
                elif isinstance(item, (list, tuple)):
                    # PaddleOCR 2.x list-of-lines format
                    for line in item:
                        if isinstance(line, (list, tuple)) and len(line) >= 2:
                            box = line[0]
                            text_info = line[1]
                            if isinstance(text_info, (list, tuple)) and len(text_info) >= 2:
                                text = text_info[0]
                                score = float(text_info[1])
                            else:
                                text = str(text_info)
                                score = 1.0
                            formatted.append((box, str(text), float(score)))
            return formatted
        except Exception as e:
            print(f"[PaddleOCREngine] Extraction error: {e}")
            return []


class CompositeOCREngine:
    """
    Composite OCR Engine orchestrating High-Speed Primary (RapidOCR ONNX)
    and High-Precision Fallback (PaddleOCR).
    
    Defaults to RapidOCR for ~40x faster page processing (~0.28s vs ~12s per page),
    while preserving PaddleOCR as an intelligent fallback if RapidOCR detects
    zero items or low confidence.
    """
    def __init__(self, default_engine: str = "rapidocr"):
        import os
        env_engine = os.environ.get("MANGA_OCR_ENGINE", "").lower()
        self.default_engine = env_engine if env_engine in ["rapidocr", "paddleocr"] else default_engine
        self.fast_engine = RapidOCREngine(use_cls=False)
        self.deep_engine = PaddleOCREngine()
        # Aliases for backward compatibility
        self.fallback_engine = self.fast_engine
        self.primary_engine = self.deep_engine
        self.last_engine_used: str = "None"
        self.last_duration_ms: float = 0.0
        self.last_avg_confidence: float = 0.0
        self.last_item_count: int = 0

    def extract_text(self, image_source: Union[str, Path, np.ndarray], force_engine: Optional[str] = None, silent: bool = False) -> List[Tuple[List[List[float]], str, float]]:
        import time
        t_start = time.perf_counter()

        # Load image if file path
        if isinstance(image_source, (str, Path)):
            img = cv2.imread(str(image_source))
            if img is None:
                raise FileNotFoundError(f"Cannot read image: {image_source}")
        elif isinstance(image_source, np.ndarray):
            img = image_source
        else:
            raise TypeError("image_source must be a file path or numpy ndarray")

        engine_to_use = force_engine or self.default_engine

        # 1. Force engine override
        if force_engine == "rapidocr":
            results = self.fast_engine.extract(img)
            self.last_engine_used = "RapidOCR (forced)"
            self.last_duration_ms = (time.perf_counter() - t_start) * 1000
            self.last_item_count = len(results)
            self.last_avg_confidence = (sum(r[2] for r in results) / len(results)) if results else 0.0
            if not silent:
                print(f"[CompositeOCREngine] Used OCR Engine: RapidOCR (forced) -> {self.last_item_count} items (avg conf: {self.last_avg_confidence:.2f}, {self.last_duration_ms:.1f}ms).")
            return results

        if force_engine == "paddleocr":
            if self.deep_engine.is_available():
                results = self.deep_engine.extract(img)
                self.last_engine_used = "PaddleOCR (forced)"
                self.last_duration_ms = (time.perf_counter() - t_start) * 1000
                self.last_item_count = len(results)
                self.last_avg_confidence = (sum(r[2] for r in results) / len(results)) if results else 0.0
                if not silent:
                    print(f"[CompositeOCREngine] Used OCR Engine: PaddleOCR (forced) -> {self.last_item_count} items (avg conf: {self.last_avg_confidence:.2f}, {self.last_duration_ms:.1f}ms).")
                return results
            if not silent:
                print("[CompositeOCREngine] PaddleOCR requested but unavailable, falling back to RapidOCR.")
            results = self.fast_engine.extract(img)
            self.last_engine_used = "RapidOCR (forced PaddleOCR unavailable)"
            self.last_duration_ms = (time.perf_counter() - t_start) * 1000
            self.last_item_count = len(results)
            self.last_avg_confidence = (sum(r[2] for r in results) / len(results)) if results else 0.0
            if not silent:
                print(f"[CompositeOCREngine] Used OCR Engine: RapidOCR (fallback after forced PaddleOCR unavailable) -> {self.last_item_count} items (avg conf: {self.last_avg_confidence:.2f}, {self.last_duration_ms:.1f}ms).")
            return results

        # 2. Fast Engine Primary (RapidOCR ONNX) - Sub-second execution
        if engine_to_use == "rapidocr":
            results = self.fast_engine.extract(img)
            avg_conf = (sum(r[2] for r in results) / len(results)) if results else 0.0

            # If results are sufficient and confidence is good, return immediately
            if results and avg_conf >= 0.40:
                self.last_engine_used = "RapidOCR (Fast)"
                self.last_duration_ms = (time.perf_counter() - t_start) * 1000
                self.last_item_count = len(results)
                self.last_avg_confidence = avg_conf
                if not silent:
                    print(f"[CompositeOCREngine] RapidOCR (Fast): {self.last_item_count} items in {self.last_duration_ms:.1f}ms (avg conf: {avg_conf:.2f}).")
                return results

            # Fallback to PaddleOCR if RapidOCR got 0 items or very poor confidence, AND PaddleOCR is available
            if self.deep_engine.is_available():
                if not silent:
                    reason = "0 items" if not results else f"low confidence ({avg_conf:.2f})"
                    print(f"[CompositeOCREngine] RapidOCR {reason}, falling back to PaddleOCR...")
                try:
                    paddle_results = self.deep_engine.extract(img)
                    if paddle_results:
                        paddle_avg = sum(r[2] for r in paddle_results) / len(paddle_results)
                        if paddle_avg >= avg_conf:
                            self.last_engine_used = "PaddleOCR (Fallback)"
                            self.last_duration_ms = (time.perf_counter() - t_start) * 1000
                            self.last_item_count = len(paddle_results)
                            self.last_avg_confidence = paddle_avg
                            if not silent:
                                print(f"[CompositeOCREngine] PaddleOCR (Fallback): {self.last_item_count} items in {self.last_duration_ms:.1f}ms (avg conf: {paddle_avg:.2f}).")
                            return paddle_results
                except Exception as e:
                    if not silent:
                        print(f"[CompositeOCREngine] PaddleOCR fallback error: {e}")

            # Return whatever RapidOCR produced
            self.last_engine_used = "RapidOCR (Fast)"
            self.last_duration_ms = (time.perf_counter() - t_start) * 1000
            self.last_item_count = len(results)
            self.last_avg_confidence = avg_conf
            if not silent:
                print(f"[CompositeOCREngine] RapidOCR (Fast): {self.last_item_count} items in {self.last_duration_ms:.1f}ms (avg conf: {avg_conf:.2f}).")
            return results

        # 3. Deep Engine Primary (PaddleOCR)
        if self.deep_engine.is_available():
            try:
                results = self.deep_engine.extract(img)
                if results:
                    avg_score = sum(r[2] for r in results) / len(results)
                    if avg_score >= 0.55:
                        self.last_engine_used = "PaddleOCR (Deep)"
                        self.last_duration_ms = (time.perf_counter() - t_start) * 1000
                        self.last_item_count = len(results)
                        self.last_avg_confidence = avg_score
                        if not silent:
                            print(f"[CompositeOCREngine] PaddleOCR (Deep): {self.last_item_count} items in {self.last_duration_ms:.1f}ms (avg conf: {avg_score:.2f}).")
                        return results
            except Exception as e:
                if not silent:
                    print(f"[CompositeOCREngine] Deep OCR exception: {e}, falling back to RapidOCR.")

        # Fallback to RapidOCR
        results = self.fast_engine.extract(img)
        avg_score = (sum(r[2] for r in results) / len(results)) if results else 0.0
        self.last_engine_used = "RapidOCR (Fallback)"
        self.last_duration_ms = (time.perf_counter() - t_start) * 1000
        self.last_item_count = len(results)
        self.last_avg_confidence = avg_score
        if not silent:
            print(f"[CompositeOCREngine] RapidOCR (Fallback): {self.last_item_count} items in {self.last_duration_ms:.1f}ms (avg conf: {avg_score:.2f}).")
        return results

    def __call__(self, image_source: Union[str, Path, np.ndarray], force_engine: Optional[str] = None, silent: bool = False, **kwargs):
        """Allows calling composite_ocr_engine(img) returning (results, None) for drop-in compatibility."""
        return self.extract_text(image_source, force_engine=force_engine, silent=silent), None

    def extract_with_rotation_voting(self, crop: np.ndarray, engine: str = "rapidocr") -> Tuple[List[Tuple[List[List[float]], str, float]], int]:
        """
        Runs multi-angle rotation OCR (0°, 90°, 270°) on vertical or ambiguous text crops
        using high-speed RapidOCR and returns (best_results, best_rotation_degrees).
        """
        import time
        t0 = time.perf_counter()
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
            results = self.extract_text(rot_img, force_engine=engine, silent=True)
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

        elapsed_ms = (time.perf_counter() - t0) * 1000
        print(f"[CompositeOCREngine] Rotation voting completed in {elapsed_ms:.1f}ms: Best angle {best_rot}° using {self.last_engine_used} -> {len(best_results)} items (score: {best_score:.2f}).")
        return best_results, best_rot

composite_ocr_engine = CompositeOCREngine()
