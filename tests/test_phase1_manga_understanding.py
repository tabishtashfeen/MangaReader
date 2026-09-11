import unittest
import numpy as np
import cv2
import json
import shutil
from pathlib import Path
from fastapi.testclient import TestClient

from backend.layout_engine import LayoutEngine, layout_engine
from backend.reading_order_engine import ReadingOrderEngine, reading_order_engine
from backend.ocr_engine import CompositeOCREngine, composite_ocr_engine
from backend.ocr_cleaner import (
    is_vertical_aspect, detect_bubble_orientation, reconstruct_vertical_lines
)
from backend.main import app

class TestPhase1MangaUnderstanding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_vertical_text_aspect_ratio(self):
        """Roadmap Section 4: if height > width * 1.8 -> vertical_text = True."""
        self.assertTrue(is_vertical_aspect(width=100, height=190))
        self.assertFalse(is_vertical_aspect(width=100, height=150))
        self.assertFalse(is_vertical_aspect(width=0, height=100))

    def test_bubble_orientation_detection(self):
        """Validates vertical vs horizontal orientation detection."""
        # Tall box -> vertical
        self.assertEqual(detect_bubble_orientation(0, 0, 50, 120), "vertical")
        # Wide box -> horizontal
        self.assertEqual(detect_bubble_orientation(0, 0, 200, 50), "horizontal")
        # Text single-character stack -> vertical
        self.assertEqual(detect_bubble_orientation(0, 0, 100, 80, text="W\nH\nA\nT"), "vertical")

    def test_character_level_reconstruction(self):
        """Roadmap Section 5: convert W H A T ? into WHAT?."""
        # Single character stacked letters
        self.assertEqual(reconstruct_vertical_lines(["W", "H", "A", "T", "?"]), "WHAT?")
        self.assertEqual(reconstruct_vertical_lines(["N", "O", "!"]), "NO!")
        self.assertEqual(reconstruct_vertical_lines(["I", "A", "M", "H", "E", "R", "E", "!"]), "I AM HERE!")

        # CJK vertical characters (joined without spaces with normalized punctuation)
        self.assertEqual(reconstruct_vertical_lines(["私", "は", "誰", "？"]), "私は誰?")

        # Empty lines handling
        self.assertEqual(reconstruct_vertical_lines([]), "")

    def test_layout_detection_opencv(self):
        """Roadmap Section 1: Detect panels, speech bubbles, narration boxes, SFX."""
        # Create a synthetic manga page (1000 x 700) with white gutter border and 2 panels
        img = np.zeros((1000, 700, 3), dtype=np.uint8)
        # White page background
        img[:] = (255, 255, 255)

        # Panel 1 (Top, drawn as black border box)
        cv2.rectangle(img, (50, 50), (650, 450), (0, 0, 0), 4)
        # Speech bubble in Panel 1 (white circle with black outline)
        cv2.circle(img, (200, 200), 60, (255, 255, 255), -1)
        cv2.circle(img, (200, 200), 60, (0, 0, 0), 2)
        cv2.putText(img, "HELLO", (170, 205), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

        # Narration box in Panel 1 (white rectangle with black outline)
        cv2.rectangle(img, (450, 80), (620, 150), (255, 255, 255), -1)
        cv2.rectangle(img, (450, 80), (620, 150), (0, 0, 0), 2)

        # Panel 2 (Bottom)
        cv2.rectangle(img, (50, 520), (650, 920), (0, 0, 0), 4)

        layout = layout_engine.detect_layout(img)
        self.assertIn("panels", layout)
        self.assertIn("speech_bubbles", layout)
        self.assertIn("narration_boxes", layout)
        self.assertIn("sfx", layout)
        self.assertEqual(layout["width"], 700)
        self.assertEqual(layout["height"], 1000)
        self.assertTrue(len(layout["panels"]) >= 1)

    def test_reading_order_manga_rtl_vs_webtoon(self):
        """Roadmap Section 2: Manga (Right -> Left, Top -> Bottom) vs Webtoon (Top -> Bottom)."""
        engine = ReadingOrderEngine()

        # Two panels side-by-side in top tier
        # Panel A: Left (x: 50..300, y: 50..400)
        # Panel B: Right (x: 400..650, y: 50..400)
        # Panel C: Bottom tier (x: 50..650, y: 500..850)
        panels = [
            {"id": 0, "bbox": [50, 50, 400, 300]},    # Left
            {"id": 1, "bbox": [50, 400, 400, 650]},   # Right
            {"id": 2, "bbox": [500, 50, 850, 650]}    # Bottom
        ]

        bubbles = [
            {"id": 10, "panel_id": 1, "bbox": [100, 420, 180, 500]}, # Inside Panel 1 (Right)
            {"id": 20, "panel_id": 0, "bbox": [100, 70, 180, 150]},   # Inside Panel 0 (Left)
            {"id": 30, "panel_id": 2, "bbox": [550, 100, 630, 200]}  # Inside Panel 2 (Bottom)
        ]

        # 1. Manga RTL: Rightmost panel first, so Panel 1 -> Panel 0 -> Panel 2
        res_rtl = engine.determine_reading_order(panels, bubbles, reading_direction="rtl", is_webtoon=False)
        self.assertEqual(res_rtl["panel_order"], [1, 0, 2])
        # Bubbles in Panel 1 read before bubbles in Panel 0
        self.assertEqual(res_rtl["bubble_order"], [10, 20, 30])

        # 2. Western / Manhwa LTR: Leftmost panel first, so Panel 0 -> Panel 1 -> Panel 2
        res_ltr = engine.determine_reading_order(panels, bubbles, reading_direction="ltr", is_webtoon=False)
        self.assertEqual(res_ltr["panel_order"], [0, 1, 2])
        self.assertEqual(res_ltr["bubble_order"], [20, 10, 30])

        # 3. Webtoon: Strictly top-to-bottom by ymin
        res_webtoon = engine.determine_reading_order(panels, bubbles, is_webtoon=True)
        self.assertTrue(res_webtoon["is_webtoon"])
        self.assertEqual(res_webtoon["panel_order"][-1], 2) # Bottom panel is last

    def test_composite_ocr_engine_fallback(self):
        """Roadmap Section 3: Primary PaddleOCR with RapidOCR Fallback."""
        img = np.ones((100, 300, 3), dtype=np.uint8) * 255
        cv2.putText(img, "TEST", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 3)

        # Direct extraction with composite engine (falls back to RapidOCR if Paddle is not present)
        results = composite_ocr_engine.extract_text(img)
        self.assertIsInstance(results, list)

        # Call syntax compatibility check: composite_ocr_engine(img)
        call_res, _ = composite_ocr_engine(img)
        self.assertIsInstance(call_res, list)

        # Test rotation voting
        rot_results, best_angle = composite_ocr_engine.extract_with_rotation_voting(img)
        self.assertIsInstance(rot_results, list)
        self.assertIn(best_angle, [0, 90, 270])

    def test_layout_api_endpoint(self):
        """Tests GET /api/chapters/{slug}/layout returns 404 for nonexistent chapter."""
        res = self.client.get("/api/chapters/non_existent_slug_12345/layout")
        self.assertEqual(res.status_code, 404)

if __name__ == "__main__":
    unittest.main()
