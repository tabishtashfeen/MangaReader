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

- [x] **Task 13: Phase 2 — Dialogue Intelligence**
  - [x] Implement `BubbleNode` dataclass and `BubbleFlowGraph` DAG in `backend/dialogue_engine.py`.
  - [x] Implement `DialogueReconstructor` for multi-bubble dialogue fusion (e.g. "I WILL" + "NEVER" + "FORGIVE YOU" -> "I WILL NEVER FORGIVE YOU").
  - [x] Implement `OCRCleanupLayer` with Azure OpenAI prompt structure, OpenAI fallback, and deterministic offline heuristic repair.
  - [x] Implement `SpeakerIdentifier` multi-modal attribution (contour bubble tail vectors, character proximity, vocatives, conversational turn tracking, confidence scores).
  - [x] Integrate `dialogue_engine` into `backend/speech_engine.py` pipeline, saving `dialogue_graph.json` per chapter.
  - [x] Expose `GET /api/chapters/{slug}/dialogue_graph`, `POST /api/dialogue/reconstruct`, `POST /api/dialogue/identify_speaker`, and `POST /api/dialogue/clean` in `backend/main.py`.
  - [x] Subtitle HUD speaker confidence badge and dialogue editor continuity tags in `frontend/index.html`, `frontend/app.js`, and `frontend/style.css`.
  - [x] Full automated test suite in `tests/test_phase2_dialogue_intelligence.py` (8 passing unit tests).

- [x] **Task 14: Phase 3 — Voice Intelligence**
  - [x] Implement `EmotionDetector` in `backend/voice_director.py` (canonical 7 emotions: `anger`, `fear`, `shock`, `joy`, `sadness`, `determination`, `neutral` + continuous intensity scoring 0.0 - 1.0).
  - [x] Implement `CharacterVoiceProfile` dataclass with normalization, alias resolution (`kokoro_m_1` -> `am_adam`), and `characters.json` persistence.
  - [x] Implement `ProsodyGenerator` with dynamic emotion speed/pitch modulation and punctuation pause modeling.
  - [x] Implement `KokoroVoiceDirector` with 6 director styles (`angry`, `sad`, `cheerful`, `whispering`, `shouting`, `narration`) and NumPy raw waveform DSP post-processing (saturation tanh soft-clipping, resampling pitch shift, whisper filter).
  - [x] Integrate Voice Director into `backend/kokoro_engine.py`, `backend/voice_registry.py`, `backend/speech_engine.py`, and `backend/main.py`.
  - [x] Expose `POST /api/voice/detect_emotion`, `POST /api/voice/prosody`, `GET /api/voice/director_styles`, `POST /api/voice/synthesize_directed`, `GET /api/characters/{name}/profile`, `POST /api/characters/{name}/profile`.
  - [x] Add Cinema Subtitle HUD emotion badge (`#speaker-emotion-badge`), bubble editor intensity/director tags, and Cast Studio pitch/speed sliders.
  - [x] Full automated test suite in `tests/test_phase3_voice_intelligence.py` (15 passing tests, 56/56 passing across repo).

- [x] **Task 15: Phase 4 — Cinematic Intelligence**
  - [x] Implement `SceneClassifier` in `backend/cinematic_engine.py` (6 canonical scenes: `battle`, `forest`, `dungeon`, `church`, `royal_hall`, `slice_of_life` + confidence scoring + temporal hysteresis).
  - [x] Implement `DirectorAI` in `backend/cinematic_engine.py` (generating `camera_style`, `zoom_scale`, `shake`, `shake_duration_ms`, `music_mood`, `vfx_mode`, and `settle_time_ms`).
  - [x] Implement `DynamicFocusSystem` in `backend/cinematic_engine.py` (bounding target calculation, rack-focus cutout geometry, distance-delta travel timing).
  - [x] Integrate Cinematic Engine into `backend/motion_engine.py` and `backend/speech_engine.py` (enriching timeline items with `scene`, `music_mood`, `camera_style`, and `director_cut`).
  - [x] Expose `POST /api/cinematic/classify_scene`, `POST /api/cinematic/direct`, and `POST /api/cinematic/camera_keyframe` in `backend/main.py`.
  - [x] Add procedural `slice_of_life` ambience and `setMusicMood()` in `frontend/audio_manager.js`.
  - [x] Implement Voice-Synchronized Camera protocol (`Move Camera -> Settle -> Speak`) and camera style CSS classes in `frontend/app.js` and `frontend/style.css`.
  - [x] Add Scene Mood Badge (`#scene-mood-badge`) in `frontend/index.html` Subtitle HUD with tailored glows.
  - [x] Full automated test suite in `tests/test_phase4_cinematic_intelligence.py` (20 passing tests, 76/76 passing across repo).

