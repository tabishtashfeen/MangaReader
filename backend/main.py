import os
import sys
import re
import json
import shutil
import asyncio
import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import zipfile
import io
import time
from PIL import Image
from typing import Dict, Any, Optional, List, Tuple
from fastapi import FastAPI, HTTPException, BackgroundTasks, Body, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from backend.config import (
    SERIES_DIR, CHAPTERS_DIR, AUDIO_DIR, BASE_DIR, DATA_DIR,
    get_active_series, set_active_series, get_series_collection, save_series_collection,
    get_series_slug, get_series_title_from_slug, get_series_chapters_dir, find_chapter_dir,
    get_series_cache_file, get_series_audio_dir, get_series_dir
)
from backend.scraper import scraper
from backend.voice_registry import voice_registry, AVAILABLE_VOICES
from backend.speech_engine import speech_engine
from backend.motion_engine import motion_engine
from backend.kokoro_engine import kokoro_engine

app = FastAPI(
    title="Motion Manga AI",
    description="Immersive voiced & animated motion manga reader with persistent character TTS and sequential crawling.",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """Verify and initialize local AI engines in background on server startup."""
    if not kokoro_engine.is_available:
        print("[Startup] Kokoro ONNX model files missing. Launching automatic background downloader...")
        asyncio.create_task(kokoro_engine.download_weights_if_missing())
    else:
        print("[Startup] Kokoro ONNX model verified and ready.")

# Mount static asset directories
app.mount("/api/static/series", StaticFiles(directory=str(SERIES_DIR)), name="series_static")

@app.api_route("/api/static/audio/{full_path:path}", methods=["GET", "HEAD"])
async def serve_audio_static(full_path: str):
    """Serves audio from legacy AUDIO_DIR or locates it across series audio folders."""
    legacy_file = AUDIO_DIR / full_path
    if legacy_file.exists() and legacy_file.is_file():
        return FileResponse(legacy_file)
    if SERIES_DIR.exists():
        for s_dir in SERIES_DIR.iterdir():
            if s_dir.is_dir():
                candidate = s_dir / "audio" / full_path
                if candidate.exists() and candidate.is_file():
                    return FileResponse(candidate)
    raise HTTPException(status_code=404, detail="Audio file not found")

@app.get("/api/static/chapters/{full_path:path}")
async def serve_legacy_chapter_static(full_path: str):
    """Backwards-compatibility route for legacy /api/static/chapters URLs."""
    if CHAPTERS_DIR.exists():
        legacy = CHAPTERS_DIR / full_path
        if legacy.exists() and legacy.is_file():
            return FileResponse(legacy)
    parts = full_path.split("/", 1)
    if parts:
        slug = parts[0]
        ch_dir = find_chapter_dir(slug)
        if ch_dir and len(parts) > 1:
            target = ch_dir / parts[1]
            if target.exists() and target.is_file():
                return FileResponse(target)
    raise HTTPException(status_code=404, detail="Chapter static file not found")

# Sequential Auto-Downloader Worker State
sequential_worker = {
    "is_running": False,
    "current_slug": None,
    "completed_slugs": [],
    "total_target": 0
}

# Batch Chapter Downloader Worker State
batch_download_worker = {
    "is_running": False,
    "series_slug": None,
    "series_title": None,
    "current_slug": None,
    "current_index": 0,
    "total_target": 0,
    "completed_slugs": [],
    "failed_slugs": [],
    "queue": []
}

# Real-time Image Download & Kokoro TTS Progress State
download_progress = {
    "is_active": False,
    "slug": "",
    "chapter_title": "",
    "series_title": "",
    "phase": "idle",  # "downloading_pages", "running_ocr", "synthesizing_tts", "completed", "error"
    "pages_current": 0,
    "pages_total": 0,
    "pages_percent": 0,
    "tts_current": 0,
    "tts_total": 0,
    "tts_percent": 0,
    "tts_speaker": "",
    "tts_text": "",
    "tts_engine": "Kokoro-82M ONNX",
    "message": "Ready",
    "error": None
}

def update_download_page_progress(data: dict):
    download_progress["is_active"] = True
    download_progress["phase"] = "downloading_pages"
    download_progress["pages_current"] = data.get("current_page", 0)
    download_progress["pages_total"] = data.get("total_pages", 0)
    download_progress["pages_percent"] = data.get("percent", 0)
    download_progress["message"] = f"Downloading page {download_progress['pages_current']} of {download_progress['pages_total']}..."

def update_download_tts_progress(data: dict):
    download_progress["is_active"] = True
    download_progress["phase"] = data.get("phase", "synthesizing_tts")
    download_progress["tts_current"] = data.get("current", 0)
    download_progress["tts_total"] = data.get("total", 0)
    download_progress["tts_percent"] = data.get("percent", 0)
    download_progress["tts_speaker"] = data.get("speaker", "")
    download_progress["tts_text"] = data.get("text", "")
    download_progress["message"] = f"Kokoro TTS: line {download_progress['tts_current']}/{download_progress['tts_total']} ({download_progress['tts_speaker']})"


@app.get("/api/series/active")
def get_current_active_series():
    """Returns the currently active series record."""
    return get_active_series()

@app.post("/api/series/select")
def select_active_series(payload: dict = Body(...)):
    """Switches the active series and loads its characters and chapters."""
    url_or_slug = payload.get("url") or payload.get("slug")
    if not url_or_slug:
        raise HTTPException(status_code=400, detail="URL or slug required")
    active = set_active_series(url_or_slug)
    voice_registry.load_characters(active.get("slug", ""))
    return {"status": "selected", "series": active}

SETTINGS_FILE = DATA_DIR / "settings.json"
DEFAULT_SETTINGS = {
    "tts_engine": "kokoro",
    "reading_direction": "rtl",
    "theme": "theme-midnight",
    "sfx_enabled": True,
    "bgm_enabled": False,
    "auto_advance_delay": 3.0
}

def load_app_settings() -> Dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                return {**DEFAULT_SETTINGS, **saved}
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)

def save_app_settings(settings: Dict[str, Any]):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)

@app.get("/api/settings")
def get_settings():
    """Returns application-wide settings and audio/engine configurations."""
    current = load_app_settings()
    kokoro_info = kokoro_engine.get_status()
    return {
        "settings": current,
        "kokoro": kokoro_info
    }

@app.post("/api/settings")
def update_settings(payload: dict = Body(...)):
    """Updates global application settings."""
    current = load_app_settings()
    for k in ["tts_engine", "reading_direction", "theme", "sfx_enabled", "bgm_enabled", "auto_advance_delay"]:
        if k in payload:
            current[k] = payload[k]
    save_app_settings(current)
    return {"status": "updated", "settings": current}

