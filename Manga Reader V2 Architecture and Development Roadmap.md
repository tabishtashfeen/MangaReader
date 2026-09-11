# Manga Reader V2 — Architecture & Development Roadmap

## Vision

Transform the application from:

> Manga Reader + OCR + TTS

into:

> AI-Powered Cinematic Motion Comic Platform

The system should automatically:

- Understand manga pages
- Detect reading order
- Handle vertical text
- Identify speakers
- Detect emotions
- Generate expressive voice acting
- Create cinematic camera movement
- Generate adaptive ambience and sound effects
- Deliver a motion-comic style reading experience

---

# Core Technology Stack

## Backend

```text
Python 3.11+
FastAPI
Pydantic
Aiofiles
HTTPX
```

---

## OCR & Computer Vision

### Primary OCR

```text
PaddleOCR
```

Reason:

- Excellent GPU support
- Better vertical text handling
- Better multilingual support
- Better orientation detection
- Strong layout analysis

---

### Secondary OCR (Fallback)

```text
RapidOCR
```

Use only when:

- PaddleOCR confidence is low
- Quick validation is needed
- Running on lower-end hardware

---

### Computer Vision

```text
OpenCV
Ultralytics YOLO
```

Used for:

- Panel detection
- Speech bubble detection
- Narration box detection
- SFX detection
- Character detection

---

## AI Layer

```text
Azure OpenAI
```

Used for:

- OCR cleanup
- Reading-order validation
- Dialogue reconstruction
- Emotion detection
- Narration generation
- Scene classification

---

## TTS Layer

### Primary Engine

```text
Kokoro TTS
```

Benefits:

- Already integrated
- Highly natural, character-driven voices
- Excellent prosody and emotion handling

---

### Future Premium Upgrade

```text
F5-TTS
```

for:

- Voice cloning
- Ultra-realistic speech
- Character-specific voices

---

# Final Architecture

```text
Manga Page
    ↓
Layout Analysis
    ↓
Reading Order Engine
    ↓
OCR Engine
    ↓
Vertical Text Handler
    ↓
Dialogue Reconstruction
    ↓
Speaker Detection
    ↓
LLM Cleanup
    ↓
Emotion Detection
    ↓
Scene Classification
    ↓
Director AI
    ↓
Prosody Generation
    ↓
Kokoro Voice Director
    ↓
Audio Director
    ↓
Cinema Renderer
```

---

# Phase 1 — Manga Understanding (COMPLETED ✅)

Goal:

Create reliable manga understanding.

Status:

**COMPLETED** (Implemented in `backend/layout_engine.py`, `backend/reading_order_engine.py`, `backend/ocr_engine.py`, and `backend/ocr_cleaner.py`. Fully tested in `tests/test_phase1_manga_understanding.py`).

---

## 1. Layout Detection [DONE]

Detect:

- Panels
- Speech bubbles
- Narration boxes
- Sound effects

Technology:

```text
YOLO + OpenCV
```

Output:

```json
{
  "panels": [],
  "speech_bubbles": [],
  "narration_boxes": [],
  "sfx": []
}
```

---

## 2. Reading Order Engine [DONE]

Support:

### Manga

```text
Right → Left
Top → Bottom
```

### Webtoon

```text
Top → Bottom
```

Output:

```json
{
  "panel_order": [],
  "bubble_order": []
}
```

---

## 3. PaddleOCR Integration [DONE]

Primary OCR:

```text
PaddleOCR
```

Features:

- GPU acceleration
- Orientation detection
- Mixed-language support
- Vertical text support

Secondary OCR (Fallback):

```text
RapidOCR
```

Use only when:

- PaddleOCR confidence is low
- Quick validation is needed
- Running on lower-end hardware

---

## 4. Vertical Text Processing [DONE]

Detect:

```python
if height > width * 1.8:
    vertical_text = True
```

Run OCR:

```text
Original
90°
270°
```

