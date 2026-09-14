import unittest
from fastapi.testclient import TestClient
from backend.main import app, batch_download_worker

class TestBatchDownload(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        batch_download_worker["is_running"] = False
        batch_download_worker["completed_slugs"] = []
        batch_download_worker["failed_slugs"] = []
        batch_download_worker["queue"] = []

    def test_batch_download_status_endpoint(self):
        res = self.client.get("/api/chapters/batch_download/status")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("is_running", data)
        self.assertIn("completed_slugs", data)
        self.assertIn("queue", data)

    def test_batch_download_validation(self):
        # Empty chapter list should return 400
        res = self.client.post("/api/chapters/batch_download", json={"chapter_slugs": []})
        self.assertEqual(res.status_code, 400)

    from unittest.mock import patch

    @patch("backend.main.scraper.download_chapter")
    @patch("backend.main.speech_engine.generate_timeline_for_chapter")
    def test_batch_download_start_and_stop(self, mock_tts, mock_download):
        # Starting with dummy slugs
        res = self.client.post(
            "/api/chapters/batch_download",
            json={"chapter_slugs": ["test_ch_1", "test_ch_2"]}
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "started")
        self.assertEqual(data["total"], 2)

        # Stop worker
        stop_res = self.client.post("/api/chapters/batch_download/stop")
        self.assertEqual(stop_res.status_code, 200)
        stop_data = stop_res.json()
        self.assertEqual(stop_data["status"], "stopping")
        self.assertFalse(batch_download_worker["is_running"])

    def test_index_html_contains_chapter_download_modal(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.text
        self.assertIn('id="modal-chapter-download"', html)
        self.assertIn('id="chapter-dl-search-input"', html)
        self.assertIn('id="btn-dl-select-all"', html)
        self.assertIn('id="btn-dl-select-undownloaded"', html)
        self.assertIn('id="btn-confirm-chapter-download"', html)
        self.assertIn('id="chapter-dl-list"', html)

    def test_chapters_endpoint_includes_batch_worker(self):
        res = self.client.get("/api/chapters")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("batch_worker", data)
        self.assertIn("chapters", data)

if __name__ == "__main__":
    unittest.main()