@app.get("/api/kokoro/status")
def get_kokoro_status():
    """Returns the initialization and model status of the Kokoro ONNX TTS engine."""
    return kokoro_engine.get_status()

@app.post("/api/kokoro/download")
async def trigger_kokoro_download(background_tasks: BackgroundTasks):
    """Triggers background download of Kokoro model weights if missing."""
    background_tasks.add_task(kokoro_engine.download_weights_if_missing)
    return {"status": "download_started", "info": "Kokoro weights download running in background"}

@app.get("/api/voices")
def get_available_voices():
    """Returns all available high-quality neural voices for casting."""
    return AVAILABLE_VOICES

@app.get("/api/characters")
def get_characters(series_slug: Optional[str] = None):
    """Returns all recognized characters and their current voice assignments for active or requested series."""
    return voice_registry.get_all_characters(series_slug)

class VoiceUpdateRequest(BaseModel):
    voice: str
    pitch: Optional[str] = "+0Hz"
    rate: Optional[str] = "+0%"
    series_slug: Optional[str] = None

@app.post("/api/characters/{name}/voice")
def update_character_voice(name: str, payload: VoiceUpdateRequest):
    """Updates the voice assigned to a character and persists to series character config."""
    voice_registry.set_character_voice(name, payload.voice, payload.pitch, payload.rate, payload.series_slug)
    return {"status": "updated", "character": name, "voice": payload.voice}

class CharacterAddRequest(BaseModel):
    name: str
    voice: str
    description: Optional[str] = ""
    pitch: Optional[str] = "+0Hz"
    rate: Optional[str] = "+0%"
    color: Optional[str] = "#3b82f6"
    series_slug: Optional[str] = None

@app.post("/api/characters/add")
def add_character(payload: CharacterAddRequest):
    voice_registry.add_character(
        name=payload.name,
        voice_id=payload.voice,
        description=payload.description,
        pitch=payload.pitch,
        rate=payload.rate,
        color=payload.color,
        series_slug=payload.series_slug
    )
    return {"status": "added", "name": payload.name}

class AuditionRequest(BaseModel):
    voice_id: str

@app.post("/api/characters/audition")
async def audition_voice(payload: AuditionRequest):
    """Generates a sample voice preview clip for auditioning."""
    active = get_active_series()
    series_slug = active.get("slug") if active else None
    audio_path = await voice_registry.generate_audition(payload.voice_id, series_slug=series_slug)
    if SERIES_DIR in audio_path.parents:
        rel = audio_path.relative_to(SERIES_DIR).as_posix()
        return {"audio_url": f"/api/static/series/{rel}"}
    return {"audio_url": f"/api/static/audio/{audio_path.name}"}

class EmotionPreviewRequest(BaseModel):
    text: str
    speaker: Optional[str] = "Narrator"

@app.post("/api/dialogue/preview_emotion")
def preview_dialogue_emotion(payload: EmotionPreviewRequest):
    """Returns detected emotion, Azure style, SSML and prosody for given dialogue text."""
    emo_data = voice_registry.detect_emotion(payload.text, payload.speaker)
    ssml, meta = voice_registry.build_ssml(payload.text, payload.speaker)
    return {
        "text": payload.text,
        "speaker": payload.speaker,
        "emotion": emo_data["emotion"],
        "style": emo_data["style"],
        "pitch": meta["pitch"],
        "rate": meta["rate"],
        "ssml": ssml
    }

@app.get("/api/chapters")
def get_chapters(url: Optional[str] = None, slug: Optional[str] = None, refresh: bool = False):
    """Lists all chapters from the manga series with local cached statuses."""
    active = get_active_series() or {}
    clean_url = url.strip() if url else ""
    target_url = clean_url or (active.get("url") if not slug else None)
    if not target_url and slug:
        for s in get_series_collection():
            if s.get("slug") == slug:
                target_url = s.get("url")
                active = s
                break
        if not target_url or not target_url.startswith(("http://", "https://")):
            target_url = f"https://ww3.mangafreak.me/Manga/{slug}"
    
    if not target_url:
        target_url = active.get("url") or ""
        if not target_url and active.get("slug"):
            target_url = f"https://ww3.mangafreak.me/Manga/{active.get('slug')}"

    chapters = scraper.fetch_chapter_list(manga_url=target_url, force_refresh=refresh)
    
    # Check download status for each
    for c in chapters:
        ch_dir = find_chapter_dir(c["slug"])
        if ch_dir and (ch_dir / "chapter.json").exists():
            c["is_downloaded"] = True
            c["has_timeline"] = (ch_dir / "timeline.json").exists()
            try:
                with open(ch_dir / "chapter.json", "r", encoding="utf-8") as f:
                    c_meta = json.load(f)
                    c["page_count"] = c_meta.get("total_pages", len(c_meta.get("pages", [])))
            except Exception:
                pass
        else:
            c["is_downloaded"] = False
            c["has_timeline"] = False

    target_title = active.get("title") or get_series_title_from_slug(get_series_slug(target_url))
    return {
        "manga_title": target_title,
        "series_url": target_url,
        "series_slug": get_series_slug(target_url),
        "total_chapters": len(chapters),
        "chapters": chapters,
        "sequential_worker": sequential_worker,
        "batch_worker": batch_download_worker
    }

@app.get("/api/chapters/{slug}")
def get_chapter_details(slug: str):
    """
    Returns full chapter metadata, pages, dialogues, kinetic camera keyframes, and reading direction.
    """
    chapter_dir = find_chapter_dir(slug)
    if not chapter_dir or not (chapter_dir / "chapter.json").exists():
        raise HTTPException(status_code=404, detail="Chapter not downloaded yet. Please download it first.")

    meta_file = chapter_dir / "chapter.json"
    with open(meta_file, "r", encoding="utf-8") as f:
        meta = json.load(f)

    # Check for timeline
    timeline_file = chapter_dir / "timeline.json"
    timeline_data = []
    if timeline_file.exists():
        with open(timeline_file, "r", encoding="utf-8") as f:
            t_json = json.load(f)
            raw_items = t_json.get("timeline", [])
            for item in raw_items:
                # Add kinetic camera keyframes
                item["camera"] = motion_engine.generate_camera_keyframes(item)
                timeline_data.append(item)

    # Inject reading_direction from series collection so frontend can auto-apply RTL/LTR
    reading_direction = "rtl"
    for s in get_series_collection():
        s_slug = s.get("slug", "")
        if s_slug and (s_slug in slug or slug.startswith(s_slug)):
            if s.get("reading_direction"):
                reading_direction = s["reading_direction"]
            elif s.get("type") in ["manhua", "manhwa", "webtoon"]:
                reading_direction = "ltr"
            break

    return {
        **meta,
        "timeline": timeline_data,
        "reading_direction": reading_direction
    }