Choose highest-confidence result.

---

## 5. Character-Level Reconstruction [DONE]

Convert:

```text
W
H
A
T
?
```

into:

```text
WHAT?
```

---

## Deliverables

- [x] Reliable OCR (PaddleOCR primary + RapidOCR fallback with 3-way rotation voting)
- [x] Reading order (Manga RTL tiers & Webtoon continuous ordering)
- [x] Vertical text support (height > width * 1.8 gate & multi-angle voting)
- [x] Layout detection (OpenCV panel, bubble, narration box, and SFX extraction + pluggable YOLO)

---

# Phase 2 — Dialogue Intelligence (COMPLETED ✅)

Goal:

Convert OCR output into clean dialogue.

Status:

**COMPLETED** (Implemented in `backend/dialogue_engine.py`, integrated into `backend/speech_engine.py` and `backend/main.py`, HUD integration in `frontend/app.js` & `frontend/index.html`. Fully tested in `tests/test_phase2_dialogue_intelligence.py`).

---

## 6. Dialogue Reconstruction [DONE]

Merge:

```text
Bubble A:
I WILL

Bubble B:
NEVER

Bubble C:
FORGIVE YOU
```

into:

```text
I WILL NEVER FORGIVE YOU
```

---

## 7. OCR Cleanup Layer [DONE]

Azure OpenAI prompt:

```text
Fix OCR mistakes.

Preserve meaning.

Do not rewrite.
```

Correct:

- Missing spaces
- OCR mistakes
- Broken punctuation
- Vertical ordering issues

---

## 8. Bubble Flow Graph [DONE]

Create:

```python
BubbleNode
 ├─ text
 ├─ position
 ├─ speaker
 ├─ order
 └─ confidence
```

Used for:

- Reading continuity
- Speaker tracking

---

## 9. Speaker Identification [DONE]

Determine speaker using:

- Bubble tails
- Nearby characters
- Previous dialogue
- Conversation context

Output:

```json
{
  "speaker": "Elma",
  "confidence": 0.92
}
```

---

## Deliverables

- [x] Clean dialogue (OCR cleanup layer with Azure OpenAI prompt & deterministic offline repair)
- [x] Better OCR quality (smashed word separation, punctuation repair, glyph confusions)
- [x] Speaker assignment (multi-modal attribution with bubble tails, character proximity, context, and confidence score)
- [x] Dialogue graph (BubbleNode DAG with reading flow, continuation, and turn transitions)

---

# Phase 3 — Voice Intelligence (COMPLETED ✅)

Goal:

Leverage Kokoro to make characters sound alive.

Status:

**COMPLETED** (Implemented in `backend/voice_director.py`, integrated into `backend/kokoro_engine.py`, `backend/voice_registry.py`, `backend/speech_engine.py`, `backend/main.py`, `frontend/app.js`, `frontend/index.html`, and `frontend/style.css`. Fully tested in `tests/test_phase3_voice_intelligence.py`).

---

## 10. Emotion Detection [DONE]

Detect:

```text
Anger
Fear
Shock
Joy
Sadness
Determination
Neutral
```

Output:

```json
{
  "emotion": "anger",
  "intensity": 0.85
}
```

---

## 11. Character Voice Profiles [DONE]

Example:

```json
{
  "voice_model": "kokoro_f_1",
  "pitch_shift": 1.1,
  "speed": 1.05,
  "confidence": 0.9
}
```

---

## 12. Prosody Generation [DONE]

Feed dynamic pacing and emotional markers into Kokoro to ensure natural delivery, matching the intensity of the scene and the detected emotion.

---

## 13. Kokoro Voice Director [DONE]

Manage audio synthesis natively:

- Angry
- Sad
- Cheerful
- Whispering
- Shouting
- Narration styles

---

## Deliverables

