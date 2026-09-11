---
name: motion-manga-fx
description: >-
  Specializes in the frontend reader interface, parallax visual effects, camera zooms,
  particle animations, and dialogue audio synchronization. Use when modifying frontend/app.js,
  parallax_vfx.js, audio_manager.js, dashboard.js, or style.css.
---

# Motion Manga VFX & Frontend Skill

Runbook and implementation guide for frontend reader interactivity, cinematic parallax motion, audio playback synchronization, and responsive styling.

## Frontend Stack & File Map

*   **`frontend/index.html`**: Main HTML structure housing the reader viewport, panel stages, dialogue overlay subtitles, HUD controls, and dashboard modal.
*   **`frontend/style.css`**: Deep dark-mode aesthetic styling, glassmorphic HUD overlays, button hover states, and smooth CSS transitions.
*   **`frontend/app.js`**: Core state machine managing current chapter, active page/panel index, reading modes (Continuous vs Paged vs Cinematic Motion), and keyboard navigation.
*   **`frontend/parallax_vfx.js`**: Physics/mouse-driven camera shifts, panel pan-and-zoom keyframing, dynamic speedlines, and particle effects.
*   **`frontend/audio_manager.js`**: Audio queue manager that synchronizes voice clip playback with active dialogue bubbles and controls background ambient music.
*   **`frontend/dashboard.js`**: Library manager, series switcher modal, and voice assignment controls.

## Key Interactivity Patterns

### 1. Cinematic Panel Navigation & Zoom
*   Panel coordinates and bounding boxes are returned from the backend OCR/motion analysis.
*   `parallax_vfx.js` applies CSS 3D transforms (`translate3d`, `scale3d`) to focus smoothly on active panels.
*   Ensure transform origins match the bounding box center of the active dialogue bubble or panel.

### 2. Dialogue & Voice Synchronization
*   `audio_manager.js` listens for speech events. When a line starts playing:
    *   Highlight the matching dialogue bubble in the reader DOM.
    *   Display synchronized subtitles in the bottom HUD if enabled.
    *   Trigger automatic transition to the next panel upon audio completion in Auto-Play mode.

### 3. Keyboard Shortcuts & Accessibility
Standard keyboard controls supported:
*   `ArrowRight` / `KeyD` / `Space`: Next panel / page.
*   `ArrowLeft` / `KeyA`: Previous panel / page.
*   `KeyM`: Toggle audio mute.
*   `KeyF`: Toggle fullscreen mode.
*   `KeyP`: Toggle auto-play motion mode.
