---
name: browser-ui-tester
description: >-
  Automates end-to-end browser testing, DOM inspection, UI validation, and user flow
  verification for the Motion Manga web application. Use when testing reader interactions,
  verifying HUD controls, auditing visual responsiveness, or diagnosing client-side errors.
---

# Browser UI Tester Skill

A runbook for performing UI audits, DOM verification, and end-to-end testing using browser subagents and automated browser workflows.

## Prerequisites

1. Ensure the local server is running on `http://127.0.0.1:8000`:
   ```powershell
   .\run.bat
   ```
2. Verify that `http://127.0.0.1:8000` is reachable and returns HTTP 200.

## Test Procedures

### 1. Reader Navigation & Keybinding Test
*   Navigate to `http://127.0.0.1:8000`.
*   Verify the reader canvas or page container (`#reader-view` or `#viewport`) is visible and loaded.
*   Simulate key presses (`ArrowRight`, `Space`) or click the Next button to advance panels.
*   Verify that panel index updates in the HUD indicators.

### 2. Audio & Subtitle Sync Verification
*   Open a chapter containing voiced dialogue.
*   Trigger playback and inspect the audio player element (`#audio-player` or `AudioManager`).
*   Verify subtitle text container updates with the current dialogue line.
*   Confirm no 404 errors occur when loading audio assets from `/api/static/audio/`.

### 3. Dashboard & Series Switcher Test
*   Click the library / series selector button to open the dashboard modal.
*   Verify series cards render with titles and cover images.
*   Switch to a different series and ensure the chapter list and reader reload accordingly.

### 4. Responsive & Dark Mode Visual Check
*   Resize the browser window to mobile dimensions (375x812) and ultra-wide (1920x1080).
*   Verify HUD controls do not overlap dialogue or crop reading content.
*   Confirm background contrast and glassmorphic panels retain readability.
