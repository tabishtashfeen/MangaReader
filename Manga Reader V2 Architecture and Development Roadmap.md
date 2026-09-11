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

# Phase 1 — Manga Understanding

Goal:

Create reliable manga understanding.

Estimated Completion:

2–4 weeks

---

## 1. Layout Detection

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

## 2. Reading Order Engine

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

## 3. PaddleOCR Integration

Primary OCR:

```text
PaddleOCR
```

Features:

- GPU acceleration
- Orientation detection
- Mixed-language support
- Vertical text support

---

## 4. Vertical Text Processing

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

## 5. Character-Level Reconstruction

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

✓ Reliable OCR

✓ Reading order

✓ Vertical text support

✓ Layout detection

---

# Phase 2 — Dialogue Intelligence

Goal:

Convert OCR output into clean dialogue.

Estimated Completion:

2–3 weeks

---

## 6. Dialogue Reconstruction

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

## 7. OCR Cleanup Layer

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

## 8. Bubble Flow Graph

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

## 9. Speaker Identification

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

✓ Clean dialogue

✓ Better OCR quality

✓ Speaker assignment

✓ Dialogue graph

---

# Phase 3 — Voice Intelligence

Goal:

Leverage Kokoro to make characters sound alive.

Estimated Completion:

2–3 weeks

---

## 10. Emotion Detection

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

## 11. Character Voice Profiles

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

## 12. Prosody Generation

Feed dynamic pacing and emotional markers into Kokoro to ensure natural delivery, matching the intensity of the scene and the detected emotion.

---

## 13. Kokoro Voice Director

Manage audio synthesis natively:

- Angry
- Sad
- Cheerful
- Whispering
- Shouting
- Narration styles

---

## Deliverables

✓ Human-like speech

✓ Emotional delivery

✓ Character consistency

✓ Native Kokoro integration

---

# Phase 4 — Cinematic Intelligence

Goal:

Make the reader feel directed.

Estimated Completion:

3–4 weeks

---

## 14. Scene Classification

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

## 15. Director AI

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

## 16. Dynamic Focus System

Add:

- Focus blur
- Cinematic zoom
- Camera settle timing

---

## 17. Voice-Synchronized Camera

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

✓ Cinematic presentation

✓ Dynamic camera

✓ Better immersion

---

# Phase 5 — Audio Director

Goal:

Adaptive soundtrack and ambience.

Estimated Completion:

2 weeks

---

## 18. Scene-Based Ambience

Examples:

```text
Church
→ Choir

Forest
→ Wind + Birds

Dungeon
→ Echoes

Battle
→ Drums + Impacts
```

---

## 19. Audio Mixing Engine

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
Lower music
↓
Restore after speech
```

---

## Deliverables

✓ Dynamic ambience

✓ Combat SFX

✓ Scene-aware sound

---

# Phase 6 — Premium Features

Goal:

Create a next-generation motion comic platform.

Estimated Completion:

Ongoing

---

## 20. F5-TTS Voice Cloning

Evaluate and implement premium cloning for ultra-accurate character voices.

---

## 21. AI Narrator Mode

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

---

## 22. Personalized Reading Experience

Store:

```json
{
  "preferred_speed": 1.1,
  "favorite_characters": [],
  "preferred_zoom": 1.4
}
```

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