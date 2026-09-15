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
   - [3.13 Manga Understanding Engine (Phase 1 V2 Architecture)](#313-manga-understanding-engine-phase-1-v2-architecture)
   - [3.14 Dialogue Intelligence Engine (Phase 2 V2 Architecture)](#314-dialogue-intelligence-engine-phase-2-v2-architecture)
   - [3.15 Voice Intelligence Engine (Phase 3 V2 Architecture)](#315-voice-intelligence-engine-phase-3-v2-architecture)
   - [3.16 Cinematic Intelligence Engine (Phase 4 V2 Architecture)](#316-cinematic-intelligence-engine-phase-4-v2-architecture)
   - [3.17 Audio Director & Multi-Channel Mixing Engine (Phase 5 V2 Architecture)](#317-audio-director--multi-channel-mixing-engine-phase-5-v2-architecture)
   - [3.18 F5-TTS Voice Cloning Subsystem (Phase 6 V2 Architecture)](#318-f5-tts-voice-cloning-subsystem-phase-6-v2-architecture)
   - [3.19 AI Narrator Mode Engine (Phase 6 V2 Architecture)](#319-ai-narrator-mode-engine-phase-6-v2-architecture)
   - [3.20 Personalized Reading Experience (Phase 6 V2 Architecture)](#320-personalized-reading-experience-phase-6-v2-architecture)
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
- **Dialogue Intelligence & Flow Graph (Phase 2):** Reconstructs multi-bubble dialogue sequences into coherent phrases, executes OCR cleanup with Azure OpenAI prompt standards and offline heuristic repair, builds DAG bubble flow graphs, and identifies speakers with confidence scores.
- **Voice Intelligence & Director AI (Phase 3):** Evaluates dialogue across 7 canonical emotions (`anger`, `fear`, `shock`, `joy`, `sadness`, `determination`, `neutral`) with continuous intensity scoring ($0.0 - 1.0$), dynamic prosody pacing matching emotional markers, and Kokoro Voice Director styles (`Angry`, `Sad`, `Cheerful`, `Whispering`, `Shouting`, `Narration`) powered by raw waveform DSP.
- **Cinematic Intelligence & Camera Directing (Phase 4):** Scene classification across 6 canonical scenes (`battle`, `forest`, `dungeon`, `church`, `royal_hall`, `slice_of_life`), Director AI generating cinematographic cuts (`fast_zoom`, `slow_pan`, `dramatic_dolly`, `whip_pan`, `establishing`), dynamic focus aperture blur, and strictly choreographed voice-synchronized camera playback (`Move Camera -> Dynamic Settle -> Speak`).
- **Adaptive Audio Director & 5-Channel Mixing Engine (Phase 5):** 5 discrete Web Audio bus channels (`Master`, `Voice`, `BGM`, `Ambience`, `Combat SFX`), intelligent dynamic ducking attenuating BGM/Ambience during character speech, and procedural scene ambience (Cathedral Choir, Whispering Canopy & FM Birds, Cavern Echoes & Droplets, War Drums, Chamber Strings, Acoustic Warmth).
- **F5-TTS Voice Cloning Engine (Phase 6):** Hybrid zero-shot voice cloning adapter supporting custom audio reference clips (3–15s), reference transcripts, fine-grained pitch/speed offsets, and seamless neural fallback to conditioned Kokoro-82M / Edge-TTS with dedicated studio modal UI (`#modal-voice-clone`).
- **AI Narrator Mode Engine (Phase 6):** Dynamic narrative expansion transforming isolated comic dialogue into rich, third-person cinematic prose (e.g. `Edvan: "Leave immediately."` $\rightarrow$ *"Lord Edvan's voice echoed through the hall. 'Leave immediately.'"*), with 3 reader modes (`off`, `subtitles_only`, `full_audio`) and dual-voice audiobook synthesis.
- **Personalized Reading Experience (Phase 6):** Centralized preferences engine persisting user-tailored reading speed ($0.5\times - 2.5\times$), camera zoom scale ($1.0\times - 3.0\times$), favorite characters with interactive golden star badges (`⭐`), and audio levels in `data/settings.json`.
- **True 2.5D Depth Engine (Phase 7):** Real-time generation of 0-255 grayscale depth maps using `transformers` (Depth-Anything) and `Pixi.js` WebGL displacement filters to create genuine optical parallax as the camera moves.
- **AI Auto-Colorization Pipeline (Phase 7):** Integrates Stable Diffusion (img2img) via the `diffusers` library to automatically colorize black-and-white manga pages in real-time.
- **Cinematic Bokeh & SAM Cutouts (Phase 7):** Uses Meta's Segment Anything Model (SAM) to isolate the character from the background, creating extreme multi-plane parallax depth and background blur effects.
- **Headless Cinematic Video Export (Phase 7):** Merges the Pixi.js WebGL canvas stream with the 5-channel Web Audio master destination using the `MediaRecorder` API to export perfectly synchronized, high-quality `.webm` video files directly from the browser.
- **Local Neural Speech Synthesis:** Integrates **Kokoro-82M ONNX** for offline neural voices, with an automatic fallback pipeline to Microsoft **Edge-TTS**.
- **Context-Aware Speaker Attribution & Voice Profiles:** Assigns dialogue to persistent character voice profiles (`voice_model`, `pitch_shift`, `speed`, `confidence`) with dynamic prosody and Azure SSML expressions.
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
        SpeechEng["speech_engine.py (Timeline Orchestrator)"]
        LayoutEng["layout_engine.py (OpenCV & YOLO Layout)"]
        ReadingOrderEng["reading_order_engine.py (RTL Manga & Webtoon)"]
        OCREng["ocr_engine.py (RapidOCR ONNX Primary & PaddleOCR Fallback)"]
        DialogueEng["dialogue_engine.py (Reconstruction & Bubble Graph)"]
        VoiceReg["voice_registry.py (Voice Profiles & SSML)"]
        VoiceDir["voice_director.py (Prosody & Director Styles)"]
        KokoroEng["kokoro_engine.py (Kokoro-82M ONNX)"]
        Cleaner["ocr_cleaner.py & ai_reviewer.py (Text Normalization)"]
        MotionEng["motion_engine.py (Camera Keyframes)"]
        CinematicEng["cinematic_engine.py (Scene Classifier & Director AI)"]
        AudioDirector["audio_director.py (Ambience & 5-Channel Mixer)"]
        VoiceCloner["voice_cloner.py (F5-TTS & Fallback Cloning)"]
        NarratorEng["narrator_engine.py (AI Contextual Prose & Synthesis)"]
        PrefsMgr["preferences.py (User Reading Preferences)"]
        DepthEng["depth_engine.py (Transformers Depth Map)"]
        ColorEng["colorization_engine.py (AI Auto-Colorization)"]
        SegmentEng["segmentation_engine.py (SAM Cutouts)"]
    end

    subgraph Data_Storage["Data Directory (data/)"]
        SeriesCol["series_collection.json"]
        Settings["settings.json"]
        SeriesDir["series/{slug}/"]
        ModelsDir["models/kokoro/"]
        CloneDir["voice_clones/"]
    end

    subgraph Client_Frontend["Frontend (frontend/)"]
        App["app.js (MotionMangaApp Controller)"]
        Dashboard["dashboard.js (Library & Discovery)"]
        AudioMgr["audio_manager.js (Web Audio BGM, SFX & Mixer)"]
        VFX["parallax_vfx.js (2.5D Tilt, PixiJS Depth Displacement, Canvas VFX)"]
        Progress["progress_manager.js (Dual Download & TTS Tracker)"]
        VideoExport["video_export_manager.js (MediaRecorder API)"]
    end

    Router --> Scraper
    Router --> SpeechEng
    Router --> VoiceCloner
    Router --> NarratorEng
    Router --> PrefsMgr
    SpeechEng --> LayoutEng
    SpeechEng --> ReadingOrderEng
    SpeechEng --> OCREng
    SpeechEng --> Cleaner
    SpeechEng --> VoiceReg
    SpeechEng --> VoiceDir
    SpeechEng --> CinematicEng
    SpeechEng --> MotionEng
    VoiceReg --> VoiceDir
    VoiceDir --> KokoroEng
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


### 3.4 Tuned Composite OCR Engine (RapidOCR ONNX Primary & PaddleOCR Fallback), Two-Tier Columnar Clustering & Directional Ordering
1. Once pages are on disk, `speech_engine.py` invokes `CompositeOCREngine` (`backend/ocr_engine.py`) to execute advanced comic text detection and dialogue reconstruction:
   - **Tuned High-Speed Primary / Fallback Hierarchy:** Employs **RapidOCR (ONNX Runtime)** as the default Primary Engine (`mode="fast"`, configurable via `MANGA_OCR_ENGINE`). RapidOCR runs locally on CPU/ONNX in **~0.25–0.50 seconds per page** (yielding a ~40x speedup over heavy deep-learning frameworks). If RapidOCR yields 0 items or low confidence (< 0.40), the pipeline automatically fails over to **PaddleOCR** (v3.x / v2.x).
   - **Millisecond Latency Telemetry & Chapter Performance Logging:** Every page processed outputs precise telemetry in server logs (`Total: Xms | Layout: Xms | OCR (Engine): Xms (N items, conf 0.XX) | Flow: Xms`), followed by a chapter-level summary upon completion detailing total duration, layout time, OCR inference time, item counts, and engine usage distribution.
   - **Upright Comic Scanning & Rotation Voting:** RapidOCR operates with `use_cls=False` to eliminate 180° inversion hallucinations on stylized uppercase fonts. High-speed multi-angle rotation voting (`extract_with_rotation_voting` at 0°, 90°, 270°) uses RapidOCR by default to evaluate ambiguous crops in milliseconds without blocking pipeline throughput.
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
1. `speech_engine.attribute_speaker()` inspects lexical cues, pronouns, punctuation, and character role maps with series-specific intelligence:
   - **The Exiled Reincarnated Heavy Knight:**
     - Dialogue starting with `(` or internal gaming knowledge -> `Elma`.
     - Insults, harsh authority, or banishment decrees -> `Lord Edvan`.
     - Baptism, sacred light, blessing decrees -> `Priest`.
     - System boxes or status window lines (`system_box`) -> `Narrator`.
   - **Chainsaw Man:**
     - Public Safety, `denji-kun`, `good boy`, `my pet`, commanding tone -> `Makima`.
     - Whimpers, barking, `woof`, `snort` -> `Pochita`.
     - Blood, `bow before me`, `tis my`, `meowzy`, `human scum`, `nobel prize` -> `Power`.
     - Gun Devil, `kon`, `fox devil`, `curse devil`, Hayakawa -> `Aki Hayakawa`.
     - Pochita, toast, jam, devil hunter, debt, chainsaw, touch, normal life -> `Denji`.
     - Parentheses / inner monologues -> `Denji`.
   - **Generic Manga / Fallback:**
     - Conversational alternation between `Protagonist`, `Heroine`, and `Rival`.
     - Long descriptive sentences without exclamation marks -> `Narrator`.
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

### 3.13 Manga Understanding Engine (Phase 1 V2 Architecture)

In alignment with the **Manga Reader V2 Architecture and Development Roadmap**, the system incorporates an end-to-end Comic Understanding pipeline:

1. **Computer Vision Comic Layout Detection (`backend/layout_engine.py`):**
   - **Panel Segmentation:** Uses Gaussian blurring, Canny edge detection, directional morphological closing (`cv2.morphologyEx`), and polygonal contour approximation (`cv2.approxPolyDP`) to extract comic frame bounds, gutter channels, and individual panel polygons.
   - **Speech Bubble Extraction:** Identifies high-luminosity circular and oval contours with curvature metrics (circularity $\ge 0.45$), separating dialogue bubbles from background art.
   - **Narration Boxes:** Segments rectangular, high-extent containers ($\ge 0.82$) with low circularity, isolating exposition and system windows.
   - **Sound Effects (SFX):** Applies edge density masks on non-bubble artwork regions to detect stylized high-contrast sound effect graphics (`BOOM`, `SLASH`, `CRASH`).
   - **Pluggable Deep Learning Adapter (`YOLOLayoutDetector`):** Exposes an ONNX Runtime adapter capable of executing trained YOLO comic layout models if present in `data/models/layout/`, defaulting automatically to the OpenCV engine.

2. **Direction-Aware Reading Order Engine (`backend/reading_order_engine.py`):**
   - **Manga (Right-to-Left, Top-to-Bottom):** Automatically clusters detected panels into horizontal reading tiers based on vertical overlap ($\ge 35\%$). Panels within each tier are sorted from Right to Left (`-xmax`), and tiers are traversed from Top to Bottom (`ymin`).
   - **Webtoon (Continuous Vertical Scroll):** Detects webtoon long-strips (aspect ratio $height / width \ge 2.25$) and enforces strict top-to-bottom reading order by `ymin`, with secondary left-to-right sorting for side-by-side panels.
   - **Intra-Panel Hierarchical Bubble Ordering:** Associates speech bubbles and narration boxes with their containing parent panels. Bubbles inside Panel 1 are sequentially read before Panel 2, with intra-panel lines sorted RTL or LTR matching the series direction.

3. **Composite OCR Engine (`backend/ocr_engine.py`):**
   - **Primary OCR (PaddleOCR):** Executes GPU-accelerated OCR with angle classification, mixed-language support, and vertical columnar detection.
   - **Secondary Fallback (RapidOCR):** Automatically and seamlessly takes over if PaddleOCR is uninstalled or produces average confidence scores below $0.55$, guaranteeing offline stability.
   - **Multi-Angle Rotation Voting:** Runs 3-way rotation evaluation (0°, 90° clockwise, 270° counter-clockwise) for ambiguous text blocks to identify optimal reading orientation.
   - **Engine Provenance & Observability Logging:** Tracks `last_engine_used` and outputs explicit console logs for every extraction pass (specifying whether PaddleOCR Primary, PaddleOCR Forced, RapidOCR Forced, or RapidOCR Fallback was used, along with element counts and average confidence scores).

4. **Vertical Text Processing & Character-Level Reconstruction (`backend/ocr_cleaner.py`):**
   - **Vertical Aspect Ratio Gate:** Automatically triggers vertical text mode when bounding box aspect ratio $height > width \times 1.8$.
   - **Single-Character Vertical Stack Reconstruction:** Reconstructs vertically stacked characters (e.g., `["W", "H", "A", "T", "?"]` $\rightarrow$ `"WHAT?"`, `["N", "O", "!"]` $\rightarrow$ `"NO!"`, `["I", "A", "M", "H", "E", "R", "E", "!"]` $\rightarrow$ `"I AM HERE!"`) while preserving trailing sentence punctuation.
   - **CJK Columnar Flow:** Concatenates vertical Japanese, Chinese, and Korean characters top-to-bottom without spurious spacing, while retaining proper spacing for embedded Latin words.

### 3.14 Dialogue Intelligence Engine (Phase 2 V2 Architecture)

In alignment with **Phase 2 of the Manga Reader V2 Architecture and Development Roadmap**, the system implements a comprehensive dialogue understanding, fusion, and speaker intelligence layer:

1. **Dialogue Reconstruction (`backend/dialogue_engine.py` - `DialogueReconstructor`):**
   - **Multi-Bubble Fragment Fusion:** Merges split dialogue units occurring across adjacent speech bubbles in natural reading flow (e.g., Bubble A: `"I WILL"`, Bubble B: `"NEVER"`, Bubble C: `"FORGIVE YOU!"` $\rightarrow$ `"I WILL NEVER FORGIVE YOU!"`).
   - **Continuation Heuristics:** Detects clause incompleteness (trailing hyphens `Wait-`, ellipses `...`, unclosed quotes/brackets, or conjunction endings `and`, `but`, `because`, `so`) and leading continuation tokens (lowercase letters, continuation keywords).
   - **Spatial Bounding Box Fusion:** Automatically unions child bubble bounding boxes into a unified convex rectangular envelope for camera focus while preserving individual bubble provenance in `fused_bubble_ids`.

2. **OCR Cleanup Layer (`backend/dialogue_engine.py` - `OCRCleanupLayer`):**
   - **Azure OpenAI Prompt Pipeline:** Configured with the standardized roadmap prompt:
     ```text
     Fix OCR mistakes. Preserve meaning. Do not rewrite.
     Correct:
     - Missing spaces
     - OCR mistakes
     - Broken punctuation
     - Vertical ordering issues
     ```
   - **Dual-Mode Cloud / Offline Fallback:** Queries Azure OpenAI (`AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`) or OpenAI API if configured. If offline or missing credentials, transparently falls back to a deterministic regex & heuristic cleaner with zero downtime.
   - **Deterministic Artifact Repair:** Separates smashed words (`IAMHERE` $\rightarrow$ `I AM HERE`, `YOUCANNOT` $\rightarrow$ `YOU CANNOT`, `THEREIS` $\rightarrow$ `THERE IS`), fixes character confusions (`wiI1` $\rightarrow$ `will`, `cIick` $\rightarrow$ `click`, `vvhat` $\rightarrow$ `what`, `corne` $\rightarrow$ `come`, `G0` $\rightarrow$ `GO`), collapses broken punctuation (`? !` $\rightarrow$ `?!`, `! !` $\rightarrow$ `!!`, `... .` $\rightarrow$ `...`), and restores isolated vertical pipes (`|` $\rightarrow$ `I`).

3. **Bubble Flow Graph (`backend/dialogue_engine.py` - `BubbleFlowGraph` & `BubbleNode`):**
   - **DAG Flow Architecture:** Models speech and narration as a Directed Acyclic Graph (DAG). Each `BubbleNode` records:
     - `id`: Unique sequence index
     - `page`, `panel_id`: Page and parent panel containment
     - `text`, `raw_text`: Reconstructed and pre-cleaned text
     - `bbox`: Normalized coordinates `[ymin, xmin, ymax, xmax]`
     - `speaker`, `speaker_confidence`, `speaker_method`: Speaker attribution details
     - `order`: Reading sequence order
     - `text_type`: `"dialogue"`, `"narration"`, `"sfx"`
     - `tail_vector`, `tail_direction`: Computed bubble pointer vector
     - `is_continuation`, `parent_bubble_id`: Multi-bubble chain links
   - **Directed Edge Types:**
     - `reading_flow`: Sequential transitions following Manga RTL or Webtoon ordering.
     - `continuation`: Split phrase continuations between bubbles spoken by the same character.
     - `reply_to`: Conversational turn transitions between different characters.
   - **Persistence:** Serialized and saved to `data/series/{slug}/chapters/{slug}/dialogue_graph.json` alongside `layout.json` and `timeline.json`.

4. **Multi-Modal Speaker Identification (`backend/dialogue_engine.py` - `SpeakerIdentifier`):**
   - **Bubble Tail Contour Geometry:** Fits an ellipse to bubble contours in OpenCV, calculates protrusion vectors beyond the mean radius, and computes normalized `[dx, dy]` directional vectors mapped to compass directions (`bottom-left`, `bottom-right`, `bottom`, `top-left`, etc.).
   - **Character Proximity Raycasting:** Projects tail vectors against character bounding boxes (`nearby_characters`) to calculate directional dot products, matching the target speaker with high confidence.
   - **Vocative & Context Analysis:** Detects direct character address (e.g., *"Hey Elma!"* indicates the speaker is **not** Elma), first-person internal thoughts, and series-specific cast heuristics.
   - **Turn Alternation:** Models conversational turn-taking between active protagonist, heroine, and rival roles.
   - **Standardized Output:** Returns `{ "speaker": "Elma", "confidence": 0.92, "method": "tail_proximity", "rationale": "..." }`.

### 3.15 Voice Intelligence Engine (Phase 3 V2 Architecture)

In alignment with **Phase 3 of the Manga Reader V2 Architecture and Development Roadmap**, the system introduces a dedicated voice intelligence, emotion analysis, dynamic prosody, and Kokoro audio directing subsystem:

1. **Emotion Detection Layer (`backend/voice_director.py` - `EmotionDetector`):**
   - **7 Canonical Emotions:** Classifies dialogue into `anger`, `fear`, `shock`, `joy`, `sadness`, `determination`, and `neutral`.
   - **Continuous Intensity Scoring:** Computes a calibrated float score ($0.0 \le \text{intensity} \le 1.0$) based on typographic exclamation weight (`!`, `!!`, `?!`, `...`), uppercase ratio, sentiment lexicon density, and strong affective keywords.
   - **Multimodal Context Clues:** Incorporates visual cues (`is_jagged_bubble`, `is_shaky_bubble`, `is_whisper_bubble`), comic sound effects, and character state.
   - **Explainable Rationale:** Provides structured diagnosis (`rationale`) explaining matched lexical indicators, font caps, and punctuation patterns.

2. **Character Voice Profiles (`backend/voice_director.py` - `CharacterVoiceProfile`):**
   - **Normalized Casting Model:** Encapsulates character audio identity:
     - `voice_model`: Target Kokoro ONNX voice ID (e.g., `am_adam`, `af_heart`, `am_michael`, `af_bella`) or Edge-TTS voice. Resolves legacy voice aliases (`kokoro_m_1` $\rightarrow$ `am_adam`, `kokoro_f_1` $\rightarrow$ `af_heart`).
     - `pitch_shift`: Base pitch adjustment in semitones (e.g. `0.0`, `-1.5`, `+2.0`), supporting string parsing (`+0Hz`, `-2Hz`).
     - `speed`: Base speech rate multiplier (e.g., `0.9` to `1.2`), supporting string percent formats (`+5%`, `-3%`).
     - `confidence`: Attribution confidence score ($0.0 - 1.0$) with UI confidence badges (`high`, `med`, `low`).
     - `role`, `gender`, `description`, `color`: Casting metadata and visual tag accents.
   - **Profile Persistence:** Saved per character in `data/series/{slug}/characters.json` and served via `/api/characters/{name}/profile`.

3. **Prosody Generation (`backend/voice_director.py` - `ProsodyGenerator`):**
   - **Dynamic Speed & Pitch Modulation:** Dynamically shifts pitch and pacing based on detected emotion and intensity:
     - *Anger / Shouting:* Increases pitch ($+1.0$ to $+3.0$ semitones) and accelerates speed ($1.08 \times$ to $1.25 \times$).
     - *Sadness / Solemnity:* Drops pitch ($-1.0$ to $-2.5$ semitones) and slows pacing ($0.82 \times$ to $0.92 \times$).
     - *Joy / Cheerful:* Elevates pitch ($+1.2$ to $+2.5$ semitones) and speeds up slightly ($1.05 \times$ to $1.15 \times$).
     - *Whispering / Secretive:* Drops pitch slightly ($-0.8$ semitones) and softens cadence ($0.88 \times$).
   - **Punctuation & Pause Modeling:** Calculates inter-clause and sentence-ending acoustic pauses:
     - Ellipses (`...`) $\rightarrow$ 420ms dramatic pause.
     - Commas (`,`), Semicolons (`;`), Colons (`:`) $\rightarrow$ 140ms cadence break.
     - Full Stops (`.`), Exclamations (`!`), Questions (`?`) $\rightarrow$ 260ms sentence boundary.
     - Em-dashes (`—`, `--`) $\rightarrow$ 300ms thought interruption.

4. **Kokoro Voice Director & Raw Waveform DSP (`backend/voice_director.py` - `KokoroVoiceDirector`):**
   - **6 Director Styles:** `angry`, `sad`, `cheerful`, `whispering`, `shouting`, `narration`.
   - **NumPy Audio DSP Pipeline:** Performs direct floating-point waveform processing without heavy external frameworks:
     - **Pitch Shifting:** Continuous time-domain linear resampling and length restoration.
     - **Dynamic Range Saturation:** Hyperbolic tangent soft-clipping (`np.tanh(samples * gain)`) for shouted lines, producing authentic comic combat distortion without harsh digital clipping.
     - **High-Frequency Attenuation:** Moving-average low-pass convolution filter for whisper intimacy.
     - **Volume Gain & RMS Limiting:** Prevents inter-sample peaks while boosting presence for climactic dialogue.
   - **Style-Aware Audio Caching:** Synthesized audio hashes incorporate text, voice model, pitch shift, director style, and intensity, guaranteeing immediate cache hits while preserving distinct expressive renditions.
 

### 3.16 Cinematic Intelligence Engine (Phase 4 V2 Architecture)

In alignment with **Phase 4 of the Manga Reader V2 Architecture and Development Roadmap**, the system features a dedicated autonomous cinematic directing, camera choreography, and environmental atmosphere engine:

1. **Scene Classification (`backend/cinematic_engine.py` - `SceneClassifier`):**
   - **6 Canonical Scene Types:** `battle`, `forest`, `dungeon`, `church`, `royal_hall`, and `slice_of_life`.
   - **Lexical & Visual Heuristic Scoring:** Analyzes dialogue text, visual sound effects (SFX), panel density, and chapter metadata against specialized domain lexicons to compute confidence scores ($0.0 - 1.0$).
   - **Temporal Smoothing & Hysteresis:** Implements sliding-window smoothing ($N=3$, history inertia factor $\alpha=0.65$) to eliminate rapid, jarring scene flickering between consecutive dialogue lines within the same panel sequence.
   - **Explainable Diagnostics:** Returns detected indicators, top matching keywords, and confidence metrics.

2. **Director AI (`backend/cinematic_engine.py` - `DirectorAI` & `DirectorCut`):**
   - **Multi-Modal Cinematography Mapping:** Maps active `(scene, canonical_emotion, intensity)` tuples to precise visual and acoustic camera directives:
     - `camera_style`: `fast_zoom`, `slow_pan`, `dramatic_dolly`, `whip_pan`, `establishing`.
     - `zoom_scale`: Contextual magnification ($1.15\times$ to $2.20\times$), scaling proportionally with emotional intensity.
     - `shake` & `shake_duration_ms`: Action-oriented micro-shake amplitude ($0.0 - 18.0\text{px}$) and decay window ($250\text{ms} - 800\text{ms}$).
     - `music_mood`: Ambient musical progression selector (`tense`, `peaceful`, `mysterious`, `dramatic`, `neutral`).
     - `vfx_mode`: Dynamic particle and visual filter (`particles`, `speedlines`, `vignette`, `divine`, `none`).
     - `settle_time_ms`: Pre-speech dynamic settle duration ($180\text{ms} - 550\text{ms}$) computed from spatial traversal distance.
     - `post_speech_hold_ms`: Post-dialogue cinematic pause ($100\text{ms} - 500\text{ms}$) before next panel transition.
   - **Rule Matrix Rules:**
     - High-intensity combat (`anger` / `shock` $\ge 0.6$ or `battle` scene) $\rightarrow$ `fast_zoom` ($1.9\times - 2.1\times$), violent screen shake ($8.0 - 16.0\text{px}$), `tense` music, `speedlines` VFX.
     - Climax / Confrontation (`determination` $\ge 0.7$) $\rightarrow$ `dramatic_dolly` ($1.8\times - 2.0\times$), `dramatic` music, `vignette` VFX.
     - Scene introductions & Narration $\rightarrow$ `establishing` shot ($1.15\times - 1.25\times$), wider context, `slow_pan`, `none`/`vignette` VFX.
     - Sacred / Cathedral (`church` / divine blessings) $\rightarrow$ `slow_pan`, `mysterious`/`peaceful` music, `divine` shimmer VFX.
     - Casual / Everyday (`slice_of_life`, `joy`) $\rightarrow$ `slow_pan`, `peaceful` music with warm Fmaj7-Cmaj7-Dm7-G7 arpeggios, subtle atmospheric dust particles.

3. **Dynamic Focus System (`backend/cinematic_engine.py` - `DynamicFocusSystem`):**
   - **Convex Bounding Hull:** Unifies parent panel boundaries and child speech bubble envelopes into a safe target geometry.
   - **Rack-Focus Cutout Geometry:** Computes sharp unblurred aperture cutouts (`x_pct`, `y_pct`, `w_pct`, `h_pct`) surrounded by cinematic depth-of-field background blur (`clip-path` polygon mask / backdrop blur).
   - **Edge-Safe Clamping:** Enforces safe padding margins ($0.04 \le x, y \le 0.96$) to prevent camera framing from clipping manga gutters or screen edges.
   - **Distance-Delta Travel Timing:** Evaluates Euclidean distance $\Delta d = \sqrt{(\Delta x)^2 + (\Delta y)^2}$ between consecutive focal points, calculating realistic camera transit travel times ($300\text{ms} - 850\text{ms}$) with dynamic settle buffer ($180\text{ms} - 550\text{ms}$).

4. **Voice-Synchronized Camera Protocol (`frontend/app.js` & `backend/cinematic_engine.py`):**
   - **Roadmap Section 17 Standard:** Replaces naive concurrent playback with a choreographed 3-stage execution pipeline:
     1. **Move Camera:** Camera smoothly pans, zooms, and transitions to target panel/bubble using CSS cubic-bezier curves (`cam-style-*`).
     2. **Dynamic Settle:** Enforces pre-speech hold (`settle_time_ms`, e.g., $250\text{ms} - 450\text{ms}$), allowing viewer attention to lock onto the character and speech bubble before sound begins.
     3. **Speak:** Triggers Kokoro neural TTS audio playback, subtitle HUD display, and emotion/scene mood badge lighting.
   - **Post-Speech Hold:** Maintains camera framing for `post_speech_hold_ms` after audio playback concludes before advancing to subsequent dialogue turns.

### 3.17 Audio Director & Multi-Channel Mixing Engine (Phase 5 V2 Architecture)

In alignment with **Phase 5 of the Manga Reader V2 Architecture and Development Roadmap**, the system introduces an adaptive procedural soundscape, 5-channel gain bus console, and intelligent dynamic voice ducking:

1. **Discrete 5-Channel Audio Bus Architecture (`frontend/audio_manager.js` & `backend/audio_director.py`):**
   - **`Master Bus` (`masterGain`):** Global hardware output summing all audio signals directly to the Web Audio destination.
   - **`Voice Bus` (`voiceGain`):** Dedicated dialogue bus routing Kokoro-82M ONNX / Edge-TTS audio elements.
   - **`BGM Bus` (`bgmGain`):** Musical chord progressions, melodic themes, and harmonic accompaniment.
   - **`Ambience Bus` (`ambienceGain`):** Dedicated environmental soundscapes (wind, rain, bird calls, cavern echoes, choral formants).
   - **`Combat SFX Bus` (`sfxGain`):** Dynamic comic sound effects (sword clashes, explosions, shield slams, whooshes, chimes).
   - **Discrete Gain Control & Metering:** Every channel supports individual volume calibration ($0.0 - 1.0$), instantaneous mute toggles, and animated LED VU level meters.

2. **Scene-Based Ambience Engine (`backend/audio_director.py` & `frontend/audio_manager.js` - Roadmap Section 18):**
   - **Church $\rightarrow$ Cathedral Choir:** Resonant dual bandpass formant filters ($800\text{Hz}$ / $1200\text{Hz}$) simulating human vocal choir vowels (Aah/Ooh) across slow choral chord stacks (C4-E4-G4-C5) with 8-second cathedral reverberation decay.
   - **Forest $\rightarrow$ Whispering Canopy & Birds:** Swept pink noise wind rustle layered with procedural FM bird calls (sinusoidal frequency-modulated trills at $2.6\text{kHz} - 3.4\text{kHz}$ with $28\text{Hz}$ vibrato rate).
   - **Dungeon $\rightarrow$ Caverns & Echoes:** Deep sub-bass cavern drone ($46.5\text{Hz}$) paired with high-$Q$ ($Q=18.0$) resonant water droplet pings and multi-tap delay echoes.
   - **Battle $\rightarrow$ War Drums & Combat Tension:** Rhythmic downward frequency-swept war drums ($88\text{Hz} \rightarrow 32\text{Hz}$) with syncopated taiko percussion pulses ($115\text{Hz} \rightarrow 42\text{Hz}$) building action tension.
   - **Royal Hall $\rightarrow$ Sovereign Strings:** Majestic chamber string chord progressions (D minor $\rightarrow$ Bb major $\rightarrow$ G minor $\rightarrow$ A major) with baroque harmonic sparkle.
   - **Slice of Life $\rightarrow$ Acoustic Warmth:** Relaxed Fmaj7-Cmaj7-Dm7-G7 acoustic guitar/harp arpeggios layered with gentle outdoor breeze.

3. **Intelligent Dynamic Ducking (`frontend/audio_manager.js` & `backend/audio_director.py` - Roadmap Section 19):**
   - **Concurrent 2-Bus Ducking:** When dialogue voice playback starts, the mixing engine automatically attenuates **both** `bgmGain` and `ambienceGain` by the configured ducking ratio (default $0.25$ / $-14\text{dB}$).
   - **Smooth Envelope Ramping:** Applies $120\text{ms}$ smooth linear ramp attack (`duckAudio(true)`) to prevent acoustic popping or sudden volume drops, and a $400\text{ms}$ smooth release ramp (`duckAudio(false)`) following the post-speech hold window.
   - **Zero Interruption on Pause:** Pausing playback or advancing panels immediately restores background audio levels.

4. **Studio Audio Mixer Console UI (`#modal-audio-mixer`):**
   - Glassmorphic studio mixing console with 5 vertical fader strips, mute buttons with active red indicators, and responsive gradient VU meters.
   - Global soundscape override dropdown (`Auto`, `Battle`, `Church`, `Forest`, `Dungeon`, `Royal Hall`, `Slice of Life`).
   - Ducking sensitivity controls (enable/disable toggle, $-10\text{dB}$ to $-20\text{dB}$ attenuation slider).
   - Audition test buttons (`Test SFX`, `Test Chime`) and reset defaults action.
   - Synchronized bidirectionally with `localStorage` and `GET/POST /api/audio/mixer`.

### 3.18 F5-TTS Voice Cloning Subsystem (Phase 6 V2 Architecture)

In alignment with **Phase 6 of the Manga Reader V2 Architecture and Development Roadmap (Roadmap Section 20)**, the platform integrates zero-shot voice cloning capabilities:

1. **Architecture & Sample Management (`backend/voice_cloner.py`):**
   - **`VoiceCloneProfile`:** Dataclass encapsulating `id`, `character_name`, `reference_audio_path`, `reference_text`, `pitch_offset`, `speed`, `similarity_weight`, `base_voice_model`, and status.
   - **Sample Ingestion (`data/voice_clones/samples/`):** Accepts 3–15 second audio samples (`.wav`, `.mp3`, `.ogg`, `.flac`), sanitizes header data, calculates duration via `soundfile`, and persists profile descriptors to `data/voice_clones/profiles.json`.
2. **Hybrid Synthesis & Fallback Adapter:**
   - Evaluates availability of local F5-TTS diffusion flow-matching weights. If installed with GPU acceleration, runs non-autoregressive flow-matching zero-shot generation.
   - If running in edge, CPU, or weight-deferred environments: executes hybrid neural synthesis using Kokoro-82M / Edge-TTS conditioned with the clone's customized acoustic parameters (pitch offset, speed, timbre mapping), ensuring instant responsiveness and 100% offline uptime with zero crashes.
3. **Voice Clone Studio Modal (`#modal-voice-clone`):**
   - Interactive glassmorphic modal with drag-and-drop reference audio dropzone, transcript input, fallback neural timbre selector, and pitch/speed sliders.
   - Active clone roster with audition playback preview, delete action, and instantaneous series cast assignment updating `characters.json`.

### 3.19 AI Narrator Mode Engine (Phase 6 V2 Architecture)

In alignment with **Phase 6 of the Manga Reader V2 Architecture and Development Roadmap (Roadmap Section 21)**, the platform introduces dynamic cinematic narrative prose expansion:

1. **Contextual Narrative Prose Transformation (`backend/narrator_engine.py`):**
   - Transforms dry comic dialogue lines (e.g. `Lord Edvan: "Leave immediately."`) into rich, third-person descriptive prose (e.g. *"Lord Edvan's voice echoed coldly through the gilded hall. 'Leave immediately.'"*).
   - Dynamically selects narrative framing clauses tailored to the active canonical scene (`battle`, `forest`, `dungeon`, `church`, `royal_hall`, `slice_of_life`) and emotional intensity (`anger`, `fear`, `shock`, `joy`, `sadness`, `determination`, `neutral`).
2. **3 Toggleable Reader Narrator Modes:**
   - **`off`:** Classic comic mode displaying raw speech bubbles.
   - **`subtitles_only`:** Subtitle HUD renders italicized narrative framing with golden glow above quoted dialogue while character voice speaks.
   - **`full_audio`:** Dual-voice audiobook synthesis coordinating the Narrator voice (`am_michael`) speaking lead framing prose followed by the character speaking their dialogue.
3. **In-Reader HUD Controls:**
   - Cinema Subtitle HUD cycle toggle button (`#btn-toggle-narrator-mode`) switching seamlessly between Off, Subtitles, and Full Audio modes with live feedback.

### 3.20 Personalized Reading Experience (Phase 6 V2 Architecture)

In alignment with **Phase 6 of the Manga Reader V2 Architecture and Development Roadmap (Roadmap Section 22)**, the system manages persistent user-tailored reading preferences:

1. **Centralized Preference Model (`backend/preferences.py`):**
   - `UserPreferences` schema persisting `preferred_speed` ($0.5\times - 2.5\times$), `preferred_zoom` ($1.0\times - 3.0\times$), `favorite_characters` (string array), `narrator_mode`, `reading_direction`, `theme`, and discrete audio levels to `data/settings.json`.
2. **Automated Reader Personalization:**
   - `preferred_speed` automatically conditions audio playback rate and TTS prosody.
   - `preferred_zoom` dynamically scales Director AI base camera framing across panels.
   - Favorited characters are highlighted with interactive golden star badges (`⭐`) across the Subtitle HUD, Cast Studio, and Settings Popover.
3. **Settings Popover Controls:**
   - Real-time sliders for reading speed and cinematic zoom scale with live value readouts and debounce persistence.
   - Interactive favorite characters chip manager allowing one-click removal and addition.

---

## 4. Backend Component Deep Dive

| File | Purpose & Architecture Role |
|------|-----------------------------|
| [backend/main.py](file:///d:/Games/Research/backend/main.py) | **FastAPI Core Application**. Defines REST endpoints, mounts static directories, manages startup background tasks for automatic Kokoro weight acquisition (`startup_event`), sequential crawling, chapter downloads, chapter deletion (`delete_chapter_assets`), chapter resync, series resync background worker (`run_series_resync_worker`), in-reader dialogue bubble updates & deletions (`/api/chapters/{slug}/bubble/*`), layout analysis (`/api/chapters/{slug}/layout`), local comic/chapter upload & folder import (`/api/series/{slug}/upload_chapter`, `/api/series/import_local`), voice clones API (`/api/voice/clones/*`), AI narrator API (`/api/narrator/*`), user preferences API (`/api/user/preferences`, `/api/user/favorites/*`), and application settings persistence. |
| [backend/voice_cloner.py](file:///d:/Games/Research/backend/voice_cloner.py) | **F5-TTS Voice Cloning Subsystem**. Manages custom clone profiles in `data/voice_clones/profiles.json`, audio sample ingestion in `data/voice_clones/samples/`, F5-TTS inference validation, and hybrid neural fallback to Kokoro-82M / Edge-TTS with character cast assignment. |
| [backend/narrator_engine.py](file:///d:/Games/Research/backend/narrator_engine.py) | **AI Narrator Mode Engine**. Transforms dialogue lines into rich third-person cinematic prose across canonical scenes and emotions, manages narrator mode state (`off`, `subtitles_only`, `full_audio`), and orchestrates dual-voice audiobook synthesis. |
| [backend/preferences.py](file:///d:/Games/Research/backend/preferences.py) | **Personalized Reading Experience Subsystem**. Manages `UserPreferences` (reading speed, camera zoom, favorite characters, audio levels), bounds clamping, and atomic disk persistence in `data/settings.json`. |
| [backend/config.py](file:///d:/Games/Research/backend/config.py) | **Global System Configuration**. Defines filesystem paths (`DATA_DIR`, `SERIES_DIR`, `AUDIO_DIR`, `SETTINGS_FILE`), manages `series_collection.json`, active series selection, dedicated series audio directories (`get_series_audio_dir`), and legacy path backwards-compatibility resolvers. |
| [backend/scraper.py](file:///d:/Games/Research/backend/scraper.py) | **Asynchronous Manga Scraper**. Fetches manga chapter indexes from Mangafreak with 301/302 redirect following (`follow_redirects=True`), protects against non-HTTP/local comic URLs with local disk fallback (`_get_local_chapters_fallback`), extracts page image links, downloads images concurrently with cache bypass support (`force_download`), and reports percentage progress callbacks. |
| [backend/layout_engine.py](file:///d:/Games/Research/backend/layout_engine.py) | **Computer Vision Comic Layout Engine**. Segments comic panels via OpenCV gutter detection and polygon approximation, extracts speech bubbles, rectangular narration boxes, and sound effects, and features a pluggable YOLO ONNX adapter. |
| [backend/reading_order_engine.py](file:///d:/Games/Research/backend/reading_order_engine.py) | **Direction-Aware Reading Order Engine**. Groups panels into tiers, computes Manga RTL vs. Webtoon top-to-bottom reading order, and establishes intra-panel hierarchical dialogue flow. |
| [backend/ocr_engine.py](file:///d:/Games/Research/backend/ocr_engine.py) | **Composite OCR Provider**. Orchestrates high-speed primary RapidOCR (ONNX Runtime, ~0.28s/page) with intelligent PaddleOCR fallback, multi-angle rotation voting (0°, 90°, 270°), standardized OCR item schemas, millisecond-precision latency tracking (`last_duration_ms`), and comprehensive runtime telemetry logging per page and chapter. |
| [backend/dialogue_engine.py](file:///d:/Games/Research/backend/dialogue_engine.py) | **Dialogue Intelligence & Flow Graph Engine**. Implements `BubbleNode` dataclass, `BubbleFlowGraph` DAG, `DialogueReconstructor` multi-bubble merging, `OCRCleanupLayer` Azure OpenAI / offline repair, and `SpeakerIdentifier` multi-modal attribution (tails, character proximity, vocatives, and turn-taking). |
| [backend/voice_director.py](file:///d:/Games/Research/backend/voice_director.py) | **Voice Intelligence & Director AI Engine**. Implements `EmotionDetector` (7 canonical emotions, intensity scoring, rule/lexicon engine), `CharacterVoiceProfile` (dataclass, normalization, alias resolver, JSON serialization), `ProsodyGenerator` (emotion-driven pitch/speed modulation and pause modeling), and `KokoroVoiceDirector` (6 director styles with raw waveform NumPy DSP: tanh saturation, resampling pitch shift, whisper filter). |
| [backend/cinematic_engine.py](file:///d:/Games/Research/backend/cinematic_engine.py) | **Cinematic Intelligence & Autonomous Director AI Engine**. Implements `SceneClassifier` (6 canonical scenes, lexicon & visual heuristic scoring, temporal smoothing/hysteresis), `DirectorAI` (multi-modal cinematography mapping emotion/scene/intensity to camera style, zoom, shake, settle time, VFX, and music mood), and `DynamicFocusSystem` (convex bounding hull union, rack-focus cutout aperture geometry, distance-delta camera travel timing). |
| [backend/audio_director.py](file:///d:/Games/Research/backend/audio_director.py) | **Audio Director & Mixing Configuration Subsystem**. Implements `AudioMixerConfig` (5 discrete gain channels: master, voice, bgm, ambience, sfx), dynamic ducking calculation, and canonical `AmbiencePreset` definitions across all 6 scenes (Cathedral Choir formants, Whispering Canopy & FM birds, Cavern Echoes & droplets, War Drums, Chamber Strings, Acoustic Warmth). |
| [backend/speech_engine.py](file:///d:/Games/Research/backend/speech_engine.py) | **AI Timeline Pipeline Orchestrator**. Runs Composite OCR, Layout Detection, Reading Order Engine, clusters text into speech bubbles, detects vertical vs horizontal layout, attributes speakers, directs voice parameters via `KokoroVoiceDirector`, evaluates scene & camera directives via `SceneClassifier` and `DirectorAI`, and executes batch TTS generation with forced re-synthesis capability (`force_audio`). |
| [backend/kokoro_engine.py](file:///d:/Games/Research/backend/kokoro_engine.py) | **Kokoro-82M ONNX Runtime & Directed Audio**. Provides local, zero-PyTorch neural text-to-speech synthesis using ONNX Runtime and soundfile, supports `pitch_shift`, `director_style`, and `intensity` via `KokoroVoiceDirector` DSP post-processing, voice alias mapping, background streamed weight downloader (`_download_file_sync`) with percentage tracking and temp-file validation, automated pre-synthesis text normalization (`normalize_text_for_tts`), and style-aware cache hashing. |
| [backend/voice_registry.py](file:///d:/Games/Research/backend/voice_registry.py) | **Voice Profile & Character Cast Registry**. Manages character voice profiles (`CharacterVoiceProfile`), canonical 7 emotions with continuous intensity scoring and legacy emotion backward-compatibility, formats Azure SSML prosody, normalizes input text before synthesis, and synthesizes audio with Kokoro or Edge-TTS fallback (`force=True` support). |
| [backend/ocr_cleaner.py](file:///d:/Games/Research/backend/ocr_cleaner.py) | **OCR Cleaning, Truecasing & Orientation Detection**. Implements `smart_truecase` converting ALL-CAPS dialogue to natural sentence case while preserving gaming acronyms (VR, HP, MP), `is_credits_or_metadata` filtering staff/discord watermarks, `is_vertical_aspect` (height > width * 1.8), `reconstruct_vertical_lines` single-character stack stitching, and punctuation preservation. |
| [backend/ai_reviewer.py](file:///d:/Games/Research/backend/ai_reviewer.py) | **Dialogue Post-Processor & Review Layer**. Applies smart truecasing to dialogue units, fixes broken word hyphens, merges split speech bubbles, removes leftover OCR colons and stray digit noise around pronouns, and normalizes comic dialogue punctuation. |
| [backend/motion_engine.py](file:///d:/Games/Research/backend/motion_engine.py) | **Kinetic Camera Trajectory Generator**. Computes viewport bounding transforms, bubble-blended focal centers, Ken Burns pan offsets, balanced zoom scaling (1.15x-2.2x), action screen shake values, integrates Director AI cuts (`fast_zoom`, `slow_pan`, `dramatic_dolly`, `whip_pan`, `establishing`), dynamic settle times, and rack focus cutouts. |
| [backend/migrate_data.py](file:///d:/Games/Research/backend/migrate_data.py) | **Data Migration Utility**. Migrates legacy single-series folders into the multi-series collection architecture (`data/series/<slug>`). |

---

## 5. Frontend Component Deep Dive

| File | Purpose & Architecture Role |
|------|-----------------------------|
| [frontend/index.html](file:///d:/Games/Research/frontend/index.html) | **Single Page Application Layout**. Contains Dashboard View (`#page-dashboard`), Reader View (`#page-reader`), Select & Download Chapters Modal (`#modal-chapter-download`), Dialogue Bubble Editor Modal (`#modal-bubble-editor`), Local Comic Archive Import Modal (`#modal-local-import`), Studio 5-Channel Audio Mixer Modal (`#modal-audio-mixer`), F5-TTS Voice Clone Studio Modal (`#modal-voice-clone`) with sample dropzone and clone roster, Cinema Subtitle HUD with speaker emotion badge (`#speaker-emotion-badge`), scene mood badge (`#scene-mood-badge`), favorite star button (`#btn-favorite-active-speaker`), narrator mode toggle (`#btn-toggle-narrator-mode`), and narrative framing container (`#narrator-framing-text`), Settings Popover with reading speed & zoom sliders and favorite character chips, Chapter Actions Menu, Voice Cast Studio Modal, Sequential Crawler Drawer, Dual Progress Widget, and Toast Container. |
| [frontend/app.js](file:///d:/Games/Research/frontend/app.js) | **MotionMangaApp Controller & ToastManager**. Controls playback state, timeline scrubbing, Phase 6 integration (`initPhase6Features`, `loadUserPreferences`, `toggleFavoriteCharacter`, `cycleNarratorMode`, `openVoiceCloneStudio`, `loadVoiceCloneProfiles`), Audio Mixer Modal events (`initAudioMixer`, `openAudioMixer`, `closeAudioMixer`), voice bus routing (`window.audioManager.connectVoiceElement`), dynamic ducking coordination, Voice-Synchronized Camera Protocol (`jumpToDialogue`), camera style CSS transforms, in-reader bubble editing, hotkey shortcuts, Voice Cast Studio persistence, theme application, and camera transforms. |
| [frontend/dashboard.js](file:///d:/Games/Research/frontend/dashboard.js) | **Series Library & Dashboard Manager**. Renders series grid cards with cover art, offline progress bars, manages the Chapter Selection & Batch Download Modal (`#modal-chapter-download`), manages Local Comic Archive & Folder Import Modal (`#modal-local-import`) with drag-and-drop `.cbz`/`.zip` processing, manages the Series Resync Modal (`#modal-series-resync`), and coordinates transitions between Dashboard and Reader views. |
| [frontend/audio_manager.js](file:///d:/Games/Research/frontend/audio_manager.js) | **Web Audio 5-Channel Soundscape & Mixing Engine**. Features discrete 5-channel gain graph (Master, Voice, BGM, Ambience, SFX), intelligent dynamic ducking attenuating BGM and Ambience during speech, procedural scene soundscapes (Church choir formants, Forest wind & FM bird chirps, Dungeon cavern drones & droplet echoes, Battle war drums, Royal Hall chamber strings, Slice of Life acoustic warmth), and action sound effects suite. |
| [frontend/parallax_vfx.js](file:///d:/Games/Research/frontend/parallax_vfx.js) | **Interactive 2.5D Parallax & VFX Engine**. Implements pointer-based tilt parallax, HTML5 canvas speedlines generator, atmospheric particle dust, and rack focus blur effects. |
| [frontend/progress_manager.js](file:///d:/Games/Research/frontend/progress_manager.js) | **Dual Real-time Progress Monitor**. Tracks both image download progress and Kokoro-82M TTS neural synthesis progress with an expandable/collapsible floating HUD widget during download and resync operations. |
| [frontend/style.css](file:///d:/Games/Research/frontend/style.css) | **Design System & Styling Architecture**. Comprehensive CSS variable tokens, glassmorphism components, studio audio mixer console styling (`.audio-mixer-card`, vertical faders, gradient VU meters), Voice Clone Studio modal styling (`.voice-clone-card`, dropzone, clone roster cards), AI Narrator Subtitle HUD typography (`.narrator-framing-text`, `.btn-subtitle-narrator-toggle`), golden favorite star styling (`.btn-favorite-speaker.is-favorite`), slide-in animations, responsive viewports, dialogue bubble editor styling with intensity and director tags, speaker emotion badge styling, scene mood badge styling, camera style timing classes, cast studio pitch and speed sliders, confidence pills, local comic archive dropzone, chapter selection modal styling, chapter actions popover, crawler quick action icons, series resync modal, softened rack focus blur, dynamic engine status pulse dots, and 6 custom color themes. |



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
Voice casting configuration and normalized character profiles:
```json
{
  "characters": {
    "Narrator": {
      "voice": "am_michael",
      "voice_model": "am_michael",
      "pitch_shift": -1.0,
      "speed": 0.95,
      "confidence": 0.98,
      "role": "narrator",
      "gender": "male",
      "description": "Cinematic storyteller explaining scene setting.",
      "pitch": "-2Hz",
      "rate": "-3%",
      "color": "#a855f7"
    },
    "Elma": {
      "voice": "am_adam",
      "voice_model": "am_adam",
      "pitch_shift": 0.0,
      "speed": 1.0,
      "confidence": 0.95,
      "role": "protagonist",
      "gender": "male",
      "description": "Exiled protagonist with deep game knowledge.",
      "pitch": "+0Hz",
      "rate": "+0%",
      "color": "#3b82f6"
    }
  }
}
```

### 6.3 `data/series/{slug}/chapters/{slug}/timeline.json`
Time-coded dialogue, bounding boxes, emotion intelligence, director styles, camera trajectory, and audio references:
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
      "voice_model": "am_michael",
      "emotion": "solemn",
      "canonical_emotion": "neutral",
      "intensity": 0.35,
      "emotion_rationale": "Calm scene exposition with low affective intensity",
      "pitch_shift": -0.5,
      "speed": 0.98,
      "director_style": "narration",
      "style": "narration",
      "scene": "church",
      "scene_confidence": 0.88,
      "camera_style": "establishing",
      "music_mood": "peaceful",
      "vfx_mode": "divine",
      "settle_time_ms": 320,
      "director_cut": {
        "camera_style": "establishing",
        "zoom_scale": 1.25,
        "shake": 0.0,
        "shake_duration_ms": 250,
        "music_mood": "peaceful",
        "vfx_mode": "divine",
        "settle_time_ms": 320,
        "post_speech_hold_ms": 350
      },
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
        "start": { "center_x": 0.50, "center_y": 0.275, "scale": 1.25 },
        "end": { "center_x": 0.48, "center_y": 0.260, "scale": 1.30 },
        "camera_style": "establishing",
        "settle_time_ms": 320,
        "rack_focus_cutout": { "x_pct": 5.0, "y_pct": 5.0, "w_pct": 85.0, "h_pct": 40.0 },
        "shake": 0.0,
        "shake_duration_ms": 250,
        "duration": 2.8
      }
    }
  ]
}
```

### 6.4 `data/series/{slug}/chapters/{slug}/layout.json`
Layout segmentation, panel bounds, speech bubbles, narration boxes, sound effects, and reading order:
```json
{
  "slug": "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge_1a",
  "reading_direction": "rtl",
  "pages": [
    {
      "page": 1,
      "width": 800,
      "height": 1200,
      "panels": [
        {
          "id": 0,
          "bbox": [50, 50, 450, 750],
          "normalized_bbox": [0.0625, 0.0417, 0.875, 0.3333],
          "polygon": [[50, 50], [750, 50], [750, 450], [50, 450]],
          "confidence": 0.92
        }
      ],
      "speech_bubbles": [
        {
          "id": 0,
          "panel_id": 0,
          "bbox": [120, 100, 220, 280],
          "normalized_bbox": [0.125, 0.10, 0.225, 0.0833],
          "type": "speech_bubble",
          "circularity": 0.78,
          "confidence": 0.93
        }
      ],
      "narration_boxes": [],
      "sfx": [],
      "reading_order": {
        "panel_order": [0],
        "bubble_order": [0]
      }
    }
  ]
}
```

### 6.5 `data/series/{slug}/chapters/{slug}/dialogue_graph.json`
Directed Acyclic Graph (DAG) modeling dialogue flow, reading order transitions, and multi-bubble continuity:
```json
{
  "nodes": [
    {
      "id": 0,
      "page": 1,
      "panel_id": 0,
      "text": "I WILL NEVER FORGIVE YOU!",
      "raw_text": "I WILL",
      "bbox": [0.10, 0.45, 0.40, 0.70],
      "speaker": "Elma",
      "speaker_confidence": 0.94,
      "speaker_method": "lexical_context",
      "order": 0,
      "text_type": "dialogue",
      "confidence": 0.95,
      "tail_vector": [-0.85, 0.52],
      "tail_direction": "bottom-left",
      "is_continuation": false,
      "parent_bubble_id": null,
      "connected_to": [1]
    }
  ],
  "edges": [
    { "source": 0, "target": 1, "relation": "reading_flow" },
    { "source": 0, "target": 2, "relation": "continuation" }
  ],
  "total_bubbles": 1
}
```

### 6.6 `data/settings.json` (Audio Mixer Configuration)
Global application settings including 5-channel audio bus levels, mute states, and dynamic ducking preferences:
```json
{
  "theme": "theme-midnight",
  "reading_direction": "rtl",
  "sfx_enabled": true,
  "bgm_enabled": true,
  "audio_mixer": {
    "master_volume": 1.0,
    "voice_volume": 1.0,
    "bgm_volume": 0.35,
    "ambience_volume": 0.45,
    "sfx_volume": 0.75,
    "master_muted": false,
    "voice_muted": false,
    "bgm_muted": false,
    "ambience_muted": false,
    "sfx_muted": false,
    "ducking_enabled": true,
    "ducking_attenuation_db": -14.0,
    "ducking_ratio": 0.25,
    "attack_ms": 120,
    "release_ms": 400,
    "scene_override": "auto"
  }
}
```

### 6.7 `data/voice_clones/profiles.json` (Voice Clone Registry Schema)
Custom cloned character voice profiles registered via reference audio samples or synthesis configurations:
```json
{
  "profiles": [
    {
      "id": "clone_6fa99e69",
      "name": "Eldritch Knight",
      "sample_path": "data/voice_clones/samples/sample_6fa99e69.wav",
      "reference_transcript": "I will tear through this darkness with my blade.",
      "pitch_offset": -2.0,
      "speed": 0.95,
      "similarity_weight": 0.9,
      "base_voice_model": "am_adam",
      "created_at": "2026-09-11T12:00:00.000000"
    }
  ]
}
```

### 6.8 `data/settings.json` (Unified User Reading Preferences Schema)
Personalized user preferences controlling pacing, camera zoom, narrator mode, favorite characters, and multi-channel audio levels:
```json
{
  "user_preferences": {
    "preferred_speed": 1.1,
    "preferred_zoom": 1.4,
    "narrator_mode": "subtitles_only",
    "favorite_characters": ["Elma", "Lucia"],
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
| `GET` | `/api/chapters/{slug}` | Returns detailed chapter metadata, timeline, layout data, and reading direction. |
| `GET` | `/api/chapters/{slug}/layout` | Returns layout analysis (panels, speech bubbles, narration boxes, sfx, and reading order). |
| `GET` | `/api/chapters/{slug}/dialogue_graph` | Returns chapter BubbleFlowGraph (DAG nodes, reading order, and continuity edges). |
| `POST` | `/api/dialogue/reconstruct` | Fuses multi-bubble dialogue fragments and generates DAG graph. |
| `POST` | `/api/dialogue/identify_speaker` | Multi-modal speaker attribution returning speaker name and confidence score. |
| `POST` | `/api/dialogue/clean` | Cleans OCR text via Azure OpenAI / OpenAI or deterministic local heuristic engine. |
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
| `POST` | `/api/voice/detect_emotion` | Analyzes dialogue text across 7 canonical emotions, calculates continuous intensity (0.0-1.0), and returns explainable rationale. |
| `POST` | `/api/voice/prosody` | Calculates dynamic speed, pitch modulation, and punctuation pause timings for dialogue. |
| `GET` | `/api/voice/director_styles` | Returns catalog of Kokoro voice director styles (`angry`, `sad`, `cheerful`, `whispering`, `shouting`, `narration`). |
| `POST` | `/api/voice/synthesize_directed` | Synthesizes directed speech with Kokoro Voice Director raw waveform DSP post-processing. |
| `GET` | `/api/characters/{name}/profile` | Retrieves normalized `CharacterVoiceProfile` for a series character. |
| `POST` | `/api/characters/{name}/profile` | Creates or updates normalized character voice profile (`voice_model`, `pitch_shift`, `speed`, `confidence`). |
| `POST` | `/api/cinematic/classify_scene` | Classifies dialogue text and context into canonical scene (`battle`, `forest`, `dungeon`, `church`, `royal_hall`, `slice_of_life`) with confidence and indicators. |
| `POST` | `/api/cinematic/direct` | Evaluates scene, canonical emotion, and intensity to generate a `DirectorCut` (camera style, zoom scale, shake, settle time, music mood, and VFX mode). |
| `POST` | `/api/cinematic/camera_keyframe` | Generates dynamic camera trajectory, bounding hull focus, settle timing, rack-focus cutout geometry, and screen shake. |
| `GET` | `/api/audio/mixer` | Returns 5-channel audio mixer levels, mute states, and dynamic ducking parameters. |
| `POST` | `/api/audio/mixer` | Updates 5-channel mixer levels, mute states, and ducking parameters. |
| `GET` | `/api/audio/ambience_presets` | Returns canonical scene ambience soundscape presets across all 6 scenes. |
| `GET` | `/api/audio/ambience_presets/{scene}` | Returns the soundscape preset for a specific scene. |
| `GET` | `/api/voice/clones` | Returns list of all custom voice clone profiles and F5-TTS / fallback engine readiness status. |
| `POST` | `/api/voice/clones` | Registers or updates a custom voice clone profile. |
| `GET` | `/api/voice/clones/{id}` | Retrieves a single voice clone profile by ID. |
| `DELETE` | `/api/voice/clones/{id}` | Deletes a voice clone profile and its reference audio sample file from disk. |
| `POST` | `/api/voice/clones/upload_sample` | Uploads reference audio sample (.wav/.mp3) and creates registered clone profile. |
| `POST` | `/api/voice/clones/{id}/synthesize` | Synthesizes speech using the specified clone profile (F5-TTS or neural fallback). |
| `POST` | `/api/voice/clones/{id}/assign` | Assigns clone profile to a character in the active series cast. |
| `POST` | `/api/narrator/expand` | Transforms dialogue into third-person cinematic narrative prose based on scene and emotion. |
| `GET` | `/api/narrator/settings` | Returns active narrator mode (`off`, `subtitles_only`, `full_audio`). |
| `POST` | `/api/narrator/settings` | Updates narrator mode setting and persists to user preferences. |
| `POST` | `/api/narrator/synthesize_full` | Synthesizes dual-voice audiobook narration audio (narrator lead-in + character speech). |
| `GET` | `/api/user/preferences` | Retrieves unified personalized reading preferences (speed, zoom, narrator mode, favorites, audio levels). |
| `POST` | `/api/user/preferences` | Updates and persists personalized reading preferences to `data/settings.json`. |
| `POST` | `/api/user/favorites/{character_name}` | Toggles favorite star status for a character. |
| `GET` | `/api/user/favorites` | Retrieves list of all user favorite characters with their voice profiles. |
| `POST` | `/api/depth/generate` | Generates a 2.5D depth map for the given image path and returns the path. |
| `POST` | `/api/colorization/generate` | Generates a colorized version of the given black-and-white manga page and returns the path. |
| `POST` | `/api/segmentation/generate` | Uses SAM to segment the foreground character and returns paths to the foreground mask and background. |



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
  
## 11. Recent Updates (September 2026)  
- OCR & Text Extraction: Refined detect_bubble_orientation logic in ocr_cleaner.py (adjusted threshold to =< 2.0) to prevent false-positive vertical classifications. Added missing bounding box dimension checks in speech_engine.py.  
- Download Pipeline: Made chapter slug matching case-insensitive in scraper.py to handle Mangafreak URL inconsistencies.  
- Configuration: Fixed set_active_series in config.py to properly handle dictionary payloads from the frontend. 
  
- Architecture: Migrated batch downloader and sequential worker state from in-memory global dictionaries to a persistent JSON state manager (data/worker_state.json) to survive server restarts.  
- Performance: Implemented asyncio.Semaphore(3) in scraper.py to enable concurrent page downloads, significantly speeding up chapter fetching.  
- Refactoring: Removed legacy dead code attribute_speaker from speech_engine.py as it was fully superseded by SpeakerIdentifier in dialogue_engine.py. 
  
- UI/UX: Added CSS keyframes for staggered fade-in entrance animations on dashboard manga covers and enhanced the glassmorphism backdrop-filters.  
- Backend Data: Migrated the BubbleNode dataclass in dialogue_engine.py to a strict Pydantic BaseModel to enforce strong typing and validation for the OCR pipeline.  
- Audio Polish: Replaced linear audio ducking curves with exponentialRampToValueAtTime in audio_manager.js for smoother, cinematic volume transitions during speech playback. 
  
- Phase 6 VFX Expansions: Added procedural renderSnow, renderAsh, and renderDustMotes weather effects to parallax_vfx.js, dispatched dynamically by scene mood parsing in app.js.  
- Phase 6 Narrator Enhancements: Expanded SCENE_EMOTION_TEMPLATES in narrator_engine.py with new 'sadness' and 'joy' cinematic prose mappings.  
- Phase 6 Profiles: Polished toggleFavoriteCharacter button in app.js with a visual CSS .pulse-anim callback upon successful API preference persistence. 
  
- Phase 7 Voice Reverb: Implemented synthetic computational voice reverb DSP in audio_manager.js using DelayNode and BiquadFilter loops. Dynamically triggered during church and dungeon scenes via app.js.  
- Phase 7 Camera Sync: Hardcoded 2.5s sweeps replaced with dynamic inline CSS transition-durations mapped perfectly to the TTS audio_duration.  
- Phase 7 UX: Added Vim-style keybindings (J, K) for dialogue navigation in app.js. 
