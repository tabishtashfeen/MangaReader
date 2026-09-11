import io
import json
import shutil
import zipfile
import unittest
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
from backend.main import app
from backend.config import get_series_dir, get_series_chapters_dir, get_series_collection, save_series_collection, get_active_series

def create_mock_cbz_bytes() -> bytes:
    """Creates an in-memory zip archive containing 2 test image pages."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        # Create page 1
        im1 = Image.new("RGB", (100, 150), color="blue")
        b1 = io.BytesIO()
        im1.save(b1, format="JPEG")
        zf.writestr("page_001.jpg", b1.getvalue())

        # Create page 2
        im2 = Image.new("RGB", (100, 150), color="red")
        b2 = io.BytesIO()
        im2.save(b2, format="JPEG")
        zf.writestr("page_002.jpg", b2.getvalue())

    buf.seek(0)
    return buf.getvalue()

class TestLocalImport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        active = get_active_series()
        cls.series_slug = active.get("slug", "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge")
        cls.test_ch_slug = f"{cls.series_slug}_test_upload_ch"
        cls.created_series_slug = "Test_Custom_Local_Manga"

    @classmethod
    def tearDownClass(cls):
        # Cleanup uploaded chapter
        active = get_active_series()
        s_slug = active.get("slug", "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge")
        ch_dir = get_series_chapters_dir(s_slug) / f"{s_slug}_Test_Upload_Ch"
        if ch_dir.exists():
            shutil.rmtree(ch_dir, ignore_errors=True)

        # Cleanup created series
        created_dir = get_series_dir("Test_Custom_Local_Manga")
        if created_dir.exists():
            shutil.rmtree(created_dir, ignore_errors=True)

        col = [s for s in get_series_collection() if s.get("slug") != "Test_Custom_Local_Manga"]
        save_series_collection(col)

    def setUp(self):
        col = [s for s in get_series_collection() if s.get("slug") != self.created_series_slug]
        save_series_collection(col)
        created_dir = get_series_dir(self.created_series_slug)
        if created_dir.exists():
            shutil.rmtree(created_dir, ignore_errors=True)

    def test_upload_chapter_to_existing_series(self):
        cbz_data = create_mock_cbz_bytes()
        res = self.client.post(
            f"/api/series/{self.series_slug}/upload_chapter",
            data={"chapter_title": "Test Upload Ch", "process_speech": False},
            files={"file": ("comic.cbz", cbz_data, "application/octet-stream")}
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["total_pages"], 2)
        self.assertEqual(data["chapter_slug"].lower(), self.test_ch_slug.lower())

        # Verify chapter directory and chapter.json
        ch_dir = get_series_chapters_dir(self.series_slug) / data["chapter_slug"]
        self.assertTrue((ch_dir / "chapter.json").exists())
        with open(ch_dir / "chapter.json", "r", encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual(meta["total_pages"], 2)
        self.assertEqual(len(meta["pages"]), 2)
        self.assertTrue((ch_dir / "pages" / "page_001.jpg").exists())

    def test_import_local_new_series(self):
        cbz_data = create_mock_cbz_bytes()
        res = self.client.post(
            "/api/series/import_local",
            data={
                "title": "Test Custom Local Manga",
                "series_type": "manhwa",
                "reading_direction": "ltr",
                "chapter_title": "Prologue",
                "process_speech": False
            },
            files={"file": ("prologue.zip", cbz_data, "application/zip")}
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["series"]["title"], "Test Custom Local Manga")
        self.assertEqual(data["series"]["reading_direction"], "ltr")
        self.assertEqual(data["total_pages"], 2)

        # Verify series folder exists
        s_dir = get_series_dir(self.created_series_slug)
        self.assertTrue(s_dir.exists())
        self.assertTrue((s_dir / "cover.jpg").exists())

if __name__ == "__main__":
    unittest.main()