def natural_sort_key(s: str) -> List[Any]:
    """Natural alphanumeric sort key, so page_2 sorts before page_10."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', str(s))]

class BubbleUpdateRequest(BaseModel):
    bubble_id: str
    text: str
    speaker: Optional[str] = None
    emotion: Optional[str] = None
    style: Optional[str] = None
    resynthesize_audio: bool = True

class BubbleDeleteRequest(BaseModel):
    bubble_id: str

@app.post("/api/chapters/{slug}/bubble/update")
async def update_chapter_bubble(slug: str, payload: BubbleUpdateRequest):
    """
    Updates an individual dialogue bubble in timeline.json.
    Optionally re-synthesizes speech with Kokoro/Edge-TTS for instant in-reader voice update.
    """
    chapter_dir = find_chapter_dir(slug)
    if not chapter_dir:
        raise HTTPException(status_code=404, detail=f"Chapter '{slug}' not found")
    
    timeline_file = chapter_dir / "timeline.json"
    if not timeline_file.exists():
        raise HTTPException(status_code=404, detail=f"Timeline not found for chapter '{slug}'")

    with open(timeline_file, "r", encoding="utf-8") as f:
        t_json = json.load(f)

    timeline = t_json.get("timeline", [])
    target = None
    for item in timeline:
        if item.get("id") == payload.bubble_id:
            target = item
            break

    if not target:
        raise HTTPException(status_code=404, detail=f"Bubble '{payload.bubble_id}' not found in timeline")

    # Update text
    cleaned_text = payload.text.strip()
    if not cleaned_text:
        raise HTTPException(status_code=400, detail="Bubble text cannot be empty")
    target["text"] = cleaned_text

    # Update speaker
    if payload.speaker:
        target["speaker"] = payload.speaker.strip()
        target["voice"] = voice_registry.get_character_voice(target["speaker"])

    # Update emotion / style
    if payload.emotion:
        target["emotion"] = payload.emotion.strip()
    if payload.style:
        target["style"] = payload.style.strip()
    elif payload.emotion:
        target["style"] = payload.emotion.strip()

    # Determine series slug for audio storage
    series_slug = None
    for s in get_series_collection():
        s_slug = s.get("slug", "")
        if s_slug and (s_slug in slug or slug.startswith(s_slug)):
            series_slug = s_slug
            break

    # Re-synthesize audio if requested
    if payload.resynthesize_audio:
        try:
            audio_file = await voice_registry.synthesize_text(
                text=target["text"],
                character_name=target["speaker"],
                humanize=True,
                series_slug=series_slug,
                force=True
            )
            words = len(target["text"].split())
            duration = max(1.2, words * 0.42 + 0.6)
            if SERIES_DIR in audio_file.parents:
                rel_path = audio_file.relative_to(SERIES_DIR).as_posix()
                target["audio_url"] = f"/api/static/series/{rel_path}"
            else:
                target["audio_url"] = f"/api/static/audio/{audio_file.name}"
            target["audio_duration"] = round(duration, 2)
        except Exception as e:
            print(f"[BubbleUpdate] Audio re-synthesis error for {payload.bubble_id}: {e}")

    # Recompute camera keyframe for the modified bubble
    target["camera"] = motion_engine.generate_camera_keyframes(target)

    # Persist updated timeline
    with open(timeline_file, "w", encoding="utf-8") as f:
        json.dump(t_json, f, indent=2, ensure_ascii=False)

    return {
        "status": "success",
        "bubble": target,
        "message": "Dialogue bubble updated successfully"
    }

@app.post("/api/chapters/{slug}/bubble/delete")
def delete_chapter_bubble(slug: str, payload: BubbleDeleteRequest):
    """
    Deletes an individual dialogue bubble from timeline.json and adjusts reading orders.
    """
    chapter_dir = find_chapter_dir(slug)
    if not chapter_dir:
        raise HTTPException(status_code=404, detail=f"Chapter '{slug}' not found")
    
    timeline_file = chapter_dir / "timeline.json"
    if not timeline_file.exists():
        raise HTTPException(status_code=404, detail=f"Timeline not found for chapter '{slug}'")

    with open(timeline_file, "r", encoding="utf-8") as f:
        t_json = json.load(f)

    timeline = t_json.get("timeline", [])
    orig_len = len(timeline)
    timeline = [item for item in timeline if item.get("id") != payload.bubble_id]

    if len(timeline) == orig_len:
        raise HTTPException(status_code=404, detail=f"Bubble '{payload.bubble_id}' not found in timeline")

    # Re-index reading order
    for idx, item in enumerate(timeline):
        item["reading_order"] = idx + 1

    t_json["timeline"] = timeline
    t_json["total_dialogues"] = len(timeline)

    with open(timeline_file, "w", encoding="utf-8") as f:
        json.dump(t_json, f, indent=2, ensure_ascii=False)

    return {
        "status": "success",
        "deleted_bubble_id": payload.bubble_id,
        "remaining_count": len(timeline),
        "message": "Dialogue bubble deleted from timeline"
    }

@app.get("/api/download/progress")
def get_download_progress():
    """Returns real-time progress for page image downloads and Kokoro TTS speech synthesis."""
    return download_progress

@app.post("/api/chapters/{slug}/download")
async def download_single_chapter(slug: str):
    """Triggers downloading all pages for a specific chapter and synthesizing speech with Kokoro."""
    try:
        download_progress["is_active"] = True
        download_progress["slug"] = slug
        download_progress["chapter_title"] = slug.replace("_", " ")
        download_progress["phase"] = "downloading_pages"
        download_progress["pages_current"] = 0
        download_progress["pages_total"] = 0
        download_progress["pages_percent"] = 0
        download_progress["tts_current"] = 0
        download_progress["tts_total"] = 0
        download_progress["tts_percent"] = 0
        download_progress["error"] = None
        download_progress["message"] = f"Starting page download for {slug}..."

        res = await scraper.download_chapter(slug, progress_callback=update_download_page_progress)

        download_progress["phase"] = "running_ocr"
        download_progress["message"] = "Scanning panels with RapidOCR..."

        await speech_engine.generate_timeline_for_chapter(slug, force_rebuild=False, progress_callback=update_download_tts_progress)

        download_progress["phase"] = "completed"
        download_progress["pages_percent"] = 100
        download_progress["tts_percent"] = 100
        download_progress["message"] = "Download & Kokoro TTS complete!"
        download_progress["is_active"] = False
        return {"status": "success", "chapter": res}
    except Exception as e:
        download_progress["phase"] = "error"
        download_progress["error"] = str(e)
        download_progress["message"] = f"Download error: {str(e)}"
        download_progress["is_active"] = False
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/chapters/{slug}/process")
async def process_chapter_timeline(slug: str, force: bool = False):
    """Generates or regenerates OCR, dialogue detection, and Kokoro TTS for the chapter."""
    try:
        download_progress["is_active"] = True
        download_progress["slug"] = slug
        download_progress["chapter_title"] = slug.replace("_", " ")
        download_progress["phase"] = "running_ocr"
        download_progress["message"] = "Rebuilding timeline with Kokoro TTS..."

        timeline = await speech_engine.generate_timeline_for_chapter(slug, force_rebuild=force, progress_callback=update_download_tts_progress)

        download_progress["phase"] = "completed"
        download_progress["tts_percent"] = 100
        download_progress["message"] = "Kokoro TTS timeline rebuild complete!"
        download_progress["is_active"] = False
        return {"status": "success", "timeline": timeline}
    except Exception as e:
        download_progress["phase"] = "error"
        download_progress["error"] = str(e)
        download_progress["is_active"] = False
        raise HTTPException(status_code=500, detail=str(e))

def delete_chapter_assets(slug: str) -> Dict[str, Any]:
    """Deletes a chapter folder, purges unshared audio files, and updates series caches."""
    chapter_dir = find_chapter_dir(slug)
    if not chapter_dir or not chapter_dir.exists():
        raise HTTPException(status_code=404, detail=f"Chapter '{slug}' not found locally")

    # 1. Identify series slug and associated audio files from timeline
    series_slug = None
    if chapter_dir.parent.name == "chapters":
        series_slug = chapter_dir.parent.parent.name
    if not series_slug:
        for s in get_series_collection():
            s_slug = s.get("slug", "")
            if s_slug and (s_slug in slug or slug.startswith(s_slug)):
                series_slug = s_slug
                break
    if not series_slug:
        active = get_active_series()
        series_slug = active.get("slug") if active else None

    audio_files_to_check = set()
    timeline_file = chapter_dir / "timeline.json"
    if timeline_file.exists():
        try:
            with open(timeline_file, "r", encoding="utf-8") as f:
                t_data = json.load(f)
                for item in t_data.get("timeline", []):
                    a_url = item.get("audio_url", "")
                    if a_url:
                        audio_files_to_check.add(Path(a_url).name)
        except Exception:
            pass

    # 2. Delete the chapter directory
    shutil.rmtree(chapter_dir, ignore_errors=True)

    # 3. Purge audio files if no other remaining chapter in this series uses them
    if series_slug and audio_files_to_check:
        other_used_audio = set()
        series_ch_dir = get_series_chapters_dir(series_slug)
        if series_ch_dir.exists():
            for other_c in series_ch_dir.iterdir():
                if other_c.is_dir() and other_c.name != slug:
                    other_tf = other_c / "timeline.json"
                    if other_tf.exists():
                        try:
                            with open(other_tf, "r", encoding="utf-8") as f:
                                ot_data = json.load(f)
                                for o_item in ot_data.get("timeline", []):
                                    oa_url = o_item.get("audio_url", "")
                                    if oa_url:
                                        other_used_audio.add(Path(oa_url).name)
                        except Exception:
                            pass

        series_a_dir = get_series_audio_dir(series_slug)
        for a_fname in audio_files_to_check:
            if a_fname not in other_used_audio:
                target_audio = series_a_dir / a_fname
                if target_audio.exists():
                    try:
                        target_audio.unlink()
                    except Exception:
                        pass

    # 4. Update chapters_cache.json for this series
    if series_slug:
        cache_file = get_series_cache_file(series_slug)
        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    c_list = json.load(f)
                for c in c_list:
                    if c.get("slug") == slug:
                        c["is_downloaded"] = False
                        c["page_count"] = 0
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(c_list, f, indent=2)
            except Exception:
                pass

    # 5. Update series_collection.json downloaded_chapters
    collection = get_series_collection()
    for s in collection:
        if s.get("slug") == series_slug:
            d_ch = s.get("downloaded_chapters", [])
            if slug in d_ch:
                d_ch.remove(slug)
                s["downloaded_chapters"] = d_ch
                s["downloaded_count"] = len(d_ch)
    save_series_collection(collection)

    return {"status": "deleted", "slug": slug, "series_slug": series_slug}

@app.post("/api/chapters/{slug}/delete")
@app.delete("/api/chapters/{slug}")
def delete_chapter_endpoint(slug: str):
    """Removes a chapter's downloaded pages, timeline, and unshared audio files from disk."""
    return delete_chapter_assets(slug)

