# Motion Manga AI - Agent Guidelines & Mandatory Rules

## Mandatory Workspace Rule: Continuous Documentation Synchronization

> [!IMPORTANT]
> **MANDATORY RULE:** Whenever **ANYTHING** in this application is changed, modified, added, deleted, or refactored, the agent **MUST** update [HOW_IT_WORKS.md](file:///d:/Games/Research/HOW_IT_WORKS.md) to accurately reflect the changes.

### Applicable Scenarios:
1. **Backend & AI Engine Changes:**
   - Any modifications to endpoints in `backend/main.py`
   - Any changes to OCR extraction, bubble clustering, or reading direction in `backend/speech_engine.py` or `backend/ocr_cleaner.py`
   - Any changes to voice generation, Kokoro-82M ONNX, or Edge-TTS in `backend/kokoro_engine.py` or `backend/voice_registry.py`
   - Any camera, viewport, or motion changes in `backend/motion_engine.py`
   - Any scraping adjustments in `backend/scraper.py`
   - Any configuration or path updates in `backend/config.py`

2. **Frontend UI & Audio Changes:**
   - Any UI layout, modal, HUD, or markup changes in `frontend/index.html`
   - Any reader logic, keybinding, or playback changes in `frontend/app.js`
   - Any dashboard or series discovery updates in `frontend/dashboard.js`
   - Any Web Audio API, BGM, SFX, or audio ducking changes in `frontend/audio_manager.js`
   - Any 2.5D tilt parallax, speedline, or particle changes in `frontend/parallax_vfx.js`
   - Any progress widget changes in `frontend/progress_manager.js`
   - Any CSS tokens, glassmorphism, or theme changes in `frontend/style.css`

3. **Data Schemas & Configurations:**
   - Any changes to JSON data structures (`series_collection.json`, `chapter.json`, `timeline.json`, `characters.json`, `settings.json`)

4. **Environment & Testing:**
   - Any modifications to startup scripts (`run.bat`), virtual environment dependencies, or tests in `tests/`

### Rule Execution Procedure:
1. Complete the requested coding, refactoring, or design changes.
2. Open and inspect [HOW_IT_WORKS.md](file:///d:/Games/Research/HOW_IT_WORKS.md).
3. Update all affected sections (Architecture Diagrams, Workflow Descriptions, Component Tables, API Endpoint Tables, Data Schemas, or Keybinding Tables).
4. Verify that no documentation is left stale or conflicting.
5. Only then finalize and respond to the user.