- [x] **Task 16: Phase 5 — Audio Director**
  - [x] Implement `AudioMixerConfig` and `AmbiencePreset` in `backend/audio_director.py` (5-channel gain graph: master, voice, bgm, ambience, sfx + dynamic ducking calculations + settings persistence).
  - [x] Add 6 canonical scene ambience soundscape presets (Church choir formants, Forest wind & FM birds, Cavern echoes, War drums, Chamber strings, Acoustic warmth).
  - [x] Expose `GET /api/audio/mixer`, `POST /api/audio/mixer`, `GET /api/audio/ambience_presets`, and `GET /api/audio/ambience_presets/{scene}` in `backend/main.py`.
  - [x] Refactor `frontend/audio_manager.js` into discrete 5-channel gain tree (`masterGain`, `voiceGain`, `bgmGain`, `ambienceGain`, `sfxGain`).
  - [x] Implement procedural scene ambience engine with dual-formant choir filters, FM bird calls, sub-cavern echoes, and war drums.
  - [x] Implement concurrent 2-bus dynamic ducking attenuating BGM and Ambience during speech with smooth 120ms attack and 400ms release ramps.
  - [x] Add Studio 5-Channel Audio Mixer Modal (`#modal-audio-mixer`) and open button (`#btn-open-audio-mixer`) in `frontend/index.html`.
  - [x] Style mixer console with vertical faders, gradient VU meters, channel badges, and ducking controls in `frontend/style.css`.
  - [x] Wire mixer controls, fader events, mutes, ducking sliders, and backend persistence in `frontend/app.js`.
  - [x] Full automated test suite in `tests/test_phase5_audio_director.py` (17 passing tests, 93/93 passing across repo).