class ChapterResyncRequest(BaseModel):
    resync_images: bool = True
    resync_timeline: bool = True
    resync_audio: bool = True

@app.post("/api/chapters/{slug}/resync")
async def resync_chapter_endpoint(slug: str, payload: Optional[ChapterResyncRequest] = None):
    """Resynchronizes chapter assets: images, RapidOCR timeline, and Kokoro neural audio."""
    options = payload or ChapterResyncRequest()
    try:
        download_progress["is_active"] = True
        download_progress["slug"] = slug
        download_progress["chapter_title"] = slug.replace("_", " ")
        download_progress["error"] = None

        res_meta = None
        if options.resync_images:
            download_progress["phase"] = "downloading_pages"
            download_progress["message"] = f"Resyncing pages for {slug}..."
            res_meta = await scraper.download_chapter(slug, force_download=True, progress_callback=update_download_page_progress)

        timeline = None
        if options.resync_timeline or options.resync_audio:
            download_progress["phase"] = "running_ocr"
            download_progress["message"] = f"Resyncing OCR & Kokoro TTS for {slug}..."
            timeline = await speech_engine.generate_timeline_for_chapter(
                slug,
                force_rebuild=True,
                force_audio=options.resync_audio,
                progress_callback=update_download_tts_progress
            )

        download_progress["phase"] = "completed"
        download_progress["pages_percent"] = 100
        download_progress["tts_percent"] = 100
        download_progress["message"] = "Chapter resync complete!"
        download_progress["is_active"] = False

        return {
            "status": "success",
            "slug": slug,
            "resynced_images": options.resync_images,
            "resynced_timeline": options.resync_timeline,
            "resynced_audio": options.resync_audio,
            "meta": res_meta,
            "timeline": timeline
        }
    except Exception as e:
        download_progress["phase"] = "error"
        download_progress["error"] = str(e)
        download_progress["is_active"] = False
        raise HTTPException(status_code=500, detail=str(e))

series_resync_worker = {
    "is_running": False,
    "series_slug": None,
    "current_slug": None,
    "completed_slugs": [],
    "total_target": 0
}