- [x] Human-like speech (Kokoro Voice Director with 6 stylistic directorships: Angry, Sad, Cheerful, Whispering, Shouting, Narration)
- [x] Emotional delivery (EmotionDetector: 7 canonical emotions & continuous intensity scoring 0.0-1.0)
- [x] Character consistency (CharacterVoiceProfile: voice_model, pitch_shift, speed, confidence)
- [x] Native Kokoro integration (Dynamic ProsodyGenerator & NumPy waveform DSP post-processing)

---

# Phase 4 — Cinematic Intelligence (COMPLETED ✅)

Goal:

Make the reader feel directed.

Status:

**COMPLETED** (Implemented in `backend/cinematic_engine.py`, integrated into `backend/motion_engine.py`, `backend/speech_engine.py`, `backend/main.py`, `frontend/audio_manager.js`, `frontend/app.js`, `frontend/index.html`, and `frontend/style.css`. Fully tested in `tests/test_phase4_cinematic_intelligence.py`).

---

## 14. Scene Classification [DONE]

Detect:

```text
Battle
Forest
Dungeon
Church
Royal Hall
Slice of Life
```

---

## 15. Director AI [DONE]

Input:

```json
{
  "scene": "battle",
  "emotion": "anger"
}
```

Output:

```json
{
  "camera": "fast_zoom",
  "shake": true,
  "music": "combat"
}
```

---

## 16. Dynamic Focus System [DONE]

Add:

- Focus blur
- Cinematic zoom
- Camera settle timing

---

## 17. Voice-Synchronized Camera [DONE]

Pipeline:

```text
Move Camera
↓
Settle
↓
Speak
```

instead of:

```text
Speak
↓
Move Camera
```

---

## Deliverables

- [x] Cinematic presentation (Scene classification across 6 canonical scenes: Battle, Forest, Dungeon, Church, Royal Hall, Slice of Life)
- [x] Dynamic camera (Director AI with fast_zoom, slow_pan, dramatic_dolly, whip_pan, establishing + dynamic zoom & screen shake)
- [x] Voice-Synchronized Camera (Choreographed pipeline: Move Camera -> Dynamic Settle -> Speak)
- [x] Dynamic focus system (Rack focus cutouts, safe padding bounds, and distance delta travel settle timing)

---

# Phase 5 — Audio Director (COMPLETED ✅)

Goal:

Adaptive soundtrack and ambience.

Status:

**COMPLETED** (Implemented in `backend/audio_director.py`, `frontend/audio_manager.js`, `frontend/index.html`, `frontend/style.css`, and `frontend/app.js`. Fully tested in `tests/test_phase5_audio_director.py`).

---

## 18. Scene-Based Ambience [DONE]

Examples:

```text
Church
→ Choir (Resonant dual-formant vocal vowels)

Forest
→ Wind + Birds (Pink noise gusts + FM bird calls)

Dungeon
→ Echoes (Cavern drone + resonant water droplets)

Battle
→ Drums + Impacts (Downward swept war drums + taiko pulses)
```

---

## 19. Audio Mixing Engine [DONE]

Channels:

```text
Voice
BGM
Ambience
Combat SFX
Master
```

Automatic ducking:

```text
Voice active
↓
Lower BGM & Ambience (-14dB / 25%)
↓
Restore after speech
```

---

## Deliverables

- [x] Dynamic ambience (Procedural soundscapes across all 6 scenes: Church choir, Forest wind/birds, Cavern echoes, War drums, Chamber strings, Acoustic warmth)
- [x] Combat SFX (Dedicated SFX bus with sword clash, shield slam, explosion, divine chime, and whoosh)
- [x] Scene-aware sound (Adaptive soundscape transitions with manual override selector)
- [x] Audio Mixing Engine (5 discrete buses: Master, Voice, BGM, Ambience, Combat SFX with studio fader console)
- [x] Automatic dynamic ducking (Concurrent BGM + Ambience attenuation during spoken dialogue with smooth linear ramps)


---

# Phase 6 — Premium Features (COMPLETED ✅)

