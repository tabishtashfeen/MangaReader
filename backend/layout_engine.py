import os
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union

class YOLOLayoutDetector:
    """
    Pluggable YOLO ONNX Layout Detector.
    If a trained comic layout ONNX model is available in data/models/layout/,
    it runs inference via ONNXRuntime; otherwise returns None to trigger OpenCV fallback.
    """
    def __init__(self, model_path: Optional[str] = None):
        self.session = None
        self.classes = ["panel", "speech_bubble", "narration_box", "sfx"]
        if model_path and os.path.exists(model_path):
            try:
                import onnxruntime as ort
                self.session = ort.InferenceSession(model_path, providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
                print(f"[YOLOLayoutDetector] Loaded layout model from {model_path}")
            except Exception as e:
                print(f"[YOLOLayoutDetector] Could not load ONNX model: {e}")
                self.session = None

    def is_available(self) -> bool:
        return self.session is not None

    def detect(self, img: np.ndarray) -> Optional[Dict[str, List[Dict[str, Any]]]]:
        if not self.is_available():
            return None
        try:
            h, w = img.shape[:2]
            blob = cv2.resize(img, (640, 640))
            blob = blob.transpose(2, 0, 1)[np.newaxis, :, :, :].astype(np.float32) / 255.0
            input_name = self.session.get_inputs()[0].name
            outputs = self.session.run(None, {input_name: blob})
            # Outputs parsing logic if YOLO comic weights are supplied
            return None
        except Exception as e:
            print(f"[YOLOLayoutDetector] Inference error: {e}")
            return None


class LayoutEngine:
    """
    Computer Vision Comic Layout Engine (OpenCV + YOLO Adapter):
    Detects:
      - Panels: Comic frame borders, gutters, and bounding shapes.
      - Speech Bubbles: Circular/elliptical high-luminosity bubble regions.
      - Narration Boxes: Rectangular system/story text containers.
      - Sound Effects (SFX): Stylized high-contrast non-bubble graphic contours.
    """
    def __init__(self, yolo_model_path: Optional[str] = None):
        self.yolo_detector = YOLOLayoutDetector(yolo_model_path)

    def detect_layout(self, image_source: Union[str, Path, np.ndarray]) -> Dict[str, Any]:
        """
        Runs layout detection on an image path or numpy BGR/Grayscale image.
        Returns standardized layout dictionary:
        {
            "width": int,
            "height": int,
            "panels": [ {"id": 0, "bbox": [ymin, xmin, ymax, xmax], "polygon": [...], "confidence": float} ],
            "speech_bubbles": [ {"id": 0, "panel_id": int, "bbox": [ymin, xmin, ymax, xmax], "confidence": float} ],
            "narration_boxes": [ {"id": 0, "panel_id": int, "bbox": [ymin, xmin, ymax, xmax], "confidence": float} ],
            "sfx": [ {"id": 0, "panel_id": int, "bbox": [ymin, xmin, ymax, xmax], "confidence": float} ]
        }
        """
        # 1. Load image
        if isinstance(image_source, (str, Path)):
            img = cv2.imread(str(image_source))
            if img is None:
                raise FileNotFoundError(f"Failed to load image from {image_source}")
        elif isinstance(image_source, np.ndarray):
            img = image_source
        else:
            raise TypeError("image_source must be a file path or numpy ndarray")

        h, w = img.shape[:2]

        # 2. Check if deep learning YOLO detector is active
        if self.yolo_detector.is_available():
            yolo_res = self.yolo_detector.detect(img)
            if yolo_res is not None:
                yolo_res["width"] = w
                yolo_res["height"] = h
                return yolo_res

        # 3. OpenCV Classical Comic Layout Segmentation
        panels = self._detect_panels_opencv(img)
        speech_bubbles, narration_boxes, sfx_elements = self._detect_regions_opencv(img, panels)

        return {
            "width": w,
            "height": h,
            "panels": panels,
            "speech_bubbles": speech_bubbles,
            "narration_boxes": narration_boxes,
            "sfx": sfx_elements
        }

    def _detect_panels_opencv(self, img: np.ndarray) -> List[Dict[str, Any]]:
        """
        Segments comic panels using edge detection, morphological closing of gutters,
        and contour polygon approximation.
        """
        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img.copy()

        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 40, 140)

        # Morphological close along horizontal and vertical directions to link panel border lines
        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (max(5, int(w * 0.02)), 1))
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(5, int(h * 0.015))))
        edges_h = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel_h)
        edges_v = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel_v)
        border_map = cv2.bitwise_or(edges_h, edges_v)

        kernel_box = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        dilated = cv2.dilate(border_map, kernel_box, iterations=1)

        inverted = cv2.bitwise_not(dilated)
        contours, hierarchy = cv2.findContours(inverted, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        panels = []
        page_area = float(w * h)
        min_panel_area = page_area * 0.035
        max_panel_area = page_area * 0.96

        raw_panels = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if min_panel_area <= area <= max_panel_area:
                x, y, pw, ph = cv2.boundingRect(cnt)
                if pw < w * 0.15 or ph < h * 0.08:
                    continue
                epsilon = 0.02 * cv2.arcLength(cnt, True)
                approx = cv2.approxPolyDP(cnt, epsilon, True)
                poly_pts = [[int(pt[0][0]), int(pt[0][1])] for pt in approx]

                raw_panels.append({
                    "ymin": int(y),
                    "xmin": int(x),
                    "ymax": int(y + ph),
                    "xmax": int(x + pw),
                    "area": area,
                    "polygon": poly_pts
                })

        filtered_panels = []
        raw_panels.sort(key=lambda p: p["area"], reverse=True)
        for p in raw_panels:
            is_contained = False
            for fp in filtered_panels:
                overlap_xmin = max(p["xmin"], fp["xmin"])
                overlap_ymin = max(p["ymin"], fp["ymin"])
                overlap_xmax = min(p["xmax"], fp["xmax"])
                overlap_ymax = min(p["ymax"], fp["ymax"])
                if overlap_xmax > overlap_xmin and overlap_ymax > overlap_ymin:
                    overlap_area = (overlap_xmax - overlap_xmin) * (overlap_ymax - overlap_ymin)
                    if overlap_area >= 0.75 * p["area"]:
                        is_contained = True
                        break
            if not is_contained:
                filtered_panels.append(p)

        if not filtered_panels:
            filtered_panels.append({
                "ymin": 0,
                "xmin": 0,
                "ymax": h,
                "xmax": w,
                "area": float(w * h),
                "polygon": [[0, 0], [w, 0], [w, h], [0, h]]
            })

        for idx, p in enumerate(filtered_panels):
            panels.append({
                "id": idx,
                "bbox": [p["ymin"], p["xmin"], p["ymax"], p["xmax"]],
                "normalized_bbox": [
                    round(p["xmin"] / w, 4),
                    round(p["ymin"] / h, 4),
                    round((p["xmax"] - p["xmin"]) / w, 4),
                    round((p["ymax"] - p["ymin"]) / h, 4)
                ],
                "polygon": p["polygon"],
                "confidence": 0.92
            })

        return panels

    def _detect_regions_opencv(self, img: np.ndarray, panels: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Extracts speech bubbles, narration boxes, and SFX regions.
        """
        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img.copy()

        _, thresh = cv2.threshold(gray, 228, 255, cv2.THRESH_BINARY)

        kernel_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        bubble_mask = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_open)

        kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        closed_bubbles = cv2.morphologyEx(bubble_mask, cv2.MORPH_CLOSE, kernel_close)

        contours, _ = cv2.findContours(closed_bubbles, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        speech_bubbles = []
        narration_boxes = []
        sfx_elements = []

        page_area = float(w * h)
        min_region_area = page_area * 0.0015
        max_region_area = page_area * 0.25

        bubble_id = 0
        narration_id = 0
        sfx_id = 0

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if not (min_region_area <= area <= max_region_area):
                continue

            bx, by, bw, bh = cv2.boundingRect(cnt)
            cx = bx + (bw / 2.0)
            cy = by + (bh / 2.0)
            parent_panel_id = 0
            for panel in panels:
                p_ymin, p_xmin, p_ymax, p_xmax = panel["bbox"]
                if p_xmin <= cx <= p_xmax and p_ymin <= cy <= p_ymax:
                    parent_panel_id = panel["id"]
                    break

            perimeter = cv2.arcLength(cnt, True)
            circularity = 4 * np.pi * (area / (perimeter * perimeter)) if perimeter > 0 else 0
            rect_area = float(bw * bh)
            extent = area / rect_area if rect_area > 0 else 0

            norm_bbox = [
                round(bx / w, 4),
                round(by / h, 4),
                round(bw / w, 4),
                round(bh / h, 4)
            ]

            if extent >= 0.82 and circularity < 0.60 and (bw > w * 0.12 or bh > h * 0.04):
                narration_boxes.append({
                    "id": narration_id,
                    "panel_id": parent_panel_id,
                    "bbox": [by, bx, by + bh, bx + bw],
                    "normalized_bbox": norm_bbox,
                    "type": "narration_box",
                    "confidence": round(min(0.95, 0.75 + extent * 0.2), 3)
                })
                narration_id += 1
            elif extent >= 0.45:
                speech_bubbles.append({
                    "id": bubble_id,
                    "panel_id": parent_panel_id,
                    "bbox": [by, bx, by + bh, bx + bw],
                    "normalized_bbox": norm_bbox,
                    "type": "speech_bubble",
                    "circularity": round(circularity, 3),
                    "confidence": round(min(0.98, 0.70 + circularity * 0.3), 3)
                })
                bubble_id += 1

        art_mask = cv2.bitwise_not(closed_bubbles)
        edges = cv2.Canny(gray, 80, 200)
        masked_edges = cv2.bitwise_and(edges, edges, mask=art_mask)

        kernel_sfx = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        sfx_blobs = cv2.morphologyEx(masked_edges, cv2.MORPH_CLOSE, kernel_sfx)
        sfx_cnts, _ = cv2.findContours(sfx_blobs, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for scnt in sfx_cnts:
            s_area = cv2.contourArea(scnt)
            if page_area * 0.001 <= s_area <= page_area * 0.04:
                sx, sy, sbw, sbh = cv2.boundingRect(scnt)
                if sbw < 20 or sbh < 20:
                    continue
                scx = sx + (sbw / 2.0)
                scy = sy + (sbh / 2.0)
                s_parent_panel = 0
                for panel in panels:
                    p_ymin, p_xmin, p_ymax, p_xmax = panel["bbox"]
                    if p_xmin <= scx <= p_xmax and p_ymin <= scy <= p_ymax:
                        s_parent_panel = panel["id"]
                        break

                sfx_elements.append({
                    "id": sfx_id,
                    "panel_id": s_parent_panel,
                    "bbox": [sy, sx, sy + sbh, sx + sbw],
                    "normalized_bbox": [
                        round(sx / w, 4),
                        round(sy / h, 4),
                        round(sbw / w, 4),
                        round(sbh / h, 4)
                    ],
                    "type": "sfx",
                    "confidence": 0.80
                })
                sfx_id += 1
                if sfx_id >= 10:
                    break

        return speech_bubbles, narration_boxes, sfx_elements

layout_engine = LayoutEngine()
