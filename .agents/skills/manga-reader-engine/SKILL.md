---
name: manga-reader-engine
description: >-
  Manages, debugs, and enhances the Motion Manga AI server, OCR extraction pipeline,
  and Edge-TTS speech engine. Use when working on FastAPI backend endpoints,
  RapidOCR text detection, speech bubble parsing, voice registry assignments, or audio generation.
---

# Manga Reader Engine Skill

A specialized runbook for maintaining and extending the Motion Manga AI backend, OCR processing, and Edge-TTS voice synthesis engine.

## Architecture Overview

*   **Server Entry**: `backend/main.py` runs on FastAPI on `http://127.0.0.1:8000`. Started via `run.bat`.
*   **OCR Pipeline**: `backend/ocr_cleaner.py` uses `rapidocr-onnxruntime`, `pyspellchecker`, and `wordsegment` to extract text bubbles, calculate bounding boxes, and sanitize raw OCR noise.
*   **Speech Synthesis**: `backend/speech_engine.py` uses Microsoft `edge-tts` to generate dialogue audio saved in `data/audio/`.
*   **Voice Management**: `backend/voice_registry.py` stores character names and assigns distinct gender-appropriate or archetype-appropriate voices from `AVAILABLE_VOICES`.

## Common Workflows

### 1. Starting and Verifying the Server
The server runs locally via `run.bat` or directly with uvicorn:
```powershell
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
To check if the API is responding:
```powershell
curl http://127.0.0.1:8000/api/series
```

### 2. Tuning OCR Detection & Text Sanitization
*   OCR cleaning logic lives in `backend/ocr_cleaner.py`.
*   If OCR produces segmented or disjointed words, inspect `clean_ocr_text()` and ensure `wordsegment` rules do not split valid names or sound effects.
*   Filter out sound effects (SFX) that shouldn't be read aloud by adjusting the sound effect regex filters in `ocr_cleaner.py`.

### 3. Debugging Speech & Audio Generation
*   Generated audio files are saved under `data/audio/<series_slug>/<chapter_id>/`.
*   If audio fails to generate:
    *   Verify internet connectivity (required for `edge-tts` API requests).
    *   Inspect `backend/voice_registry.py` to confirm the selected voice identifier is in `AVAILABLE_VOICES`.
    *   Check for empty dialogue lines or illegal filename characters in speaker names.

### 4. Adding / Modifying API Endpoints
When modifying `backend/main.py`:
*   Ensure all new routes use standard FastAPI dependency injection and Pydantic models.
*   Preserve CORS settings and static asset mounts (`/api/static/series` and `/api/static/audio`).
