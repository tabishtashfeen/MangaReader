# Motion Manga AI - System Architecture & Technical Documentation

> **System Overview & Technical Reference**
> **File:** `HOW_IT_WORKS.md`
> **Maintainer Rule:** Any changes made to this repository (backend, frontend, OCR pipeline, voice engines, data models, or UX) must be immediately reflected in this document. See [AGENTS.md](file:///d:/Games/Research/AGENTS.md) and [.agents/rules/documentation_sync.md](file:///d:/Games/Research/.agents/rules/documentation_sync.md).

---

## Table of Contents

1. [Introduction & Purpose](#1-introduction--purpose)
2. [High-Level Architecture](#2-high-level-architecture)
3. [End-to-End Application Workflows](#3-end-to-end-application-workflows)
   - [3.1 Application Startup](#31-application-startup)
   - [3.2 Series Management & Discovery](#32-series-management--discovery)
   - [3.3 Chapter Download & Image Acquisition](#33-chapter-download--image-acquisition)
   - [3.4 RapidOCR, Bubble Clustering & Directional Ordering](#34-rapidocr-bubble-clustering--directional-ordering)
   - [3.5 Speaker Attribution & Emotion Classification](#35-speaker-attribution--emotion-classification)
   - [3.6 Neural Voice Synthesis (Kokoro-82M ONNX & Edge-TTS)](#36-neural-voice-synthesis-kokoro-82m-onnx--edge-tts)
   - [3.7 Kinetic Camera Keyframing (Motion Engine)](#37-kinetic-camera-keyframing-motion-engine)
   - [3.8 Cinema Motion Playback & Web Audio Soundscape](#38-cinema-motion-playback--web-audio-soundscape)
   - [3.9 Chapter Removal & Asset Resynchronization (Images, Timeline, Audio)](#39-chapter-removal--asset-resynchronization-images-timeline-audio)
   - [3.10 Series-Level Asset Resynchronization](#310-series-level-asset-resynchronization)
   - [3.11 In-Reader Dialogue & Bubble Editing (Manual OCR & Voice Overrides)](#311-in-reader-dialogue--bubble-editing-manual-ocr--voice-overrides)
   - [3.12 Local Comic & Chapter Import (.CBZ, .ZIP & Directory)](#312-local-comic--chapter-import-cbz-zip--directory)
4. [Backend Component Deep Dive](#4-backend-component-deep-dive)
5. [Frontend Component Deep Dive](#5-frontend-component-deep-dive)
6. [Data Storage & JSON Schemas](#6-data-storage--json-schemas)
7. [API Route Reference](#7-api-route-reference)
8. [Keybinding & Shortcut Reference](#8-keybinding--shortcut-reference)
9. [Design System & Theme Engine](#9-design-system--theme-engine)
10. [Maintenance, Testing & Rule Checklist](#10-maintenance-testing--rule-checklist)

---

## 1. Introduction & Purpose

**Motion Manga AI** is a local-first, AI-driven multimedia web reader and cinematic engine that converts static comic and manga pages into fully voiced, dynamically animated 2.5D motion manga experiences.

### Key Capabilities:
- **On-Device OCR & Bubble Clustering:** Scans manga pages with `RapidOCR` (ONNX Runtime, `use_cls=True`), grouping words into coherent speech bubbles and identifying text orientation (horizontal vs. vertical columnar CJK/Latin).
- **Direction-Aware Dialogue Flow:** Reads Japanese Manga (Right-to-Left, Top-to-Bottom) and Korean/Chinese Manhwa/Manhua (Left-to-Right, Top-to-Bottom).
- **Local Neural Speech Synthesis:** Integrates **Kokoro-82M ONNX** for offline neural voices, with an automatic fallback pipeline to Microsoft **Edge-TTS**.
- **Context-Aware Speaker Attribution & Emotion Detection:** Assigns dialogue to persistent character voice profiles (e.g., Protagonist, Heroine, Rival, Narrator, Priest, Lord Edvan) with emotion-guided prosody and Azure SSML expressions.
- **2.5D Kinetic Camera Engine:** Automatically generates camera pan and zoom trajectories targeting active speech bubbles with subtle Ken Burns drift, screen shake on impact, and dynamic rack focus.
- **Procedural Soundscape & Audio Mixer:** Generates real-time ambient fantasy background music (BGM) via the Web Audio API with automatic ducking during spoken lines, accompanied by a dedicated combat and scene sound effects (SFX) suite.

---

## 2. High-Level Architecture

The system operates as a client-server architecture with a **FastAPI** backend and a reactive, vanilla JavaScript/HTML5/CSS3 frontend.

```mermaid
graph TD
    User["User Web Browser"] <-->|REST API & Audio/Static Stream| Server["FastAPI Backend (Uvicorn :8000)"]

    subgraph Server_Internal["FastAPI Backend Services"]
        Router["main.py (Route Handler)"]
        Scraper["scraper.py (MangaFreak Downloader)"]
        SpeechEng["speech_engine.py (OCR & Timeline Orchestrator)"]
        VoiceReg["voice_registry.py (Voice Profiles & SSML)"]
        KokoroEng["kokoro_engine.py (Kokoro-82M ONNX)"]
        Cleaner["ocr_cleaner.py & ai_reviewer.py (Text Normalization)"]
        MotionEng["motion_engine.py (Camera Keyframes)"]
    end

    subgraph Data_Storage["Data Directory (data/)"]
        SeriesCol["series_collection.json"]
        Settings["settings.json"]
        SeriesDir["series/{slug}/"]
        ModelsDir["models/kokoro/"]
    end

    subgraph Client_Frontend["Frontend (frontend/)"]
        App["app.js (MotionMangaApp Controller)"]
        Dashboard["dashboard.js (Library & Discovery)"]
        AudioMgr["audio_manager.js (Web Audio BGM, SFX & Mixer)"]
        VFX["parallax_vfx.js (2.5D Tilt, Canvas Speedlines & Particles)"]
        Progress["progress_manager.js (Dual Download & TTS Tracker)"]
    end

    Router --> Scraper
    Router --> SpeechEng
    SpeechEng --> Cleaner
    SpeechEng --> VoiceReg
    SpeechEng --> MotionEng
    VoiceReg --> KokoroEng
    VoiceReg --> EdgeTTS["Edge-TTS (Fallback)"]
    Router --> Data_Storage
    User <--> Client_Frontend
```

---

## 3. End-to-End Application Workflows

### 3.1 Application Startup
1. Execution begins with `run.bat` (or executing `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload`).
2. Port `8000` is freed if occupied via PowerShell commands.
3. `backend.main` boots FastAPI, mounts static paths (`/static`, `/api/static/series`, `/api/static/audio`), initializes configuration directories (`data/series`, `data/audio`, `data/models`), and verifies Kokoro model weights.
4. User navigates to `http://127.0.0.1:8000` in the browser, loading `frontend/index.html`.

### 3.2 Series Management & Discovery
1. The app launches into **Page 1: Series Library & Dashboard** (`#page-dashboard`).
2. `dashboard.js` calls `GET /api/series` to retrieve all saved series from `data/series_collection.json`.
3. The user can add any manga, manhwa, or manhua URL (e.g. Mangafreak URLs) via the Hero input bar or the "+ Add Series" modal.
4. `POST /api/add_series` detects the series type (`manga` -> RTL, `manhwa`/`manhua` -> LTR), parses the slug and title, queries the total chapter count, creates `data/series/{slug}/`, and appends the entry to `series_collection.json`.
5. Clicking any series card launches **Page 2: Cinema Motion Reader** (`#page-reader`), setting the series as active via `POST /api/series/select`.

### 3.3 Chapter Download, Selection & Image Acquisition
1. **Interactive Dashboard Chapter Selection:**
   - On the Series Library dashboard, users can click the download icon button or the "Chapters Available" row on any series card to open the **Select Chapters to Download Modal** (`#modal-chapter-download`).
   - The modal retrieves the full chapter catalog for the series via `GET /api/chapters?slug={slug}`, showing live badges (`Downloaded ✓` with page count vs. `Available`), release dates, and direct action triggers.
   - Users can search for specific chapter numbers or titles in real time, filter by tabs (`All`, `Not Downloaded`, `Downloaded`), and use quick multi-selection shortcuts:
     - `Select All`: Selects all chapters under active search/filter.
     - `Select Un-downloaded`: Checks only chapters not yet stored locally.
     - `+ Next 5` / `+ Next 10`: Incremental batch selection of subsequent un-downloaded chapters.
     - `Clear`: Resets selection.
   - Each chapter row also includes a 1-click **Download** button for immediate single-chapter fetching, or a **Read** button to jump directly into the cinematic reader.
2. **Batch Downloader Execution (`POST /api/chapters/batch_download`):**
   - Clicking "Download Selected (N)" dispatches the chosen chapter slugs to the backend `run_batch_chapter_downloader` background worker.
   - `scraper.py` crawls and streams high-resolution page images to `data/series/{slug}/chapters/{slug}/pages/`, and saves metadata to `chapter.json`.
   - `speech_engine.py` immediately runs RapidOCR text scanning, bubble extraction, and Kokoro-82M ONNX neural speech synthesis for each downloaded chapter in sequence.
   - Real-time dual progress (page downloads + Kokoro TTS lines) is broadcasted through `download_progress` and rendered in the floating `progress_manager.js` HUD widget.
   - Once completed, `data/series_collection.json` and catalog caches are synchronized, and the dashboard progress bar updates automatically.
3. **Sequential & Single Chapter Download Options:**
   - Single chapters can also be triggered directly via `POST /api/chapters/{slug}/download`.
   - Full-series unattended sequential crawling remains accessible via the Sequential Crawler Drawer (`POST /api/sequential/start`).
4. **Resilient Catalog Fetching & Local Fallback:**
   - `fetch_chapter_list()` automatically follows 301/302 HTTP redirects with `follow_redirects=True`.
   - If the manga URL is non-HTTP (e.g. locally imported `.cbz`/`.zip` comic series without a web link) or network connectivity is unavailable, `_get_local_chapters_fallback()` scans the series' local directory (`data/series/{slug}/chapters/` and legacy `data/chapters/`), returning local chapters seamlessly without throwing 500 errors.


### 3.4 RapidOCR, Two-Tier Columnar Clustering & Directional Ordering
1. Once pages are on disk, `speech_engine.py` executes the advanced comic text detection and dialogue reconstruction pipeline:
1. **Upright Comic Scanning & Angle Handling:** RapidOCR operates with `use_cls=False`. Because manga pages are scanned in upright orientation, disabling angle classification eliminates 180° inversion hallucinations on stylized uppercase fonts (preventing errors such as inverted readings like `"ITOMSIH"` instead of `"THIS WORLD IS"` or `"WNI"` instead of `"IN MY"`).
2. **Pre-Cleaning & Manga Glyphs Repair (`clean_manga_ocr_text`):**
   - **Manga Glyph & Letter Confusions:** Normalizes fused or missing initial letters (`NMY` / `WNI` $\rightarrow$ `IN MY`, `ASI` / `ASITHE` $\rightarrow$ `AS THE`), strips noise glyphs wedged inside words (`THEfSAME` $\rightarrow$ `THE SAME`), and repairs bullet-to-question mark conversions in title logos (`MAGIC?WORLD` $\rightarrow$ `MAGIC WORLD` without stripping genuine sentence question marks like `me? Never`).
   - **Quotes & Angle Brackets Normalization:** Normalizes Japanese/CJK quote and bracket glyphs (`「」`, `『』`, `«»`, `‹›`, `《》` $\rightarrow$ `<>`, `〈〉` $\rightarrow$ `<>`, `【】` $\rightarrow$ `[]`, `″`, `‶`) into standard ASCII quotes and brackets.
   - **Quote & Bracket Boundary Spacing:** Automatically separates glued quotation marks and brackets from adjacent text (`"DEJAVU"IN` $\rightarrow$ `"DEJA VU" IN`, `THE<DIVINE` $\rightarrow$ `THE <DIVINE`, `CEREMONY>TODAY` $\rightarrow$ `CEREMONY> TODAY`, `ASTHE<MAGICWORLD>` $\rightarrow$ `AS THE <MAGIC WORLD>`), enabling intelligent downstream word segmentation.
   - **Quote De-Duplication:** Collapses doubled quotation marks (`""` $\rightarrow$ `"`, `''` $\rightarrow$ `'`) generated by OCR artifacts.
   - **Spurious Colon & Halftone Noise Elimination:** Halftone dot grids and speedlines often produce false colons between standard dialogue words. Rules automatically clean these (`THE:CASE` $\rightarrow$ `THE CASE`, `AND:THEN` $\rightarrow$ `AND THEN`, `BUT:IF` $\rightarrow$ `BUT IF`) while preserving legitimate system boxes and status labels (`CLASS:`, `STATUS:`, `SKILL:`, `LEVEL:`).
   - **Digit & Particle Noise Around Pronouns:** Cleans stray speedlines misread as numbers adjacent to personal pronoun `I` (`I4STILL` / `I4 still` $\rightarrow$ `I STILL`).
   - **Compound Word & Contraction De-Concatenation (`split_compound_with_apostrophe`):** Manga condensed fonts frequently fuse adjacent words with apostrophes. The system detects and cleanly segments compound tokens such as `BUTIFTHAT'S` $\rightarrow$ `BUT IF THAT'S`, `BUTIF` $\rightarrow$ `BUT IF`, `ANDTHAT'S` $\rightarrow$ `AND THAT'S`, `WHATIFIT'S` $\rightarrow$ `WHAT IF IT'S`, `SOIT'S` $\rightarrow$ `SO IT'S`, `ANDDON'T` $\rightarrow$ `AND DON'T`, `BUTCAN'T` $\rightarrow$ `BUT CAN'T`, and `THAT'STHE` $\rightarrow$ `THAT'S THE`, preserving genuine single-word contractions (`DON'T`, `THAT'S`, `IT'S`).
3. **Dictionary & Compound-Aware SFX/Noise Filter (`is_likely_sfx_or_noise`):**
   - Evaluates tokens using `SpellChecker` and `wordsegment`. Valid conversational words and multi-word phrases (`IN MY`, `I WAS`, `EVEN BORN`) are retained, while genuine sound effects (`EINN`, `GYAA`, `KSHH`, `ZZZT`, `BOOM`, `SLASH`) and non-word character noise are filtered out.
   - **Bracketed System/Skill Protection:** Retains tokens enclosed in angle brackets `<...>`, `[...]`, `【...】`, `《...》`, `〈...〉`, or quotation marks (`"..."`, `“...”`), preventing system boxes or quoted speech from being discarded.
   - **RPG Stat Protection:** Whitelists short gaming/RPG acronyms (`HP`, `MP`, `SP`, `EXP`, `LV`, `LVL`, `STR`, `DEF`, `ATK`, `AGI`, `INT`, `VIT`, `DEX`, `LUK`, `DPS`) from the standard $\le 4$-character noise cutoff.
4. **Scanlation Credits & Metadata Filter (`is_credits_or_metadata`):** Detects and automatically drops scanlation credits (`ORIGINAL:`, `MANGA:`, `CHARACTER DRAFT:`, `STORY:`, `ART:`, `TRANSLATED BY:`, `TYPESET:`, `CLEANED BY:`, `PROOFREAD BY:`), discord invite links (`DISCORD.GG`), Patreon URLs, and corrupted title logo splash cards.
5. **Two-Tier Columnar Bubble Clustering (`cluster_ocr_boxes_into_bubbles`):**
   - **Phase 1 (Column Stacking):** Groups vertically adjacent lines into strict columns based on high horizontal overlap ($\text{IoU}_X \ge 0.35$), vertical adjacency ($\le 45\text{px}$), and width ratio consistency ($\le 2.8\times$).
   - **Phase 2 (Scene Banner & Logo Isolation):** Detects wide scene titles and art logos ($w \ge 0.35 \times \text{img\_w}$ with $w/h \ge 4.0$ or $w/h \ge 7.0$). These are isolated as independent `scene_text` blocks and never bridge adjacent dialogue columns.
   - **Phase 3 (Multi-Column Bubble Grouping):** Merges side-by-side columns *only* when they reside within the same compact speech bubble ($x\text{\_dist} \le 30\text{px}$, vertical overlap $\ge 40\%$, and combined width $\le 0.45 \times \text{img\_w}$). Two columns on opposite sides of a panel (e.g. separated by a gap) will never merge.
   - **Phase 4 (Intra-Bubble Columnar Ordering):** For multi-column speech bubbles, columns are sorted Right-to-Left ($-cx$) for RTL Manga or Left-to-Right ($+cx$) for LTR Manhua; lines within each column are sorted top-to-bottom ($ymin$).
6. **Smart Truecasing & AI Review Layer (`ai_reviewer.py` & `ocr_cleaner.py`):**
   - Converts predominantly ALL-CAPS manga OCR dialogue into natural English sentence casing (`smart_truecase`).
   - Corrects single-word letter-spelling bugs where phonemizers turn `"IT"` into `"I T"` (/ˌaɪtˈiː/) and `"US"` into `"U.S."` (/juːˈɛs/).
   - Preserves legitimate RPG and gaming acronyms: `VR`, `VRMMO`, `HP`, `MP`, `SP`, `EXP`, `RPG`, `NPC`, `LV`, `UI`, `ID`, `OK`, `STR`, `DEF`, `ATK`.
   - Restores proper pronoun casing (`I`, `I'm`, `I've`, `I'll`, `I'd`) and contraction capitalization (`Don't`, `Can't`, `That's`, `It's`).
   - **Split Bubble Bracket & Quote Merger (`merge_split_bubbles`):** Detects sentence fragments split across bubbles that contain unclosed angle brackets `<...>`, Japanese brackets `《》`, `〈〉`, `【】`, or quotation marks `“”`, fusing them into unified dialogue and skill entities.
7. **Page Reading Order & Connector Merging:**
   - **Manga (RTL):** Rows sorted top-to-bottom in horizontal bands ($cy / \text{row\_height}$), ordered **Right-to-Left** ($-cx$).
   - **Manhua/Manhwa (LTR):** Rows sorted top-to-bottom in horizontal bands ($cy / \text{row\_height}$), ordered **Left-to-Right** ($+cx$).
   - Dangling connector words (`BUT`, `AND`, `SO`, `YET`) at the beginning/end of adjacent bubbles are smoothly joined.
8. **Normalized Coordinate Framing:** Converts pixel coordinates into normalized $[x, y, w, h]$ `bbox` (dialogue bubble) and `panel_bbox` (padded panel frame) for the cinematic camera and stage zoom.

### 3.5 Speaker Attribution & Emotion Classification
1. `speech_engine.attribute_speaker()` inspects lexical cues, pronouns, punctuation, and character role maps.
   - Dialogue starting with `(` or internal gaming knowledge -> `Elma` (or `Protagonist`).
   - Insults, harsh authority, or banishment decrees -> `Lord Edvan` (or `Rival`/`Villain`).
   - Baptism, sacred light, blessing decrees -> `Priest`.
   - System boxes or status window lines (`system_box`) -> `Narrator` (or active viewer).
   - Long neutral sentences without exclamation marks -> `Narrator`.
2. `voice_registry.detect_emotion()` calculates emotional scores:
   - Exclamations / shouting -> `anger` or `shouting` ($+4\text{Hz}$ pitch, $+12\%$ rate).
   - Ellipses / parentheses / self-doubt -> `sadness` or `whisper` ($-3\text{Hz}$ pitch, $-8\%$ rate).
   - Victory / realization / laughter -> `cheerful` ($+2\text{Hz}$ pitch, $+5\%$ rate).

### 3.6 Neural Voice Synthesis (Kokoro-82M ONNX & Edge-TTS)
1. Lines are preprocessed via `normalize_text_for_tts()`, which:
   - **Preserves Bracketed Terms:** Converts manga bracketed dialogue (`<STATUS>` $\rightarrow$ `Status`, `<Skill: Shield Bash>` $\rightarrow$ `Skill: shield bash`, `<Fireball>` $\rightarrow$ `Fireball`, `【Skill tree】` $\rightarrow$ `Skill tree`) into cleanly spoken text so Kokoro-82M and Edge-TTS pronounce skills and spells without skipping.
   - **Strict SSML Tag Filtering:** Only filters true SSML tags (`<s>`, `<break>`, `<prosody>`, `<speak>`), preventing over-aggressive `<[^>]+>` patterns from erasing manga text inside angle brackets.
   - **De-Concatenation & Speedline Cleaning:** Cleans fused words or compound contractions (`clean_manga_ocr_text` de-concatenating items like `Butifthat's` $\rightarrow$ `But if that's`) and speedline digit noise (`i4 still` $\rightarrow$ `I still`).
   - **Smart Truecasing:** Guarantees smart sentence casing and lowercase pronouns (`it`, `us`) prior to neural tokenization.
2. Lines are synthesized in batches of 5.
3. **Weight Acquisition & Startup Auto-Downloader:**
   - On backend startup (`@app.on_event("startup")`), the system verifies model presence in `data/models/kokoro/` (`kokoro-v1.0.onnx` ~325MB, `voices-v1.0.bin` ~28MB).
   - If weights are missing, `download_weights_if_missing()` automatically initiates a non-blocking background streaming task via `asyncio.to_thread` with chunked downloads, `.tmp` safety swapping, and percentage tracking.
   - Live download progress is exposed via `GET /api/kokoro/status` (`download_progress: {is_downloading, file, percent, downloaded_bytes, total_bytes}`).
4. **Local ONNX Execution:**
   - Once present, `KokoroEngine` loads the ONNX session with `soundfile`, producing 24kHz audio with natural, expressive human prosody on CPU with zero PyTorch overhead.
5. **Contextual Emergency Fallback:**
   - If weights are missing or currently downloading, `voice_registry.py` seamlessly falls back to Microsoft `edge-tts` with corresponding character SSML styles, outputting informative console logs (`[VoiceRegistry] Kokoro is downloading...` or `[VoiceRegistry] Kokoro model weights not installed yet...`).
   - The frontend Settings popover reflects real-time status: **Ready (Green)**, **Downloading X% (Amber)**, or **Weights missing (Orange)** with a 1-click Download button.
6. Audio files are saved to `data/series/{slug}/audio/{hash}.wav` (or `.mp3`) and indexed in `timeline.json`.

### 3.7 Kinetic Camera Keyframing (Motion Engine)
For every dialogue bubble in `timeline.json`, `motion_engine.py` computes dynamic camera keyframes:
- **Bubble & Panel Focal Blending:** Blends dialogue bubble coordinates $(bx, by)$ with panel bounds $(px, py)$. For bottom panels ($by > 0.65$), the focal center weights the dialogue bubble heavily ($70\%$ ) so the camera tracks the active reading target.
- **Scale / Zoom:** Calculates magnification ratio between $1.15\times$ and $1.85\times$ based on panel size, preventing extreme over-zooming that would push artwork off-screen.
- **Ken Burns Pan:** Adds subtle camera drift during line duration ($+0.015$ or $-0.015$ horizontal offset, $-0.010$ vertical offset, $+2\%$ zoom breathing).
- **Impact Shake:** Injects screen shake intensity ($5.0\text{px}$) for shouting, exclamation points, and action keywords.

### 3.8 Cinema Motion Playback & Web Audio Soundscape
1. `app.js` runs the cinema motion playback loop:
   - **Scaled Viewport Translation ($tx, ty$):** Calculates true rendered page dimensions ($imgW, imgH$) and translates the page layer using element coordinate geometry:
     $$tx = (0.5 - focusX) \times imgW \times scale$$
     $$ty = safeCenterY + (0.5 - focusY) \times imgH \times scale$$
   - **Bottom HUD Occlusion Clearance:** Dynamically measures the height of `.speaker-overlay-hud` and `.playback-hud` (~190-220px). If the bottom of the active panel or dialogue bubble extends below the clearance line, the page is lifted upwards, guaranteeing that bottom panels and the bottom of the manga page are never obscured behind subtitles or playback controls.
   - **Left & Right Edge Clamping:** Verifies that left-side items ($leftEdgeNorm$) and right-side items ($rightEdgeNorm$) never exceed the viewport horizontal margins, eliminating clipping of panels or dialogue on the left edge.
   - **Responsive Resizing:** Listens to `window.resize` and `fullscreenchange` events, recalculating transformations so camera framing remains optimal across all screen sizes and display modes.
   - **Rack Focus Depth-of-Field:** Defaulted to OFF (`false`). When toggled on, uses an `evenodd` polygon cutout with $+5\%$ breathing padding and soft cinematic blur (`blur(1.5px) brightness(0.92)`), ensuring the active dialogue text is crystal-clear and surrounding context is softly discernible.
   - **HTML-Safe Subtitle HUD & Quote De-Duplication:** Subtitle bar is styled compactly with translucent glassmorphism (`padding: 9px 20px; font-size: 1.02rem`). `app.js` escapes HTML entities (`&`, `<`, `>`, `"`) before injecting into the subtitle container (`#dialogue-subtitle-text`), guaranteeing that dialogue containing angle brackets `<...>` (e.g. `<Status>`, `<Heavy Knight>`) renders as visible text on-screen rather than being parsed as invisible HTML elements. Unwraps outer quotes so already-quoted OCR lines do not produce doubled quotation marks `""`.
   - **Audio Playback:** Synchronizes character speech with a 220ms camera settle delay.
2. `audio_manager.js` manages Web Audio API nodes:
   - Procedural ambient BGM synthesizes layered sine/triangle chord progressions matching scene classification (`church`, `battle`, `forest`, `dungeon`, `royal_hall`).
   - **Audio Ducking:** When dialogue audio starts, BGM volume automatically ducks down by 60% and smoothly recovers upon line completion.
   - **SFX Engine:** Triggers page turns on new pages, whooshes on panel transitions, and explosions/sparkles/heartbeats based on dialogue content.
3. `parallax_vfx.js` tracks cursor coordinates, applying subtle multi-plane 2.5D tilt to `#camera-rig` and running speedline/particle canvas overlays.

### 3.9 Chapter Removal & Asset Resynchronization (Images, Timeline, Audio)
1. **Chapter Removal (`POST /api/chapters/{slug}/delete` / `DELETE /api/chapters/{slug}`):**
   - The user can remove any downloaded chapter from the **Chapter Actions Menu** (`#btn-chapter-actions`) or via the trash action icon in the **Sequential Crawler Drawer**.
   - A dedicated confirmation modal (`#modal-chapter-delete`) safeguards against accidental deletions.
   - `delete_chapter_assets(slug)` locates the chapter folder, parses `timeline.json` to identify associated audio files, inspects other remaining chapters in the series to safeguard shared assets, and permanently purges unshared audio files from `data/series/{slug}/audio/`.
   - The chapter directory (`pages/`, `chapter.json`, `timeline.json`) is deleted via `shutil.rmtree`.
   - `chapters_cache.json` (`is_downloaded=False`, `page_count=0`) and `series_collection.json` (`downloaded_chapters`) are updated in real-time.
   - If the deleted chapter was active in the reader, the app smoothly switches to the next available downloaded chapter or prompts for a new download.

2. **Chapter Asset Resynchronization (`POST /api/chapters/{slug}/resync`):**
   - Accessible via the Chapter Actions Menu and Crawler Drawer with granular options:
     - **Resync All:** Re-downloads fresh page images (`force_download=True`), re-runs RapidOCR text detection and AI bubble clustering (`force_rebuild=True`), and re-synthesizes neural voice lines with Kokoro-82M ONNX (`force_audio=True`).
     - **Resync Images Only:** Forces clean re-download of all chapter page images from the source web without discarding existing speech bubbles or voice synthesis.
     - **Resync Timeline & Audio:** Re-runs RapidOCR extraction on existing local pages and re-synthesizes dialogue clips.
   - Emits dual progress updates to `download_progress` and updates `downloadProgressManager` in real-time.

### 3.10 Series-Level Asset Resynchronization
1. **Series Resync Trigger (`POST /api/series/resync`):**
   - Each library card on the Dashboard includes a **Resync Series** button (`.btn-card-resync`).
   - Clicking opens the **Series Resync Modal** (`#modal-series-resync`) providing checkboxes for:
     - `Resync Page Images`
     - `Resync OCR Timeline`
     - `Resync Kokoro-82M Neural Audio`
     - `Refresh Chapter Catalog`
2. **Background Batch Worker (`run_series_resync_worker`):**
   - Executes asynchronously in a FastAPI `BackgroundTasks` thread.
   - Optionally fetches the latest catalog from the publisher to discover new chapters.
   - Iterates through all downloaded chapters of the series sequentially, resyncing selected asset layers and broadcasting progress to `download_progress`.
   - Displays real-time dual progress tracking and toasts completion upon finishing.

### 3.11 In-Reader Dialogue & Bubble Editing (Manual OCR & Voice Overrides)
1. **Triggering the Editor**:
   - In Cinema Motion mode, users can click the edit pencil icon on the Subtitle HUD (`#btn-edit-active-dialogue`) or press hotkey `E`.
   - Playback automatically pauses and opens the dedicated Dialogue Bubble Editor Modal (`#modal-bubble-editor`).
2. **Interactive Controls**:
   - **Dialogue Textarea**: Edit OCR transcription errors, normalize punctuation, or fix misrecognized text.
   - **Speaker Assignment**: Change the speaker identity (e.g., reassigning line from "Narrator" to "Elma" or any registered character).
   - **Emotion / Style Selector**: Set tone (neutral, excited, angry, terrified, whisper, shouting, solemn, cheerful, sad).
   - **Instant Neural Re-Voice**: Checkbox (checked by default) triggers on-the-fly re-synthesis with the active voice engine (Kokoro-82M ONNX or Edge-TTS).
   - **Bubble Pruning**: The "Delete Bubble" button removes false-positive OCR artifacts from the timeline and re-indexes reading order.
3. **Synchronization & State Updates**:
   - Dispatches `POST /api/chapters/{slug}/bubble/update` or `POST /api/chapters/{slug}/bubble/delete`.
   - The backend modifies `timeline.json` atomically, re-synthesizes audio into `data/series/{slug}/audio/`, updates durations and camera keyframes, and returns the updated item.
   - The frontend immediately updates the active timeline item, updates the on-screen subtitle HUD, reloads the audio player source, and plays an immediate preview of the newly voiced line.

### 3.12 Local Comic & Chapter Import (.CBZ, .ZIP & Directory)
1. **Source-Agnostic Library Import**:
   - Enables users to load offline manga chapters without scraping.
   - Clicking "Import .CBZ / Local" (`#btn-open-local-import`) opens the Local Import Modal (`#modal-local-import`).
2. **Supported Import Modes**:
   - **Archive Drag-and-Drop (`.cbz` / `.zip`)**:
     - Extracts images (`.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`) using natural alphanumeric sorting (`page_1.jpg`, `page_2.jpg`, `page_10.jpg`).
     - Allows targeting an existing series or creating a brand new local series (`local://{slug}`) with customized title and reading direction (RTL Manga vs. LTR Manhua/Manhwa).
     - Generates `chapter.json`, updates `chapters_cache.json` and `series_collection.json`, and sets the first page as `cover.jpg` for series cards.
     - Optionally enqueues immediate RapidOCR speech bubble extraction and Kokoro-82M neural TTS voice generation.
   - **Local Folder Path Import**:
     - Allows specifying an absolute directory path on disk containing image pages without requiring prior compression.

---

## 4. Backend Component Deep Dive

| File | Purpose & Architecture Role |
|------|-----------------------------|
| [backend/main.py](file:///d:/Games/Research/backend/main.py) | **FastAPI Core Application**. Defines REST endpoints, mounts static directories, manages startup background tasks for automatic Kokoro weight acquisition (`startup_event`), sequential crawling, chapter downloads, chapter deletion (`delete_chapter_assets`), chapter resync, series resync background worker (`run_series_resync_worker`), in-reader dialogue bubble updates & deletions (`/api/chapters/{slug}/bubble/*`), local comic/chapter upload & folder import (`/api/series/{slug}/upload_chapter`, `/api/series/import_local`), and application settings persistence. |
| [backend/config.py](file:///d:/Games/Research/backend/config.py) | **Global System Configuration**. Defines filesystem paths (`DATA_DIR`, `SERIES_DIR`, `AUDIO_DIR`), manages `series_collection.json`, active series selection, dedicated series audio directories (`get_series_audio_dir`), and legacy path backwards-compatibility resolvers. |
| [backend/scraper.py](file:///d:/Games/Research/backend/scraper.py) | **Asynchronous Manga Scraper**. Fetches manga chapter indexes from Mangafreak with 301/302 redirect following (`follow_redirects=True`), protects against non-HTTP/local comic URLs with local disk fallback (`_get_local_chapters_fallback`), extracts page image links, downloads images concurrently with cache bypass support (`force_download`), and reports percentage progress callbacks. |
| [backend/speech_engine.py](file:///d:/Games/Research/backend/speech_engine.py) | **AI Timeline Pipeline Orchestrator**. Runs RapidOCR with angle classification, prunes scanlation credits/metadata banners (`is_credits_or_metadata`), clusters text into speech bubbles, detects vertical vs horizontal layout, applies RTL/LTR ordering, attributes speakers, and executes batch TTS generation with forced re-synthesis capability (`force_audio`). |
| [backend/kokoro_engine.py](file:///d:/Games/Research/backend/kokoro_engine.py) | **Kokoro-82M ONNX Runtime**. Provides local, zero-PyTorch neural text-to-speech synthesis using ONNX Runtime and soundfile, background streamed weight downloader (`_download_file_sync`) with percentage tracking and temp-file validation, automated pre-synthesis text normalization (`normalize_text_for_tts`), and forced cache-override re-generation (`force=True`). |
| [backend/voice_registry.py](file:///d:/Games/Research/backend/voice_registry.py) | **Voice Profile & Character Cast Registry**. Manages voice assignments for series characters, detects dialogue emotions, formats Azure SSML prosody, normalizes input text before synthesis, and synthesizes audio with Kokoro or Edge-TTS fallback with informative state logging (`force=True` support). |
| [backend/ocr_cleaner.py](file:///d:/Games/Research/backend/ocr_cleaner.py) | **OCR Cleaning, Truecasing & Orientation Detection**. Implements `smart_truecase` converting ALL-CAPS dialogue to natural sentence case while preserving gaming acronyms (VR, HP, MP), `is_credits_or_metadata` filtering staff/discord watermarks, `split_compound_with_apostrophe` de-concatenating fused contraction tokens (`BUTIFTHAT'S` $\rightarrow$ `BUT IF THAT'S`, `BUTIF` $\rightarrow$ `BUT IF`), spurious colon removal (`THE:CASE` $\rightarrow$ `THE CASE`), `normalize_text_for_tts`, bubble aspect ratio orientation, and vertical text reconstruction. |
| [backend/ai_reviewer.py](file:///d:/Games/Research/backend/ai_reviewer.py) | **Dialogue Post-Processor & Review Layer**. Applies smart truecasing to dialogue units, fixes broken word hyphens, merges split speech bubbles, removes leftover OCR colons and stray digit noise around pronouns, and normalizes comic dialogue punctuation. |
| [backend/motion_engine.py](file:///d:/Games/Research/backend/motion_engine.py) | **Kinetic Camera Trajectory Generator**. Computes viewport bounding transforms, bubble-blended focal centers, Ken Burns pan offsets, balanced zoom scaling (1.15x-1.85x), and action screen shake values. |
| [backend/migrate_data.py](file:///d:/Games/Research/backend/migrate_data.py) | **Data Migration Utility**. Migrates legacy single-series folders into the multi-series collection architecture (`data/series/<slug>`). |

---

## 5. Frontend Component Deep Dive

| File | Purpose & Architecture Role |
|------|-----------------------------|
| [frontend/index.html](file:///d:/Games/Research/frontend/index.html) | **Single Page Application Layout**. Contains Dashboard View (`#page-dashboard`), Reader View (`#page-reader`), Select & Download Chapters Modal (`#modal-chapter-download`), Dialogue Bubble Editor Modal (`#modal-bubble-editor`), Local Comic Archive Import Modal (`#modal-local-import`), Subtitle HUD with dialogue edit pencil (`#btn-edit-active-dialogue`), Settings Popover with real-time Kokoro ONNX status badge & download trigger, Chapter Actions Menu, Add Series Modal, Series Resync Modal, Chapter Delete Modal, Audio Mixer Modal, Voice Cast Studio Modal, Sequential Crawler Drawer, Dual Progress Widget, and Toast Container. |
| [frontend/app.js](file:///d:/Games/Research/frontend/app.js) | **MotionMangaApp Controller & ToastManager**. Controls playback state, timeline scrubbing, Kokoro engine status polling and background download triggering (`initKokoroStatus`, `checkKokoroStatus`, `triggerKokoroDownload`), in-reader bubble editing (`openBubbleEditor`, `saveBubbleEdit`, `deleteCurrentBubble`), hotkey `E` shortcut, chapter actions menu, delete confirmation modal handling, crawler drawer quick action icons (🔄 and 🗑), automatic fallback on chapter deletion, keyboard shortcuts, HUD updates, theme application, and camera transforms. |
| [frontend/dashboard.js](file:///d:/Games/Research/frontend/dashboard.js) | **Series Library & Dashboard Manager**. Renders series grid cards with cover art, offline progress bars, manages the Chapter Selection & Batch Download Modal (`#modal-chapter-download`), manages Local Comic Archive & Folder Import Modal (`#modal-local-import`) with drag-and-drop `.cbz`/`.zip` processing, manages the Series Resync Modal (`#modal-series-resync`), and coordinates transitions between Dashboard and Reader views. |
| [frontend/audio_manager.js](file:///d:/Games/Research/frontend/audio_manager.js) | **Web Audio Soundscape & Mixer**. Features procedural chord progression BGM synthesis, intelligent speech ducking, volume bus routing (Master, BGM, SFX, Dialogue), and procedural SFX generation. |
| [frontend/parallax_vfx.js](file:///d:/Games/Research/frontend/parallax_vfx.js) | **Interactive 2.5D Parallax & VFX Engine**. Implements pointer-based tilt parallax, HTML5 canvas speedlines generator, atmospheric particle dust, and rack focus blur effects. |
| [frontend/progress_manager.js](file:///d:/Games/Research/frontend/progress_manager.js) | **Dual Real-time Progress Monitor**. Tracks both image download progress and Kokoro-82M TTS neural synthesis progress with an expandable/collapsible floating HUD widget during download and resync operations. |
| [frontend/style.css](file:///d:/Games/Research/frontend/style.css) | **Design System & Styling Architecture**. Comprehensive CSS variable tokens, glassmorphism components, slide-in animations, responsive viewports, dialogue bubble editor styling, local comic archive dropzone, chapter selection modal styling, chapter actions popover, crawler quick action icons, series resync modal, softened rack focus blur, dynamic engine status pulse dots (ready/downloading/fallback), and 6 custom color themes. |

---

## 6. Data Storage & JSON Schemas

### 6.1 `data/series_collection.json`
Catalog of all manga series registered in the library:
```json
[
  {
    "url": "https://ww3.mangafreak.me/Manga/The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge",
    "title": "The Exiled Reincarnated Heavy Knight Is Unrivaled In Game Knowledge",
    "slug": "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge",
    "type": "manga",
    "is_active": true,
    "reading_direction": "rtl",
    "added_at": "2026-09-10T12:00:00Z",
    "total_chapters": 178,
    "last_read_chapter": "1a",
    "downloaded_chapters": ["1a", "1b"]
  }
]
```

### 6.2 `data/series/{slug}/characters.json`
Voice casting configuration per character:
```json
{
  "characters": {
    "Narrator": {
      "voice": "am_michael",
      "description": "Cinematic storyteller explaining scene setting.",
      "pitch": "-2Hz",
      "rate": "-3%",
      "color": "#a855f7"
    },
    "Elma": {
      "voice": "am_adam",
      "description": "Exiled protagonist with deep game knowledge.",
      "pitch": "+0Hz",
      "rate": "+0%",
      "color": "#3b82f6"
    }
  }
}
```

### 6.3 `data/series/{slug}/chapters/{slug}/timeline.json`
Time-coded dialogue, bounding boxes, camera trajectory, and audio references:
```json
{
  "slug": "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge_1a",
  "reading_direction": "rtl",
  "total_dialogues": 14,
  "timeline": [
    {
      "id": "1a_p01_b01",
      "page_index": 1,
      "panel_index": 1,
      "reading_order": 1,
      "text": "Chapter 1: The Divine Blessing Ceremony.",
      "speaker": "Narrator",
      "voice": "am_michael",
      "emotion": "solemn",
      "style": "narration",
      "text_type": "narration",
      "confidence": 0.98,
      "confidence_level": "high",
      "confidence_color": "#10b981",
      "orientation": "horizontal",
      "bbox": [0.12, 0.10, 0.76, 0.22],
      "panel_bbox": [0.05, 0.05, 0.90, 0.45],
      "audio_url": "/api/static/series/The_Exiled.../audio/abc1234.mp3",
      "audio_duration": 2.8,
      "camera": {
        "start": { "center_x": 0.50, "center_y": 0.275, "scale": 1.85 },
        "end": { "center_x": 0.48, "center_y": 0.260, "scale": 1.90 },
        "shake": 0.0,
        "duration": 2.8
      }
    }
  ]
}
```

---

## 7. API Route Reference

| Method | Route | Description |
|--------|-------|-------------|
| `GET` | `/api/series` | Returns list of all series with cover images, download counts, and metadata. |
| `GET` | `/api/series/active` | Retrieves the currently active series record. |
| `POST` | `/api/series/select` | Switches the active series and loads its characters and chapters. |
| `POST` | `/api/add_series` | Adds a new series URL, parses metadata, and appends to collection. |
| `POST` | `/api/series/track` | Updates `last_read_chapter` for a series. |
| `POST` | `/api/series/delete` | Deletes a series from the collection registry. |
| `GET` | `/api/chapters` | Returns all available chapters for the active or requested series. |
| `GET` | `/api/chapters/{slug}` | Returns detailed chapter metadata, timeline, and reading direction. |
| `POST` | `/api/chapters/{slug}/download` | Downloads page images, runs RapidOCR, and synthesizes Kokoro audio. |
| `POST` | `/api/chapters/{slug}/process` | Rebuilds timeline, OCR bubbles, and voice synthesis. |
| `POST` | `/api/chapters/{slug}/bubble/update` | Updates dialogue text, speaker, emotion, and re-synthesizes voice audio on demand. |
| `POST` | `/api/chapters/{slug}/bubble/delete` | Deletes a false-positive OCR bubble from timeline.json and re-orders sequence. |
| `POST` | `/api/series/{slug}/upload_chapter` | Extracts `.cbz` / `.zip` archive images, saves chapter.json, and updates catalogs. |
| `POST` | `/api/series/{slug}/import_folder` | Imports local directory of page images into the specified series. |
| `POST` | `/api/series/import_local` | Registers a new local series and extracts its initial chapter from a `.cbz` / `.zip`. |
| `POST` / `DELETE` | `/api/chapters/{slug}/delete` | Removes a chapter's downloaded pages, timeline, and unshared audio files from disk. |
| `POST` | `/api/chapters/{slug}/resync` | Resynchronizes chapter assets (images, RapidOCR timeline, and Kokoro neural audio). |
| `POST` | `/api/series/resync` | Triggers background resync of images, timeline, and audio for all downloaded chapters of a series. |
| `GET` | `/api/series/resync/status` | Returns series resync worker queue status. |
| `POST` | `/api/chapters/batch_download` | Triggers background download and Kokoro TTS processing for a list of selected chapters. |
| `GET` | `/api/chapters/batch_download/status` | Returns the current queue progress and status of the batch download worker. |
| `POST` | `/api/chapters/batch_download/stop` | Stops the active batch download worker. |
| `GET` | `/api/download/progress` | Polls real-time dual progress for page downloads and Kokoro TTS. |
| `POST` | `/api/sequential/start` | Starts the background sequential crawler queue. |
| `POST` | `/api/sequential/stop` | Stops the background sequential crawler queue. |
| `GET` | `/api/sequential/status` | Returns sequential crawler queue status. |
| `GET` | `/api/settings` | Returns global application settings and Kokoro model status. |
| `POST` | `/api/settings` | Updates application settings (theme, reading direction, BGM/SFX, delays). |
| `GET` | `/api/kokoro/status` | Returns Kokoro ONNX model readiness, model path, available voices, and real-time `download_progress` (`is_downloading`, `file`, `percent`, `downloaded_bytes`, `total_bytes`). |
| `POST` | `/api/kokoro/download` | Triggers background chunked download of Kokoro model weights if missing. |
| `GET` | `/api/voices` | Returns available Kokoro and Edge-TTS voice options. |
| `GET` | `/api/characters` | Returns character list and assigned voice configurations. |
| `POST` | `/api/characters/{name}/voice`| Updates a character's assigned voice, pitch, and rate. |
| `POST` | `/api/characters/add` | Registers a new character into the series voice cast. |
| `POST` | `/api/characters/audition` | Synthesizes a real-time sample audition clip for a voice ID. |
| `POST` | `/api/dialogue/preview_emotion` | Previews emotion, Azure style, and SSML for arbitrary text. |

---

## 8. Keybinding & Shortcut Reference

| Key | Context | Action |
|-----|---------|--------|
| `Space` | Reader | Play / Pause playback loop |
| `E` | Reader | Opens In-Reader Dialogue Bubble Editor for active panel |
| `ArrowRight` / `D` | Reader | Advance to next panel (in LTR) or previous panel (in RTL) |
| `ArrowLeft` / `A` | Reader | Go to previous panel (in LTR) or next panel (in RTL) |
| `ArrowDown` / `PageDown` | Reader | Always advances to next panel regardless of direction |
| `ArrowUp` / `PageUp` | Reader | Always goes to previous panel regardless of direction |
| `M` | Reader | Mute / Unmute character voice audio |
| `B` | Reader | Toggle Background Music (BGM) on/off |
| `S` | Reader | Toggle Sound Effects (SFX) on/off |
| `F` | Reader | Toggle Fullscreen mode |
| `Escape` | Modals / Drawers | Closes any open modal or popover menu |

---

## 9. Design System & Theme Engine

The frontend is styled using modern CSS custom properties and glassmorphism. It includes 6 curated visual themes selectable via the Profile/Settings dropdown (`#profile-popover`):

1. **Midnight (`theme-midnight`):** Deep navy and indigo tones with neon cyan/violet accents (Default).
2. **Cyberpunk (`theme-cyberpunk`):** High-contrast neon cyan (`#06b6d4`) and magenta (`#ec4899`) on obsidian dark.
3. **Solar (`theme-solar`):** Warm amber, gold, and burnished copper palette.
4. **Amethyst (`theme-amethyst`):** Rich royal purple (`#a855f7`) with mystic lavender highlights.
5. **Emerald (`theme-emerald`):** Deep jade and neon emerald (`#10b981`) fantasy aesthetic.
6. **Crimson (`theme-crimson`):** Dramatic dark crimson (`#ef4444`) with blood-red accents.

Theme selection is persisted in `localStorage` and synchronized with the backend via `POST /api/settings`.

---

## 10. Maintenance, Testing & Rule Checklist

### Mandatory Rule for Future Changes:
Whenever any file in this repository is modified, added, or refactored:
1. **Update `HOW_IT_WORKS.md` immediately**: Keep the architecture diagrams, workflow descriptions, API endpoints, and component tables strictly up to date.
2. **Verify Backend Syntax**: Ensure all Python files compile cleanly (`python -m py_compile backend/*.py`).
3. **Verify Frontend Syntax**: Ensure all JavaScript files pass node checks (`node -c frontend/*.js`).
4. **Verify Existing Tests**: Execute test scripts in `tests/` (`python tests/test_cinematic_reader.py`).