async def run_series_resync_worker(
    target_slug: str,
    resync_images: bool = True,
    resync_timeline: bool = True,
    resync_audio: bool = True,
    refresh_catalog: bool = True
):
    """Background task that resyncs images, timeline, and audio across all downloaded chapters of a series."""
    series_resync_worker["is_running"] = True
    series_resync_worker["series_slug"] = target_slug
    series_resync_worker["completed_slugs"] = []

    matched_series = None
    for s in get_series_collection():
        if s.get("slug") == target_slug or s.get("url") == target_slug:
            matched_series = s
            break
    if not matched_series:
        matched_series = get_active_series()

    s_slug = matched_series.get("slug", target_slug)
    s_url = matched_series.get("url", "")
    s_title = matched_series.get("title", s_slug)

    # 1. Optionally refresh chapter catalog from source
    if refresh_catalog and s_url:
        try:
            download_progress["is_active"] = True
            download_progress["series_title"] = s_title
            download_progress["phase"] = "downloading_pages"
            download_progress["message"] = f"Refreshing catalog for {s_title}..."
            scraper.fetch_chapter_list(manga_url=s_url, force_refresh=True)
        except Exception as e:
            print(f"[SeriesResyncWorker] Notice during catalog refresh for {s_slug}: {e}")

    # 2. Identify all currently downloaded chapters
    downloaded_slugs = []
    series_ch_dir = get_series_chapters_dir(s_slug)
    if series_ch_dir.exists():
        for c_dir in sorted(series_ch_dir.iterdir()):
            if c_dir.is_dir() and (c_dir / "chapter.json").exists():
                downloaded_slugs.append(c_dir.name)

    if not downloaded_slugs and CHAPTERS_DIR.exists():
        for c_dir in CHAPTERS_DIR.glob(f"*{s_slug}*"):
            if (c_dir / "chapter.json").exists():
                downloaded_slugs.append(c_dir.name)

    series_resync_worker["total_target"] = len(downloaded_slugs)

    for ch_slug in downloaded_slugs:
        if not series_resync_worker["is_running"]:
            break
        series_resync_worker["current_slug"] = ch_slug
        download_progress["is_active"] = True
        download_progress["slug"] = ch_slug
        download_progress["series_title"] = s_title
        download_progress["chapter_title"] = ch_slug.replace("_", " ")

        try:
            if resync_images:
                download_progress["phase"] = "downloading_pages"
                download_progress["message"] = f"Resyncing pages for {ch_slug}..."
                await scraper.download_chapter(ch_slug, manga_url=s_url, force_download=True, progress_callback=update_download_page_progress)

            if resync_timeline or resync_audio:
                download_progress["phase"] = "running_ocr"
                download_progress["message"] = f"Resyncing OCR & Kokoro TTS for {ch_slug}..."
                await speech_engine.generate_timeline_for_chapter(
                    ch_slug,
                    force_rebuild=True,
                    force_audio=resync_audio,
                    progress_callback=update_download_tts_progress
                )

            series_resync_worker["completed_slugs"].append(ch_slug)
            await asyncio.sleep(1.0)
        except Exception as e:
            print(f"[SeriesResyncWorker] Error on {ch_slug}: {e}")
            download_progress["error"] = str(e)
            await asyncio.sleep(2.0)

    series_resync_worker["is_running"] = False
    series_resync_worker["current_slug"] = None
    download_progress["is_active"] = False
    download_progress["phase"] = "completed"
    download_progress["message"] = f"Resync complete for {s_title} ({len(series_resync_worker['completed_slugs'])} chapters)!"

class SeriesResyncRequest(BaseModel):
    url: Optional[str] = None
    slug: Optional[str] = None
    resync_images: bool = True
    resync_timeline: bool = True
    resync_audio: bool = True
    refresh_catalog: bool = True

@app.post("/api/series/resync")
def resync_series_endpoint(background_tasks: BackgroundTasks, payload: SeriesResyncRequest = Body(...)):
    """Triggers background resync of images, timeline, and audio for all downloaded chapters of a series."""
    url_or_slug = payload.slug or payload.url
    if not url_or_slug:
        active = get_active_series()
        url_or_slug = active.get("slug") or active.get("url")

    slug = get_series_slug(url_or_slug) if url_or_slug.startswith("http") else url_or_slug

    if not series_resync_worker["is_running"]:
        background_tasks.add_task(
            run_series_resync_worker,
            target_slug=slug,
            resync_images=payload.resync_images,
            resync_timeline=payload.resync_timeline,
            resync_audio=payload.resync_audio,
            refresh_catalog=payload.refresh_catalog
        )
        return {"status": "started", "series_slug": slug, "worker": series_resync_worker}
    else:
        return {"status": "busy", "message": "A series resync is already running.", "worker": series_resync_worker}

@app.get("/api/series/resync/status")
def get_series_resync_status():
    return series_resync_worker

async def run_sequential_downloader():
    """Background task that downloads chapters one by one continuously with dual progress."""
    sequential_worker["is_running"] = True
    active = get_active_series()
    chapters = scraper.fetch_chapter_list(active.get("url"))

    for c in chapters:
        if not sequential_worker["is_running"]:
            break
        slug = c["slug"]
        ch_dir = find_chapter_dir(slug)
        if not ch_dir or not (ch_dir / "chapter.json").exists():
            sequential_worker["current_slug"] = slug
            download_progress["is_active"] = True
            download_progress["slug"] = slug
            download_progress["chapter_title"] = c.get("title", slug)
            download_progress["series_title"] = active.get("title", "")
            download_progress["phase"] = "downloading_pages"
            try:
                print(f"[SequentialWorker] Downloading chapter: {c['title']}...")
                await scraper.download_chapter(slug, manga_url=active.get("url"), progress_callback=update_download_page_progress)
                download_progress["phase"] = "running_ocr"
                await speech_engine.generate_timeline_for_chapter(slug, progress_callback=update_download_tts_progress)
                sequential_worker["completed_slugs"].append(slug)
                download_progress["phase"] = "completed"
                await asyncio.sleep(1.5)
            except Exception as e:
                print(f"[SequentialWorker] Error on {slug}: {e}")
                download_progress["error"] = str(e)
                await asyncio.sleep(4.0)

    sequential_worker["is_running"] = False
    sequential_worker["current_slug"] = None
    download_progress["is_active"] = False

@app.post("/api/sequential/start")
def start_sequential_downloads(background_tasks: BackgroundTasks):
    """Starts the sequential chapter downloader in the background."""
    if not sequential_worker["is_running"]:
        background_tasks.add_task(run_sequential_downloader)
    return {"status": "started", "worker": sequential_worker}

