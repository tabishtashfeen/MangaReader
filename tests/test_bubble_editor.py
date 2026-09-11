import json
import shutil
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from backend.main import app
from backend.config import get_series_chapters_dir, get_active_series

class TestBubbleEditor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        active = get_active_series()
        cls.series_slug = active.get("slug", "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge")
        cls.test_ch_slug = f"{cls.series_slug}_test_bubble_ch"
        cls.ch_dir = get_series_chapters_dir(cls.series_slug) / cls.test_ch_slug
        cls.ch_dir.mkdir(parents=True, exist_ok=True)

        # Create mock chapter.json and timeline.json
        meta = {
            "slug": cls.test_ch_slug,
            "title": "Test Bubble Chapter",
            "read_url": "",
            "downloaded_at": 123456,
            "total_pages": 1,
            "pages": [{"index": 1, "filename": "page_001.jpg", "rel_path": "", "url": "", "width": 800, "height": 1200}]
        }
        with open(cls.ch_dir / "chapter.json", "w", encoding="utf-8") as f:
            json.dump(meta, f)

        timeline = {
            "slug": cls.test_ch_slug,
            "reading_direction": "rtl",
            "total_dialogues": 2,
            "timeline": [
                {
                    "id": f"{cls.test_ch_slug}_p01_b01",
                    "page_index": 1,
                    "panel_index": 1,
                    "reading_order": 1,
                    "text": "Initial dialogue test one.",
                    "speaker": "Narrator",
                    "voice": "am_michael",
                    "emotion": "neutral",
                    "style": "neutral",
                    "text_type": "dialogue",
                    "confidence": 0.98,
                    "confidence_level": "high",
                    "confidence_color": "#10b981",
                    "orientation": "horizontal",
                    "bbox": [0.1, 0.1, 0.4, 0.2],
                    "panel_bbox": [0.05, 0.05, 0.5, 0.3],
                    "audio_url": "/api/static/audio/test1.wav",
                    "audio_duration": 2.0
                },
                {
                    "id": f"{cls.test_ch_slug}_p01_b02",
                    "page_index": 1,
                    "panel_index": 2,
                    "reading_order": 2,
                    "text": "Second dialogue line.",
                    "speaker": "Elma",
                    "voice": "am_adam",
                    "emotion": "excited",
                    "style": "cheerful",
                    "text_type": "dialogue",
                    "confidence": 0.95,
                    "confidence_level": "high",
                    "confidence_color": "#10b981",
                    "orientation": "horizontal",
                    "bbox": [0.5, 0.5, 0.4, 0.2],
                    "panel_bbox": [0.4, 0.4, 0.5, 0.3],
                    "audio_url": "/api/static/audio/test2.wav",
                    "audio_duration": 1.5
                }
            ]
        }
        with open(cls.ch_dir / "timeline.json", "w", encoding="utf-8") as f:
            json.dump(timeline, f)

    @classmethod
    def tearDownClass(cls):
        if cls.ch_dir.exists():
            shutil.rmtree(cls.ch_dir, ignore_errors=True)

    def test_update_bubble_text_and_speaker(self):
        bubble_id = f"{self.test_ch_slug}_p01_b01"
        res = self.client.post(
            f"/api/chapters/{self.test_ch_slug}/bubble/update",
            json={
                "bubble_id": bubble_id,
                "text": "Corrected dialogue line with updated text!",
                "speaker": "Elma",
                "emotion": "solemn",
                "resynthesize_audio": False
            }
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["bubble"]["text"], "Corrected dialogue line with updated text!")
        self.assertEqual(data["bubble"]["speaker"], "Elma")
        self.assertEqual(data["bubble"]["emotion"], "solemn")

        # Verify on disk
        with open(self.ch_dir / "timeline.json", "r", encoding="utf-8") as f:
            disk_tl = json.load(f)
        b = [x for x in disk_tl["timeline"] if x["id"] == bubble_id][0]
        self.assertEqual(b["text"], "Corrected dialogue line with updated text!")
        self.assertEqual(b["speaker"], "Elma")

    def test_update_bubble_validation(self):
        # Empty text should fail with 400
        res = self.client.post(
            f"/api/chapters/{self.test_ch_slug}/bubble/update",
            json={
                "bubble_id": f"{self.test_ch_slug}_p01_b01",
                "text": "   ",
                "resynthesize_audio": False
            }
        )
        self.assertEqual(res.status_code, 400)

        # Nonexistent bubble should fail with 404
        res = self.client.post(
            f"/api/chapters/{self.test_ch_slug}/bubble/update",
            json={
                "bubble_id": "nonexistent_bubble_999",
                "text": "Valid text",
                "resynthesize_audio": False
            }
        )
        self.assertEqual(res.status_code, 404)

    def test_delete_bubble(self):
        bubble_id = f"{self.test_ch_slug}_p01_b02"
        res = self.client.post(
            f"/api/chapters/{self.test_ch_slug}/bubble/delete",
            json={"bubble_id": bubble_id}
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["remaining_count"], 1)

        # Verify on disk
        with open(self.ch_dir / "timeline.json", "r", encoding="utf-8") as f:
            disk_tl = json.load(f)
        self.assertEqual(len(disk_tl["timeline"]), 1)
        self.assertEqual(disk_tl["timeline"][0]["reading_order"], 1)

if __name__ == "__main__":
    unittest.main()
