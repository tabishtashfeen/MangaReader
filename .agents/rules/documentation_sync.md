---
description: Mandatory documentation synchronization rule for Motion Manga AI
globs: **/*
alwaysApply: true
---

# Documentation Synchronization Rule

## Mandatory Policy: Always Keep `HOW_IT_WORKS.md` Updated

Whenever **ANY** modification, addition, deletion, or refactor occurs across this codebase, the agent **MUST** update [HOW_IT_WORKS.md](file:///d:/Games/Research/HOW_IT_WORKS.md) before concluding the task.

### Scope of Changes Requiring Documentation Updates:
1. **Backend Modifications:**
   - Any new or updated FastAPI endpoints in `backend/main.py`.
   - Any modifications to OCR processing, bubble clustering, or reading direction logic in `backend/speech_engine.py` or `backend/ocr_cleaner.py`.
   - Any updates to speech synthesis, Kokoro-82M ONNX, or Edge-TTS logic in `backend/kokoro_engine.py` or `backend/voice_registry.py`.
   - Any adjustments to camera transforms or motion effects in `backend/motion_engine.py`.
   - Any changes to manga scraping or download pipelines in `backend/scraper.py`.
   - Any changes to filesystem paths, series collection, or configuration in `backend/config.py`.

2. **Frontend Modifications:**
   - Any changes to reader playback flow, timeline controls, keybindings, or themes in `frontend/app.js` or `frontend/index.html`.
   - Any changes to library/dashboard views, series cards, or forms in `frontend/dashboard.js`.
   - Any updates to Web Audio procedural BGM synthesis, audio ducking, or sound effects in `frontend/audio_manager.js`.
   - Any changes to 2.5D tilt parallax, canvas speedlines, or particle VFX in `frontend/parallax_vfx.js`.
   - Any changes to download and TTS progress tracking in `frontend/progress_manager.js`.
   - Any design system, CSS token, or theme changes in `frontend/style.css`.

3. **Data Models & Schemas:**
   - Any changes to JSON schemas (`series_collection.json`, `chapter.json`, `timeline.json`, `characters.json`, `settings.json`).

4. **Environment, Scripts & Dependencies:**
   - Any updates to `run.bat`, Python dependencies, models, or testing scripts in `tests/`.

### Enforcement Checklist for Every Task:
- [ ] Have you modified any code, styles, endpoints, or data?
- [ ] If YES, review [HOW_IT_WORKS.md](file:///d:/Games/Research/HOW_IT_WORKS.md) and update all relevant sections (Architecture, Workflows, Component Tables, API Reference, Keybindings, or Schemas).
- [ ] Verify that no references or descriptions in [HOW_IT_WORKS.md](file:///d:/Games/Research/HOW_IT_WORKS.md) are obsolete or inaccurate.
- [ ] Do not conclude the user turn without ensuring this synchronization is complete.