@app.post("/api/sequential/stop")
def stop_sequential_downloads():
    """Stops the sequential chapter downloader."""
    sequential_worker["is_running"] = False
    download_progress["is_active"] = False
    return {"status": "stopping", "worker": sequential_worker}

async def run_batch_chapter_downloader(
    series_slug: str,
    series_url: Optional[str] = None,
    chapter_slugs: Optional[List[str]] = None
):
    """Background task that downloads a selected list of chapters with Dual progress (Pages + Kokoro TTS)."""
    batch_download_worker["is_running"] = True
    batch_download_worker["series_slug"] = series_slug
    batch_download_worker["completed_slugs"] = []
    batch_download_worker["failed_slugs"] = []
    batch_download_worker["queue"] = list(chapter_slugs or [])
    batch_download_worker["total_target"] = len(batch_download_worker["queue"])
    batch_download_worker["current_index"] = 0

    # Resolve series info
    matched_series = None
    for s in get_series_collection():
        if s.get("slug") == series_slug or s.get("url") == series_slug or get_series_slug(s.get("url", "")) == series_slug:
            matched_series = s
            break
    if not matched_series:
        matched_series = get_active_series()

    s_url = series_url or matched_series.get("url", "")
    s_title = matched_series.get("title", series_slug)
    batch_download_worker["series_title"] = s_title

    queue = list(batch_download_worker["queue"])
    for idx, slug in enumerate(queue, start=1):
        if not batch_download_worker["is_running"]:
            print("[BatchDownloader] Worker cancellation requested. Halting queue.")
            break

        batch_download_worker["current_slug"] = slug
        batch_download_worker["current_index"] = idx

        ch_title = slug.replace("_", " ")

        download_progress["is_active"] = True
        download_progress["slug"] = slug
        download_progress["chapter_title"] = ch_title
        download_progress["series_title"] = s_title
        download_progress["phase"] = "downloading_pages"
        download_progress["pages_current"] = 0
        download_progress["pages_total"] = 0
        download_progress["pages_percent"] = 0
        download_progress["tts_current"] = 0
        download_progress["tts_total"] = 0
        download_progress["tts_percent"] = 0
        download_progress["error"] = None
        download_progress["message"] = f"[{idx}/{len(queue)}] Downloading pages for {ch_title}..."

        try:
            print(f"[BatchDownloader] Starting chapter {slug} ({idx}/{len(queue)})...")
            await scraper.download_chapter(slug, manga_url=s_url, progress_callback=update_download_page_progress)

            download_progress["phase"] = "running_ocr"
            download_progress["message"] = f"[{idx}/{len(queue)}] Scanning panels & Kokoro TTS for {ch_title}..."
            await speech_engine.generate_timeline_for_chapter(slug, progress_callback=update_download_tts_progress)

            batch_download_worker["completed_slugs"].append(slug)
            download_progress["phase"] = "completed"
            download_progress["pages_percent"] = 100
            download_progress["tts_percent"] = 100
            download_progress["message"] = f"Completed {ch_title} ({idx}/{len(queue)})"

            # Synchronize series_collection.json
            collection = get_series_collection()
            for s in collection:
                if s.get("slug") == series_slug or get_series_slug(s.get("url", "")) == series_slug:
                    cur_d = set(s.get("downloaded_chapters", []))
                    cur_d.add(slug)
                    s["downloaded_chapters"] = sorted(list(cur_d))
                    s["downloaded_count"] = len(s["downloaded_chapters"])
                    break
            save_series_collection(collection)

            await asyncio.sleep(1.0)
        except Exception as e:
            print(f"[BatchDownloader] Error downloading {slug}: {e}")
            batch_download_worker["failed_slugs"].append({"slug": slug, "error": str(e)})
            download_progress["error"] = str(e)
            await asyncio.sleep(2.0)

    batch_download_worker["is_running"] = False
    batch_download_worker["current_slug"] = None
    download_progress["is_active"] = False
    download_progress["phase"] = "completed"
    download_progress["message"] = f"Batch download finished! {len(batch_download_worker['completed_slugs'])}/{len(queue)} chapters ready."

class BatchDownloadRequest(BaseModel):
    series_slug: Optional[str] = None
    series_url: Optional[str] = None
    chapter_slugs: List[str]

@app.post("/api/chapters/batch_download")
def start_batch_download(background_tasks: BackgroundTasks, payload: BatchDownloadRequest = Body(...)):
    """Triggers background download and Kokoro TTS processing for a list of selected chapters."""
    if not payload.chapter_slugs:
        raise HTTPException(status_code=400, detail="No chapters specified for download.")

    series_slug = payload.series_slug
    if not series_slug and payload.series_url:
        series_slug = get_series_slug(payload.series_url)
    if not series_slug:
        active = get_active_series()
        series_slug = active.get("slug")

    if batch_download_worker["is_running"]:
        return {
            "status": "busy",
            "message": "A batch download is already running.",
            "worker": batch_download_worker
        }

    background_tasks.add_task(
        run_batch_chapter_downloader,
        series_slug=series_slug,
        series_url=payload.series_url,
        chapter_slugs=payload.chapter_slugs
    )
    return {
        "status": "started",
        "series_slug": series_slug,
        "total": len(payload.chapter_slugs),
        "chapters": payload.chapter_slugs,
        "worker": batch_download_worker
    }

@app.get("/api/chapters/batch_download/status")
def get_batch_download_status():
    """Returns the current status of the batch download worker."""
    return batch_download_worker

@app.post("/api/chapters/batch_download/stop")
def stop_batch_download():
    """Stops the batch download worker and clears active task."""
    batch_download_worker["is_running"] = False
    download_progress["is_active"] = False
    return {"status": "stopping", "worker": batch_download_worker}


@app.post("/api/add_series")
def add_series(payload: dict = Body(...)):
    """Add a new manga/manhua/manhwa series URL.
    Detects type based on URL patterns and auto-fetches title & chapter count.
    """
    url = payload.get("url", "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")
    
    type_map = {
        "manga": r"/Manga/",
        "manhua": r"/Manhua/",
        "manhwa": r"/Manhwa/"
    }
    detected_type = "manga"
    for t, pattern in type_map.items():
        if re.search(pattern, url, re.IGNORECASE):
            detected_type = t
            break

    slug = get_series_slug(url)
    collection = get_series_collection()
    if any(item.get("url") == url or item.get("slug") == slug for item in collection):
        raise HTTPException(status_code=400, detail="Series URL already exists")

    derived_title = get_series_title_from_slug(slug)
    total_ch = 0
    try:
        chapters = scraper.fetch_chapter_list(manga_url=url)
        total_ch = len(chapters)
    except Exception as e:
        print(f"[AddSeries] Scrape notice for {url}: {e}")

    record = {
        "url": url,
        "title": derived_title,
        "slug": slug,
        "type": detected_type,
        "is_active": False,
        "added_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "total_chapters": total_ch,
        "last_read_chapter": None,
        "downloaded_chapters": []
    }

    collection.append(record)
    save_series_collection(collection)
    return {"status": "added", "record": record}

