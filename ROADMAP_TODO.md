# Motion Manga AI - Comprehensive Feature & Enhancement Roadmap

Tracked checklist for executing the Motion Manga AI upgrades.

---

## Master Todo List

- [x] **Task 1: Kokoro TTS Integration**
  - [x] Install kokoro-onnx and soundfile in virtual environment.
  - [x] Implement backend/kokoro_engine.py with ONNX runtime loader, voice registry, and fallback.
  - [x] Update backend/voice_registry.py to support engine selection with graceful fallback chain.
  - [x] Add /api/settings, /api/kokoro/status, /api/kokoro/download endpoints to backend/main.py.
  - [x] Add UI controls in Profile/Settings dropdown to choose active TTS engine.

- [x] **Task 2: Improve Vertical OCR**
  - [x] Enable RapidOCR(use_cls=True) in backend/speech_engine.py for angle detection.
  - [x] Enhance detect_bubble_orientation() in backend/ocr_cleaner.py for aspect ratios and CJK character flow.
  - [x] Upgrade reconstruct_vertical_lines() for single-char stacks, CJK joins, Latin reconstruction.
  - [x] Columnar sorting inside vertical bubbles in speech_engine.py.

- [x] **Task 3: Reading Direction (RTL Manga vs LTR Manhua/Manhwa)**
  - [x] Extended data/series_collection.json with reading_direction: rtl / ltr.
  - [x] backend/speech_engine.py reads reading_direction; sorts bubbles RTL or LTR.
  - [x] backend/main.py /api/chapters/{slug} injects reading_direction into JSON response.
  - [x] frontend/app.js loadChapter() auto-applies direction from API response.
  - [x] Keyboard nav: RTL swaps ArrowLeft/ArrowRight; A/D keys supported.
  - [x] Direction toggle button and Profile dropdown select wired up.

- [x] **Task 4: Fix Background Music (BGM)**
  - [x] Re-routed procedural oscillator nodes into bgmGain -> masterGain (fix disconnect bug).
  - [x] Calibrated oscillator gain from ~0.002 (-51dB) to 0.22-0.55 (-16dB) audible range.
  - [x] ensureContext() calls await ctx.resume() for browser autoplay policy compliance.
  - [x] BGM state persists in localStorage; toggleBGM() is async, returns new state.
  - [x] updateBgmUI() syncs button label, active class, and popover checkbox.

- [x] **Task 5: Enhance SFX Suite & Enable/Disable Toggle**
  - [x] Master sfxEnabled state with localStorage persistence.
  - [x] SFX Toggle button in navbar; keyboard shortcut S; toggleSFX() method.
  - [x] New SFX: playPageTurn(), playWhoosh(), playExplosion(), playMagicSparkle(), playHeartbeat().
  - [x] playPageTurn() triggers in jumpToDialogue() on page image change.
  - [x] Expanded SFX dispatch: explosion, whoosh, sparkle, heartbeat triggers in playDialogueAudio().

- [x] **Task 6: Toastr Notification System**
  - [x] ToastManager class in frontend/app.js with #toast-container in index.html.
  - [x] Glassmorphic toast cards with slide-in animation, colored borders, icons, progress bars.
  - [x] window.showToast(message, type, duration) for success / error / warning / info.
  - [x] Toasts wired: chapter load, voice audition, cast save, rebuild, BGM/SFX, themes, direction, crawler, series add/delete.

- [x] **Task 7: Multi-Theme Engine & Profile Settings Dropdown**
  - [x] 6 CSS themes: theme-midnight, theme-cyberpunk, theme-solar, theme-amethyst, theme-emerald, theme-crimson.
  - [x] Profile dropdown popover with theme swatches, TTS Engine, Reading Direction, audio toggles.
  - [x] Settings persisted in localStorage across sessions.
  - [x] applySavedTheme(), setTheme(), setReadingDirection(), setTtsEngine() helper methods.

- [x] **Task 8: Brand Logo & Visual Identity**
  - [x] AI-generated cinematic logo saved to frontend/assets/logo.png.
  - [x] Brand logo frame with pulsing glow animation (logoPulse keyframe).
  - [x] CSS added for brand-logo-frame, brand-logo-img.

