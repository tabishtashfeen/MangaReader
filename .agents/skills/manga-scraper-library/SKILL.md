---
name: manga-scraper-library
description: >-
  Handles manga chapter downloading, multi-series metadata management, image asset
  organization, and data migrations. Use when working on backend/scraper.py,
  backend/migrate_data.py, series_collection.json, or adding new manga series.
---

# Manga Scraper & Library Management Skill

A guide for managing series catalogs, chapter downloads, web scraping, and directory organization for the Motion Manga AI platform.

## Storage Hierarchy

Manga data is organized in the `data/` directory:
```text
data/
├── series_collection.json            # Master registry of all series and active selection
├── series/
│   └── <series_slug>/
│       ├── metadata.json             # Series title, author, cover image, status
│       └── chapters/
│           ├── chapter_001/
│           │   ├── 001.jpg
│           │   ├── 002.jpg
│           │   └── ocr_cache.json    # Cached OCR bounding boxes and dialogue
│           └── chapter_002/
└── audio/
    └── <series_slug>/
        └── <chapter_id>/
            └── <speech_hash>.mp3     # Cached Edge-TTS clips
```

## Workflows

### 1. Ingesting / Scraping Chapters
*   `backend/scraper.py` handles sequential chapter crawling, image downloading, and header spoofing (`User-Agent`, `Referer`) to prevent CDN 403 blocks.
*   Downloaded images must be verified with `PIL.Image.open()` before saving to prevent corrupt/truncated files.
*   Files should be sequentially zero-padded (e.g., `001.jpg`, `002.jpg`) for deterministic sorting.

### 2. Updating Series Metadata
*   When a new series is added, update `data/series_collection.json` with its slug, display title, chapter count, and cover URL.
*   Ensure slug generation in `backend/config.py` uses alphanumeric hyphenation (`re.sub(r'[^a-zA-Z0-9]+', '-', title.lower()).strip('-')`).

### 3. Running Data Migrations
*   If migrating from single-series legacy layout (`data/chapters/`) to multi-series layout (`data/series/<slug>/chapters/`), run:
    ```powershell
    .\venv\Scripts\python.exe backend/migrate_data.py
    ```
*   Verify all paths in `series_collection.json` exist after migration.