@app.get("/api/sequential/status")
def get_sequential_status():
    return sequential_worker

@app.get("/api/series")
def get_series():
    """Return list of series with cover image, total chapters, and progress info as JSON."""
    collection = get_series_collection()
    for s in collection:
        slug = s.get("slug", "")
        d_ch = []
        cover_image = ""
        series_ch_dir = get_series_chapters_dir(slug)

        if series_ch_dir.exists():
            for c_dir in sorted(series_ch_dir.iterdir()):
                if c_dir.is_dir() and (c_dir / "chapter.json").exists():
                    d_ch.append(c_dir.name)
                    if not cover_image and (c_dir / "pages").exists():
                        pages = sorted((c_dir / "pages").glob("*.jpg")) + sorted((c_dir / "pages").glob("*.png"))
                        if pages:
                            cover_image = f"/api/static/series/{slug}/chapters/{c_dir.name}/pages/{pages[0].name}"

        if CHAPTERS_DIR.exists():
            for c_dir in CHAPTERS_DIR.glob(f"*{slug}*"):
                if (c_dir / "chapter.json").exists():
                    d_ch.append(c_dir.name)
                    if not cover_image and (c_dir / "pages").exists():
                        pages = sorted((c_dir / "pages").glob("*.jpg")) + sorted((c_dir / "pages").glob("*.png"))
                        if pages:
                            cover_image = f"/api/static/chapters/{c_dir.name}/pages/{pages[0].name}"

        s["downloaded_chapters"] = sorted(list(set(d_ch)))
        s["downloaded_count"] = len(s["downloaded_chapters"])
        s["cover_image"] = cover_image or s.get("cover_image", "")

        # Total chapters from cache if available
        cache_file = get_series_cache_file(slug)
        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    c_data = json.load(f)
                    if isinstance(c_data, list):
                        s["total_chapters"] = len(c_data)
                    elif isinstance(c_data, dict) and "chapters" in c_data:
                        s["total_chapters"] = len(c_data["chapters"])
            except Exception:
                pass

    return collection

@app.post("/api/series/track")
def track_series(payload: dict = Body(...)):
    """Update last_read_chapter for a series. Expects {"url": ..., "last_read_chapter": int}"""
    url = payload.get("url")
    chapter = payload.get("last_read_chapter")
    if not url:
        raise HTTPException(status_code=400, detail="URL required")
    collection = get_series_collection()
    for s in collection:
        if s.get("url") == url or s.get("slug") == url:
            s["last_read_chapter"] = str(chapter)
            break
    else:
        raise HTTPException(status_code=404, detail="Series not found")
    save_series_collection(collection)
    return {"status": "tracked", "url": url, "last_read_chapter": chapter}

@app.post("/api/series/download_all")
def download_all_series(background_tasks: BackgroundTasks, payload: dict = Body(...)):
    """Trigger download of all chapters for a series."""
    url = payload.get("url")
    if not url:
        raise HTTPException(status_code=400, detail="URL required")
    set_active_series(url)
    if not sequential_worker["is_running"]:
        background_tasks.add_task(run_sequential_downloader)
    return {"status": "download_started", "url": url, "worker": sequential_worker}

@app.post("/api/series/delete")
def delete_series(payload: dict = Body(...)):
    """Remove a series from the collection."""
    url = payload.get("url")
    if not url:
        raise HTTPException(status_code=400, detail="URL required")
    collection = get_series_collection()
    was_active = False
    new_collection = []
    for s in collection:
        if s.get("url") == url or s.get("slug") == url:
            if s.get("is_active"):
                was_active = True
        else:
            new_collection.append(s)
    
    if was_active and new_collection:
        new_collection[0]["is_active"] = True

def extract_images_from_zip(zip_bytes: bytes) -> List[Tuple[str, bytes]]:
    """Extracts valid image files from a zip/cbz archive, sorted naturally."""
    valid_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    images = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = [
            n for n in zf.namelist()
            if not n.startswith("__MACOSX")
            and not Path(n).name.startswith(".")
            and Path(n).suffix.lower() in valid_exts
        ]
        names.sort(key=natural_sort_key)
        for name in names:
            images.append((name, zf.read(name)))
    return images

def extract_images_from_folder(folder_path: str) -> List[Tuple[str, bytes]]:
    """Reads all image files from a local directory, sorted naturally."""
    p = Path(folder_path)
    if not p.exists() or not p.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder '{folder_path}' does not exist or is not a directory")
    valid_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    img_paths = [f for f in p.iterdir() if f.is_file() and f.suffix.lower() in valid_exts]
    img_paths.sort(key=lambda x: natural_sort_key(x.name))
    images = []
    for fp in img_paths:
        with open(fp, "rb") as f:
            images.append((fp.name, f.read()))
    return images

