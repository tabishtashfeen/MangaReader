import unittest
import time
from pathlib import Path
import numpy as np
import cv2
from backend.ocr_engine import CompositeOCREngine, RapidOCREngine, composite_ocr_engine

class TestOCRPerformance(unittest.TestCase):
    def setUp(self):
        self.sample_page = Path(r"D:\Games\Research\data\series\The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge\chapters\The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge_1a\pages\page_001.jpg")
        self.assertTrue(self.sample_page.exists(), f"Sample page not found at {self.sample_page}")
        self.engine = CompositeOCREngine(default_engine="rapidocr")

    def test_default_engine_is_rapidocr(self):
        """Validates that CompositeOCREngine defaults to high-speed RapidOCR."""
        self.assertEqual(self.engine.default_engine, "rapidocr")

    def test_rapidocr_latency_sub_second(self):
        """Ensures that extracting text from a full manga page takes less than 1.0s (typically ~0.25-0.35s)."""
        # Warmup
        self.engine.extract_text(self.sample_page, silent=True)

        t0 = time.perf_counter()
        results = self.engine.extract_text(self.sample_page, silent=False)
        duration = time.perf_counter() - t0

        self.assertGreater(len(results), 0, "OCR should extract text items from the sample page")
        self.assertLess(duration, 1.0, f"OCR took {duration:.3f}s, which exceeds the 1.0s budget")
        self.assertIn("RapidOCR", self.engine.last_engine_used)
        self.assertGreater(self.engine.last_avg_confidence, 0.5)
        self.assertGreater(self.engine.last_duration_ms, 0)
        print(f"\n[Test] RapidOCR Performance Verified: {len(results)} items in {duration*1000:.1f}ms ({self.engine.last_engine_used})")

    def test_rotation_voting_speed(self):
        """Verifies that multi-angle rotation voting on a crop finishes fast using RapidOCR."""
        img = cv2.imread(str(self.sample_page))
        crop = img[100:300, 100:300]
        t0 = time.perf_counter()
        best_results, best_angle = self.engine.extract_with_rotation_voting(crop, engine="rapidocr")
        duration = time.perf_counter() - t0
        self.assertLess(duration, 2.0, f"Rotation voting took {duration:.3f}s")
        print(f"\n[Test] Rotation Voting Completed in {duration*1000:.1f}ms (angle: {best_angle}°)")

if __name__ == "__main__":
    unittest.main()