- [x] **Task 17: Phase 6 — Premium Features**
  - [x] Implement `VoiceCloner` and `VoiceCloneProfile` in `backend/voice_cloner.py` with zero-shot reference sample management, clone profile registry, and hybrid neural fallback to Kokoro/Edge-TTS.
  - [x] Implement `NarratorEngine` and `NarratorExpansion` in `backend/narrator_engine.py` with dynamic contextual framing across canonical scenes and emotions, and dual-voice audiobook synthesis.
  - [x] Implement `UserPreferences` and `PreferencesManager` in `backend/preferences.py` persisting reading speed, camera zoom, favorite characters, and audio levels to `data/settings.json`.
  - [x] Expose Phase 6 REST API endpoints in `backend/main.py`: `/api/voice/clones/*`, `/api/narrator/*`, `/api/user/preferences`, `/api/user/favorites/*`.
  - [x] Add F5-TTS Voice Clone Studio Modal (`#modal-voice-clone`) and reader navbar launcher (`#btn-open-voice-clone`) in `frontend/index.html`.
  - [x] Add Cinema Subtitle HUD Narrator Mode cycle toggle (`#btn-toggle-narrator-mode`) and narrative framing prose container (`#narrator-framing-text`).
  - [x] Add Personalized Reading controls (Reading Speed slider, Camera Zoom slider, Narrator Mode select, Favorite Cast chips) in Settings popover.
  - [x] Add interactive Favorite Star button (`#btn-favorite-active-speaker`) on active speaker card with golden glow (`⭐`).
  - [x] Wire all Phase 6 controls, clone file uploads, auditions, favorite toggles, and speed/zoom synchronization in `frontend/app.js` and `frontend/style.css`.
  - [x] Full automated test suite in `tests/test_phase6_premium_features.py` (19 passing tests, 112/112 passing across repo).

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
| /api/settings | GET | Get app settings + Kokoro status + user preferences |
| /api/settings | POST | Update settings and synchronized user preferences |
| /api/kokoro/status | GET | Kokoro model status and readiness |
| /api/kokoro/download | POST | Trigger Kokoro weight download in background |
| /api/voice/clones | GET | List all voice clone profiles and engine readiness status |
| /api/voice/clones | POST | Register or update custom voice clone profile |
| /api/voice/clones/{id} | GET | Retrieve single voice clone profile by ID |
| /api/voice/clones/{id} | DELETE | Delete voice clone profile and reference sample |
| /api/voice/clones/upload_sample | POST | Upload audio sample file and register clone profile |
| /api/voice/clones/{id}/synthesize | POST | Synthesize speech using clone profile |
| /api/voice/clones/{id}/assign | POST | Assign clone profile to character in series cast |
| /api/narrator/expand | POST | Transform dialogue into third-person cinematic prose |
| /api/narrator/settings | GET | Get active narrator mode settings |
| /api/narrator/settings | POST | Update narrator mode (off, subtitles_only, full_audio) |
| /api/narrator/synthesize_full | POST | Synthesize dual-voice audiobook narration audio |
| /api/user/preferences | GET | Get unified personalized user reading preferences |
| /api/user/preferences | POST | Update reading speed, zoom, narrator mode, audio levels |
| /api/user/favorites/{character} | POST | Toggle favorite status for a character |
| /api/user/favorites | GET | Retrieve all favorite characters with voice profiles |
| /api/audio/mixer | GET | Return 5-channel mixer levels, mute states, and ducking parameters |
| /api/audio/mixer | POST | Update 5-channel mixer levels, mute states, and ducking parameters |
| /api/audio/ambience_presets | GET | Return canonical scene ambience presets across all 6 scenes |
| /api/audio/ambience_presets/{scene} | GET | Return the soundscape preset for a specific scene |
| /api/chapters/{slug} | GET | Chapter data + reading_direction field injected |
| /api/chapters/{slug}/layout | GET | Panel, bubble, narration, sfx, and reading order layout |
| /api/chapters/{slug}/dialogue_graph | GET | BubbleFlowGraph (DAG nodes, reading order, continuity edges) |
| /api/dialogue/reconstruct | POST | Reconstruct and fuse split dialogue fragments |
| /api/dialogue/identify_speaker | POST | Multi-modal speaker attribution with confidence score |
| /api/dialogue/clean | POST | Clean OCR text via Azure OpenAI / OpenAI or offline repair |
| /api/voice/detect_emotion | POST | Detect 7 canonical emotions, continuous intensity score, and rationale |
| /api/voice/prosody | POST | Dynamic emotion speed/pitch shifts and punctuation pause timing |
| /api/voice/director_styles | GET | Kokoro Voice Director styles catalog with DSP specifications |
| /api/voice/synthesize_directed | POST | Synthesize directed speech with waveform DSP post-processing |
| /api/characters/{name}/profile | GET | Retrieve normalized character voice profile |
| /api/characters/{name}/profile | POST | Save normalized character voice profile |
| /api/cinematic/classify_scene | POST | Classify dialogue/page into 6 canonical scenes with confidence |
| /api/cinematic/direct | POST | Director AI cut with camera style, zoom, shake, and mood |
| /api/cinematic/camera_keyframe | POST | Dynamic focus camera keyframe with voice settle timing |
| /api/chapters/{slug}/bubble/update | POST | Update dialogue text, speaker, emotion, intensity, and re-synthesize |
| /api/chapters/{slug}/bubble/delete | POST | Delete bubble from timeline.json and re-index sequence |
| /api/series/{slug}/upload_chapter | POST | Upload .cbz/.zip archive to existing series |
| /api/series/{slug}/import_folder | POST | Import local directory of page images into series |
| /api/series/import_local | POST | Create new series and import initial chapter archive |
| /api/chapters/batch_download | POST | Batch queue chapter downloads with Kokoro TTS |
| /api/chapters/batch_download/status | GET | Status of active batch chapter download worker |