def save_chapter_images_and_metadata(series_slug: str, ch_slug: str, chapter_title: str, images: List[Tuple[str, bytes]]) -> dict:
    """Saves extracted images, generates chapter.json, and updates series caches."""
    if not images:
        raise HTTPException(status_code=400, detail="No valid images (.jpg, .png, .webp, .bmp) found in archive")

    ch_dir = get_series_chapters_dir(series_slug) / ch_slug
    pages_dir = ch_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pages_meta = []
    first_page_path = None

    for idx, (orig_name, img_data) in enumerate(images):
        ext = Path(orig_name).suffix.lower()
        if ext == ".jpeg":
            ext = ".jpg"
        fn = f"page_{idx+1:03d}{ext}"
        page_file = pages_dir / fn
        with open(page_file, "wb") as f:
            f.write(img_data)

        if idx == 0:
            first_page_path = page_file

        w, h = 800, 1200
        try:
            with Image.open(page_file) as im:
                w, h = im.size
        except Exception:
            pass

        rel_path = f"/api/static/series/{series_slug}/chapters/{ch_slug}/pages/{fn}"
        pages_meta.append({
            "index": idx + 1,
            "filename": fn,
            "rel_path": rel_path,
            "url": "",
            "width": w,
            "height": h
        })

    # Save chapter.json
    ch_meta = {
        "slug": ch_slug,
        "title": chapter_title,
        "read_url": "",
        "downloaded_at": time.time(),
        "total_pages": len(pages_meta),
        "pages": pages_meta
    }
    with open(ch_dir / "chapter.json", "w", encoding="utf-8") as f:
        json.dump(ch_meta, f, indent=2, ensure_ascii=False)

    # Set cover image if missing
    s_dir = get_series_dir(series_slug)
    series_cover = s_dir / "cover.jpg"
    if not series_cover.exists() and first_page_path:
        try:
            shutil.copy(first_page_path, series_cover)
        except Exception:
            pass

    # Update chapters_cache.json
    cache_file = get_series_cache_file(series_slug)
    cache_list = []
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cache_list = json.load(f)
        except Exception:
            cache_list = []

    existing = False
    for item in cache_list:
        if item.get("slug") == ch_slug:
            item["title"] = chapter_title
            item["downloaded"] = True
            item["page_count"] = len(pages_meta)
            existing = True
            break
    if not existing:
        cache_list.append({
            "title": chapter_title,
            "slug": ch_slug,
            "url": "",
            "downloaded": True,
            "page_count": len(pages_meta)
        })
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(cache_list, f, indent=2, ensure_ascii=False)

    # Update series_collection.json
    collection = get_series_collection()
    for s in collection:
        if s.get("slug") == series_slug:
            d_ch = s.get("downloaded_chapters", [])
            if ch_slug not in d_ch:
                d_ch.append(ch_slug)
                s["downloaded_chapters"] = sorted(d_ch)
                s["downloaded_count"] = len(s["downloaded_chapters"])
            s["total_chapters"] = max(s.get("total_chapters", 0), len(cache_list))
    save_series_collection(collection)

    return ch_meta

@app.post("/api/series/{slug}/upload_chapter")
async def upload_series_chapter(
    slug: str,
    file: UploadFile = File(...),
    chapter_title: str = Form(...),
    process_speech: bool = Form(False)
):
    """
    Uploads a .cbz or .zip comic archive as a chapter for the specified series.
    Extracts pages with natural ordering, writes chapter.json, and optionally processes OCR & Kokoro TTS.
    """
    clean_title = chapter_title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Chapter title cannot be empty")
    
    clean_ch_slug = re.sub(r'[^a-zA-Z0-9_-]', '_', clean_title).strip('_')
    full_ch_slug = f"{slug}_{clean_ch_slug}"

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        images = extract_images_from_zip(content)
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid .zip or .cbz archive")

    meta = save_chapter_images_and_metadata(slug, full_ch_slug, clean_title, images)

    if process_speech:
        try:
            await speech_engine.generate_timeline_for_chapter(full_ch_slug, series_slug=slug, force_rebuild=True)
        except Exception as e:
            print(f"[UploadChapter] Speech processing note: {e}")

    return {
        "status": "success",
        "series_slug": slug,
        "chapter_slug": full_ch_slug,
        "total_pages": meta["total_pages"],
        "message": f"Successfully imported {meta['total_pages']} pages for '{clean_title}'"
    }

@app.post("/api/series/{slug}/import_folder")
async def import_folder_chapter(slug: str, payload: dict = Body(...)):
    """
    Imports a local directory of images as a chapter for the given series.
    """
    chapter_title = payload.get("chapter_title", "").strip()
    folder_path = payload.get("folder_path", "").strip()
    process_speech = payload.get("process_speech", False)

    if not chapter_title:
        raise HTTPException(status_code=400, detail="Chapter title is required")
    if not folder_path:
        raise HTTPException(status_code=400, detail="Folder path is required")

    clean_ch_slug = re.sub(r'[^a-zA-Z0-9_-]', '_', chapter_title).strip('_')
    full_ch_slug = f"{slug}_{clean_ch_slug}"

    images = extract_images_from_folder(folder_path)
    meta = save_chapter_images_and_metadata(slug, full_ch_slug, chapter_title, images)

    if process_speech:
        try:
            await speech_engine.generate_timeline_for_chapter(full_ch_slug, series_slug=slug, force_rebuild=True)
        except Exception as e:
            print(f"[ImportFolder] Speech processing note: {e}")

    return {
        "status": "success",
        "series_slug": slug,
        "chapter_slug": full_ch_slug,
        "total_pages": meta["total_pages"],
        "message": f"Successfully imported {meta['total_pages']} pages for '{chapter_title}'"
    }

@app.post("/api/series/import_local")
async def import_local_series(
    title: str = Form(...),
    series_type: str = Form("manga"),
    reading_direction: str = Form("rtl"),
    file: UploadFile = File(...),
    chapter_title: str = Form("Chapter 1"),
    process_speech: bool = Form(False)
):
    """
    Creates a new local series and imports its initial chapter from a .cbz / .zip archive.
    """
    clean_title = title.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Series title is required")

    series_slug = re.sub(r'[^a-zA-Z0-9_-]', '_', clean_title).strip('_')
    collection = get_series_collection()
    if any(s.get("slug") == series_slug for s in collection):
        raise HTTPException(status_code=400, detail=f"Series with slug '{series_slug}' already exists")

    # Add series record
    record = {
        "url": f"local://{series_slug}",
        "title": clean_title,
        "slug": series_slug,
        "type": series_type.lower() if series_type in ["manga", "manhwa", "manhua", "webtoon"] else "manga",
        "reading_direction": reading_direction.lower() if reading_direction in ["rtl", "ltr"] else "rtl",
        "is_active": True,
        "added_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "total_chapters": 1,
        "last_read_chapter": None,
        "downloaded_chapters": [],
        "downloaded_count": 0
    }
    collection.append(record)
    save_series_collection(collection)

    # Set as active series
    set_active_series(series_slug)

    # Extract chapter
    clean_ch_title = chapter_title.strip() or "Chapter 1"
    clean_ch_slug = re.sub(r'[^a-zA-Z0-9_-]', '_', clean_ch_title).strip('_')
    full_ch_slug = f"{series_slug}_{clean_ch_slug}"

    content = await file.read()
    try:
        images = extract_images_from_zip(content)
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid .zip or .cbz archive")

    meta = save_chapter_images_and_metadata(series_slug, full_ch_slug, clean_ch_title, images)

    if process_speech:
        try:
            await speech_engine.generate_timeline_for_chapter(full_ch_slug, series_slug=series_slug, force_rebuild=True)
        except Exception as e:
            print(f"[ImportLocalSeries] Speech processing note: {e}")

    return {
        "status": "success",
        "series": record,
        "chapter_slug": full_ch_slug,
        "total_pages": meta["total_pages"],
        "message": f"Successfully created local series '{clean_title}' with {meta['total_pages']} pages"
    }

# Serve Frontend static directory if it exists
frontend_dir = BASE_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="frontend_static")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = frontend_dir / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(frontend_dir / "index.html")