Goal:

Create a next-generation motion comic platform.

Status:

**COMPLETED** (Implemented in `backend/voice_cloner.py`, `backend/narrator_engine.py`, `backend/preferences.py`, `backend/main.py`, `frontend/index.html`, `frontend/style.css`, and `frontend/app.js`. Fully tested in `tests/test_phase6_premium_features.py`).

---

## 20. F5-TTS Voice Cloning [DONE]

Evaluate and implement premium cloning for ultra-accurate character voices:
- Hybrid zero-shot adapter architecture with reference sample management (3–15s WAV/MP3 clips)
- Reference audio transcript alignment and fine-grained pitch/speed offsets
- Seamless neural fallback to conditioned Kokoro-82M / Edge-TTS for 100% offline stability and zero-GPU environments
- Studio modal UI (`#modal-voice-clone`) for audio clip recording/upload, audition playback, and cast assignments

---

## 21. AI Narrator Mode [DONE]

Convert:

```text
Edvan:
Leave immediately.
```

into:

```text
Lord Edvan's voice echoed through the hall.

"Leave immediately."
```

- Dynamic contextual framing engine generating third-person narrative prose tailored to active canonical scene (`battle`, `forest`, `dungeon`, `church`, `royal_hall`, `slice_of_life`) and character emotion/intensity
- 3 toggleable narrator reader modes: `off`, `subtitles_only`, and `full_audio`
- Dual-voice synthesis coordinator chaining narrator lead prose with character spoken dialogue

---

## 22. Personalized Reading Experience [DONE]

Store and synchronize user reading preferences:

```json
{
  "preferred_speed": 1.1,
  "favorite_characters": ["Elma", "Lucia"],
  "preferred_zoom": 1.4,
  "narrator_mode": "subtitles_only",
  "reading_direction": "rtl",
  "theme": "theme-midnight",
  "auto_advance": true,
  "auto_advance_delay": 3.0,
  "vfx_enabled": true,
  "audio_levels": {
    "master": 0.9,
    "voice": 1.0,
    "bgm": 0.4,
    "ambience": 0.5,
    "sfx": 0.7
  }
}
```

- Centralized `UserPreferences` schema persisted in `data/settings.json`
- Reader automatically applies `preferred_speed` to speech playback and `preferred_zoom` to camera framing
- Favorite characters highlighted with interactive golden star badges (`⭐`) across Subtitle HUD, popover chips, and Cast Studio

---

## Deliverables

- [x] Voice Cloning (F5-TTS architecture with reference sample registration, clone profile CRUD, and hybrid neural fallback)
- [x] AI Narrator Mode (Scene & emotion contextual prose expansion, HUD subtitle integration, dual-voice audiobook synthesis)
- [x] Personalized Reading Experience (Preferred speed, preferred zoom, favorite characters, and audio level persistence)

---

# High-ROI Development Priorities

With Kokoro already in place, Phase 3 (Voice Intelligence) becomes far more important than evaluating alternative TTS providers. The highest ROI work is now feeding the existing TTS engine with high-quality, contextual data.

**The critical path for natural, character-driven voices:**

1. **PaddleOCR + vertical text handling:** Ensures the base text is flawless.
2. **Reading-order reconstruction:** Ensures dialogue flows chronologically.
3. **Speaker detection:** Maps lines to the correct character voice profiles.
4. **Emotion detection:** Provides the necessary emotional context.
5. **Prosody generation feeding Kokoro:** Translates emotion and pacing into the final audio output.

---

# Success Criteria

The application should eventually achieve:

- Accurate manga understanding
- Natural reading order
- Reliable vertical text support
- Human-like voice acting driven by Kokoro
- Consistent character voices
- Adaptive scene audio
- Cinematic camera movement
- Motion-comic quality presentation

Final Outcome:

> An AI-powered cinematic manga reader that automatically transforms static manga pages into a voiced, directed, immersive motion-comic experience.