- [x] **Task 9: UI / UX Overhaul**
  - [x] Glassmorphism profile popover with backdrop-filter blur.
  - [x] Direction toggle button with LTR active state color (emerald).
  - [x] SFX/BGM active state glowing buttons.
  - [x] Styled CSS toggle switches for SFX/BGM/Heatmap checkboxes.
  - [x] Popover slide-in keyframe animation.

- [x] **Task 10: Verification, End-to-End Testing & Documentation**
  - [x] Backend Python syntax: all backend files compile cleanly.
  - [x] JS syntax: app.js, dashboard.js, audio_manager.js pass node -c.
  - [x] Voice synthesis: Edge-TTS produces valid MP3 (214KB) for Narrator.
  - [x] Kokoro fallback confirmed: offline models fall back to Edge-TTS.
  - [x] OCR orientation: vertical/horizontal detection working for CJK and Latin.
  - [x] Automated integration suite: 26 unit tests passing across reader, download, and import pipelines.
  - [x] Live server verification: settings, voices, audition, and HTML markup validated.

- [x] **Task 11: In-Reader Dialogue & Bubble Editor (Manual OCR & Voice Overrides)**
  - [x] Backend `POST /api/chapters/{slug}/bubble/update` endpoint for text, speaker, emotion, and instant Kokoro re-synthesis.
  - [x] Backend `POST /api/chapters/{slug}/bubble/delete` endpoint for removing false-positive OCR bubbles.
  - [x] In-Reader `#btn-edit-active-dialogue` pencil button on Subtitle HUD.
  - [x] In-Reader Dialogue Editor Modal (`#modal-bubble-editor`) with text area, speaker dropdown, emotion select, and voice re-synthesis toggle.
  - [x] Hotkey `E` shortcut to pause playback and open the editor for the active dialogue panel.
  - [x] Immediate timeline updates, subtitle HUD refresh, and instant audio playback preview.
  - [x] Automated test suite in `tests/test_bubble_editor.py`.

- [x] **Task 12: Local Comic & Chapter Import (.CBZ, .ZIP & Directory)**
  - [x] Backend `POST /api/series/{slug}/upload_chapter` for extracting `.cbz`/`.zip` archives with natural sorting.
  - [x] Backend `POST /api/series/{slug}/import_folder` for importing local image directories directly.
  - [x] Backend `POST /api/series/import_local` for creating new series from local archive files.
  - [x] Dashboard hero action button `#btn-open-local-import`.
  - [x] Local Import Modal (`#modal-local-import`) with drag-and-drop dropzone, tab switching, and upload feedback.
  - [x] Automated test suite in `tests/test_local_import.py`.

---

## Key Binding Reference

| Key | Action |
|-----|--------|
| Space | Play / Pause |
| E | Open Dialogue Bubble Editor (Reader) |
| ArrowRight / D | Next (LTR) or Prev (RTL) |
| ArrowLeft / A | Prev (LTR) or Next (RTL) |
| ArrowDown / PageDown | Always next panel |
| ArrowUp / PageUp | Always prev panel |
| M | Mute / Unmute |
| B | Toggle BGM |
| S | Toggle SFX |
| F | Fullscreen |
| Escape | Close open modal or drawer |

---

## API Reference (New/Updated)

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/settings | GET | Get app settings + Kokoro status |
| /api/settings | POST | Update tts_engine, reading_direction, theme etc. |
| /api/kokoro/status | GET | Kokoro model status and readiness |
| /api/kokoro/download | POST | Trigger Kokoro weight download in background |
| /api/chapters/{slug} | GET | Chapter data + reading_direction field injected |
| /api/chapters/{slug}/bubble/update | POST | Update dialogue text, speaker, emotion, and re-synthesize audio |
| /api/chapters/{slug}/bubble/delete | POST | Delete bubble from timeline.json and re-index sequence |
| /api/series/{slug}/upload_chapter | POST | Upload .cbz/.zip archive to existing series |
| /api/series/{slug}/import_folder | POST | Import local directory of page images into series |
| /api/series/import_local | POST | Create new series and import initial chapter archive |
| /api/chapters/batch_download | POST | Batch queue chapter downloads with Kokoro TTS |
| /api/chapters/batch_download/status | GET | Status of active batch chapter download worker |

