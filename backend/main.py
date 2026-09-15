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
from backend.voice_director import (
    emotion_detector, prosody_generator, kokoro_voice_director,
    CharacterVoiceProfile, CANONICAL_EMOTIONS, DIRECTOR_STYLES
)
from backend.cinematic_engine import (
    scene_classifier, director_ai, dynamic_focus_system, CANONICAL_SCENES
)
from backend.audio_director import (
    audio_director, CANONICAL_AMBIENCE_PRESETS
)
from backend.voice_cloner import (
    voice_cloner, VoiceCloneProfile
)
from backend.narrator_engine import (
    narrator_engine, NarratorExpansion, VALID_NARRATOR_MODES
)
from backend.preferences import (
    preferences_manager, UserPreferences
)
from backend.depth_engine import depth_engine
from backend.colorization_engine import colorization_engine
from backend.segmentation_engine import segmentation_engine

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

WORKER_STATE_FILE = DATA_DIR / "worker_state.json"

def load_worker_state():
    default_state = {
        "sequential_worker": {
            "is_running": False, "current_slug": None, "completed_slugs": [], "total_target": 0
        },
        "batch_download_worker": {
            "is_running": False, "series_slug": None, "series_title": None, "current_slug": None,
            "current_index": 0, "total_target": 0, "completed_slugs": [], "failed_slugs": [], "queue": []
        },
        "download_progress": {
            "is_active": False,
            "slug": "",
            "chapter_title": "",
            "series_title": "",
            "phase": "idle",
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
    }
    if WORKER_STATE_FILE.exists():
        try:
            with open(WORKER_STATE_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                # Recover state but reset running flags to false on server restart
                if "batch_download_worker" in saved:
                    saved["batch_download_worker"]["is_running"] = False
                if "sequential_worker" in saved:
                    saved["sequential_worker"]["is_running"] = False
                if "download_progress" in saved:
                    saved["download_progress"]["is_active"] = False
                return saved
        except Exception as e:
            print(f"[StateManager] Failed to load state: {e}")
    return default_state

_state = load_worker_state()
sequential_worker = _state["sequential_worker"]
batch_download_worker = _state["batch_download_worker"]
download_progress = _state["download_progress"]

def save_worker_state():
    try:
        with open(WORKER_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "sequential_worker": sequential_worker,
                "batch_download_worker": batch_download_worker,
                "download_progress": download_progress
            }, f, indent=2)
    except Exception as e:
        print(f"[StateManager] Failed to save state: {e}")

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


class DepthRequest(BaseModel):
    image_path: str

@app.post("/api/depth/generate")
def generate_depth(req: DepthRequest):
    """Generates a 2.5D depth map for the given image path."""
    try:
        depth_path = depth_engine.generate_depth_map(req.image_path)
        return {"status": "success", "depth_map_path": depth_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class ColorizationRequest(BaseModel):
    image_path: str

@app.post("/api/colorization/generate")
def generate_colorization(req: ColorizationRequest):
    """Generates a colorized version of the given manga page."""
    try:
        color_path = colorization_engine.colorize_image(req.image_path)
        return {"status": "success", "color_image_path": color_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class SegmentationRequest(BaseModel):
    image_path: str

@app.post("/api/segmentation/generate")
def generate_segmentation(req: SegmentationRequest):
    """Segments the main subject from the background."""
    try:
        result = segmentation_engine.generate_cutout(req.image_path)
        return {"status": "success", "fg_path": result["fg_path"], "bg_path": result["bg_path"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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
    """Returns application-wide settings, personalized preferences, and audio/engine configurations."""
    current = load_app_settings()
    kokoro_info = kokoro_engine.get_status()
    prefs = preferences_manager.get_preferences().to_dict()
    return {
        "settings": {**current, **prefs},
        "preferences": prefs,
        "kokoro": kokoro_info
    }

@app.post("/api/settings")
def update_settings(payload: dict = Body(...)):
    """Updates global application settings and user preferences."""
    current = load_app_settings()
    for k in ["tts_engine", "reading_direction", "theme", "sfx_enabled", "bgm_enabled", "auto_advance_delay"]:
        if k in payload:
            current[k] = payload[k]
    save_app_settings(current)
    updated_prefs = preferences_manager.update_preferences(payload)
    return {"status": "updated", "settings": current, "preferences": updated_prefs.to_dict()}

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

@app.post("/api/series/sync_anilist")
def sync_anilist(series_slug: Optional[str] = None):
    """Sync characters from Anilist GraphQL API."""
    if not series_slug:
        active = get_active_series()
        series_slug = active.get("slug")

    if not series_slug:
        raise HTTPException(status_code=400, detail="No active series found to sync")

    result = voice_registry.sync_anilist_characters(series_slug)
    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("message"))
    return result

class VoiceUpdateRequest(BaseModel):
    voice: Optional[str] = None
    voice_model: Optional[str] = None
    pitch: Optional[str] = "+0Hz"
    rate: Optional[str] = "+0%"
    pitch_shift: Optional[float] = None
    speed: Optional[float] = None
    confidence: Optional[float] = None
    temperament: Optional[str] = None
    description: Optional[str] = None
    color: Optional[str] = None
    series_slug: Optional[str] = None

@app.post("/api/characters/{name}/voice")
def update_character_voice(name: str, payload: VoiceUpdateRequest):
    """Updates the voice assigned to a character and persists to series character config."""
    target_voice = payload.voice_model or payload.voice or "am_adam"
    voice_registry.set_character_voice(
        name=name,
        voice_id=target_voice,
        pitch=payload.pitch or "+0Hz",
        rate=payload.rate or "+0%",
        series_slug=payload.series_slug,
        speed=payload.speed,
        pitch_shift=payload.pitch_shift,
        confidence=payload.confidence
    )
    return {"status": "updated", "character": name, "voice": target_voice}

@app.get("/api/characters/{name}/profile")
def get_character_profile_endpoint(name: str, series_slug: Optional[str] = None):
    """Roadmap Section 11: Returns rich CharacterVoiceProfile schema."""
    profile = voice_registry.get_character_profile(name, series_slug)
    return profile.to_dict()

class CharacterProfileUpdateRequest(BaseModel):
    voice_model: str
    pitch_shift: Optional[float] = 1.0
    speed: Optional[float] = 1.0
    confidence: Optional[float] = 0.90
    temperament: Optional[str] = "neutral"
    description: Optional[str] = ""
    color: Optional[str] = "#3b82f6"
    series_slug: Optional[str] = None

@app.post("/api/characters/{name}/profile")
def update_character_profile_endpoint(name: str, payload: CharacterProfileUpdateRequest):
    """Roadmap Section 11: Saves rich CharacterVoiceProfile to series characters configuration."""
    profile_data = payload.model_dump() if hasattr(payload, "model_dump") else payload.dict()
    profile = CharacterVoiceProfile.from_dict(name, profile_data)
    voice_registry.set_character_profile(profile, payload.series_slug)
    return {"status": "updated", "character": name, "profile": profile.to_dict()}

class CharacterAddRequest(BaseModel):
    name: str
    voice: str
    description: Optional[str] = ""
    pitch: Optional[str] = "+0Hz"
    rate: Optional[str] = "+0%"
    pitch_shift: Optional[float] = 1.0
    speed: Optional[float] = 1.0
    confidence: Optional[float] = 0.90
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
        series_slug=payload.series_slug,
        speed=payload.speed or 1.0,
        pitch_shift=payload.pitch_shift or 1.0,
        confidence=payload.confidence or 0.90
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

class EmotionDetectRequest(BaseModel):
    text: str
    speaker: Optional[str] = "Narrator"

@app.post("/api/voice/detect_emotion")
def detect_voice_emotion(payload: EmotionDetectRequest):
    """Roadmap Section 10: Canonical Emotion Detection (anger, fear, shock, joy, sadness, determination, neutral + intensity)."""
    res = emotion_detector.detect_emotion(payload.text, payload.speaker)
    return res.to_dict()

class ProsodyPreviewRequest(BaseModel):
    text: str
    speaker: Optional[str] = "Narrator"
    emotion: Optional[str] = None
    intensity: Optional[float] = None
    series_slug: Optional[str] = None

@app.post("/api/voice/prosody")
def preview_prosody(payload: ProsodyPreviewRequest):
    """Roadmap Section 12: Dynamic Prosody Generation matching emotion, intensity, and character profile."""
    profile = voice_registry.get_character_profile(payload.speaker, payload.series_slug)
    emo = payload.emotion
    inten = payload.intensity
    if not emo or inten is None:
        emo_res = emotion_detector.detect_emotion(payload.text, payload.speaker)
        emo = emo or emo_res.emotion
        inten = inten if inten is not None else emo_res.intensity
    prosody = prosody_generator.generate_prosody(payload.text, emo, inten, profile)
    return {
        "emotion": emo,
        "intensity": inten,
        "prosody": prosody.to_dict(),
        "profile": profile.to_dict()
    }

@app.get("/api/voice/director_styles")
def get_director_styles():
    """Roadmap Section 13: Catalog of 6 native Kokoro Voice Director styles."""
    return kokoro_voice_director.get_available_styles()

class DirectedSynthesisRequest(BaseModel):
    text: str
    speaker: Optional[str] = "Narrator"
    voice_id: Optional[str] = None
    style: Optional[str] = "neutral"
    emotion: Optional[str] = None
    intensity: Optional[float] = 0.5
    speed: Optional[float] = 1.0
    pitch_shift: Optional[float] = 1.0
    series_slug: Optional[str] = None

@app.post("/api/voice/synthesize_directed")
async def synthesize_directed_dialogue(payload: DirectedSynthesisRequest):
    """Roadmap Section 13: Direct synthesis with Kokoro Voice Director styles and DSP."""
    active_series = get_active_series()
    slug = payload.series_slug or (active_series.get("slug") if active_series else None)
    audio_path = await voice_registry.synthesize_text(
        text=payload.text,
        character_name=payload.speaker,
        voice_override=payload.voice_id,
        series_slug=slug,
        emotion_override=payload.emotion,
        intensity_override=payload.intensity,
        style_override=payload.style,
        force=True
    )
    if SERIES_DIR in audio_path.parents:
        rel = audio_path.relative_to(SERIES_DIR).as_posix()
        return {"audio_url": f"/api/static/series/{rel}", "file": audio_path.name}
    return {"audio_url": f"/api/static/audio/{audio_path.name}", "file": audio_path.name}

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
        "intensity": emo_data.get("intensity", 0.5),
        "style": emo_data["style"],
        "pitch": meta["pitch"],
        "rate": meta["rate"],
        "ssml": ssml
    }

# ==============================================================================
# Phase 4: Cinematic Intelligence Endpoints
# ==============================================================================

class SceneClassifyRequest(BaseModel):
    text: str
    visual_hints: Optional[Dict[str, Any]] = None
    current_scene: Optional[str] = None

@app.post("/api/cinematic/classify_scene")
def classify_scene_endpoint(payload: SceneClassifyRequest):
    """Roadmap Section 14: Classifies scene into 6 canonical scenes with confidence."""
    res = scene_classifier.classify_dialogue(
        text=payload.text,
        visual_hints=payload.visual_hints,
        current_scene=payload.current_scene
    )
    return res

class DirectCutRequest(BaseModel):
    scene: str
    emotion: str
    intensity: Optional[float] = 0.5
    text: Optional[str] = ""
    speaker: Optional[str] = "Narrator"
    panel_bbox: Optional[List[float]] = None
    bubble_bbox: Optional[List[float]] = None
    is_first_panel: Optional[bool] = False
    prev_speaker: Optional[str] = None

@app.post("/api/cinematic/direct")
def direct_cinematic_cut(payload: DirectCutRequest):
    """Roadmap Section 15: Director AI generating camera style, zoom, shake, music mood, and settle timing."""
    cut = director_ai.direct_cut(
        scene=payload.scene,
        emotion=payload.emotion,
        intensity=payload.intensity or 0.5,
        text=payload.text or "",
        speaker=payload.speaker or "Narrator",
        panel_bbox=payload.panel_bbox,
        bubble_bbox=payload.bubble_bbox,
        is_first_panel=payload.is_first_panel or False,
        prev_speaker=payload.prev_speaker
    )
    return cut.to_dict()

class CameraKeyframeRequest(BaseModel):
    panel_bbox: List[float]
    bbox: Optional[List[float]] = None
    text: Optional[str] = ""
    speaker: Optional[str] = "Narrator"
    emotion: Optional[str] = "neutral"
    intensity: Optional[float] = 0.5
    scene: Optional[str] = None
    audio_duration: Optional[float] = 2.5
    prev_center: Optional[List[float]] = None

@app.post("/api/cinematic/camera_keyframe")
def compute_camera_keyframe(payload: CameraKeyframeRequest):
    """Roadmap Section 16 & 17: Computes dynamic focus camera keyframe with settle timing."""
    item = {
        "panel_bbox": payload.panel_bbox,
        "bbox": payload.bbox or payload.panel_bbox,
        "text": payload.text or "",
        "speaker": payload.speaker or "Narrator",
        "emotion": payload.emotion or "neutral",
        "intensity": payload.intensity or 0.5,
        "scene": payload.scene,
        "audio_duration": payload.audio_duration or 2.5
    }
    prev = tuple(payload.prev_center) if payload.prev_center and len(payload.prev_center) == 2 else None
    kf = motion_engine.generate_camera_keyframes(item, prev_center=prev)
    return kf

# =========================================================================
# Phase 5: Audio Director & Mixing Engine Endpoints
# =========================================================================

class AudioMixerUpdateRequest(BaseModel):
    master_volume: Optional[float] = None
    voice_volume: Optional[float] = None
    bgm_volume: Optional[float] = None
    ambience_volume: Optional[float] = None
    sfx_volume: Optional[float] = None
    master_muted: Optional[bool] = None
    voice_muted: Optional[bool] = None
    bgm_muted: Optional[bool] = None
    ambience_muted: Optional[bool] = None
    sfx_muted: Optional[bool] = None
    ducking_enabled: Optional[bool] = None
    ducking_attenuation_db: Optional[float] = None
    ducking_ratio: Optional[float] = None
    attack_ms: Optional[int] = None
    release_ms: Optional[int] = None
    scene_override: Optional[str] = None

@app.get("/api/audio/mixer")
def get_audio_mixer():
    """Roadmap Section 19: Returns 5-channel audio mixer levels and dynamic ducking settings."""
    return {
        "status": "success",
        "mixer": audio_director.get_mixer_config()
    }

@app.post("/api/audio/mixer")
def update_audio_mixer(payload: AudioMixerUpdateRequest):
    """Roadmap Section 19: Updates 5-channel mixer levels, mute states, and ducking parameters."""
    dump_fn = getattr(payload, "model_dump", None) or payload.dict
    updates = {k: v for k, v in dump_fn().items() if v is not None}

    updated_config = audio_director.update_mixer_config(updates)
    return {
        "status": "success",
        "mixer": updated_config
    }

@app.get("/api/audio/ambience_presets")
def get_ambience_presets():
    """Roadmap Section 18: Returns canonical scene ambience presets (Choir, Wind/Birds, Echoes, Drums, etc.)."""
    return {
        "status": "success",
        "presets": audio_director.get_ambience_presets()
    }

@app.get("/api/audio/ambience_presets/{scene}")
def get_ambience_preset_for_scene(scene: str):
    """Roadmap Section 18: Returns the soundscape preset for a specific scene."""
    preset = audio_director.get_preset_for_scene(scene)
    if not preset:
        raise HTTPException(status_code=404, detail=f"Scene preset '{scene}' not found")
    return {
        "status": "success",
        "preset": preset
    }

# =========================================================================
# Phase 6: Premium Features Endpoints (F5-TTS, AI Narrator, Personalization)
# =========================================================================

# 1. F5-TTS Voice Cloning Endpoints (Roadmap Section 20)

class VoiceCloneCreateRequest(BaseModel):
    character_name: str
    reference_audio_path: Optional[str] = None
    reference_text: Optional[str] = None
    pitch_offset: Optional[float] = 1.0
    speed: Optional[float] = 1.0
    similarity_weight: Optional[float] = 0.85
    base_voice_model: Optional[str] = "am_adam"
    profile_id: Optional[str] = None

class VoiceCloneSynthesizeRequest(BaseModel):
    text: str
    force: Optional[bool] = False

class VoiceCloneAssignRequest(BaseModel):
    character_name: Optional[str] = None

@app.get("/api/voice/clones")
def list_voice_clones():
    """Roadmap Section 20: Returns all voice clone profiles and engine readiness status."""
    return {
        "status": "success",
        "engine_status": voice_cloner.get_status(),
        "profiles": voice_cloner.list_profiles()
    }

@app.post("/api/voice/clones")
def create_voice_clone(payload: VoiceCloneCreateRequest):
    """Roadmap Section 20: Registers or updates a custom voice clone profile."""
    profile = voice_cloner.create_or_update_profile(
        character_name=payload.character_name,
        reference_audio_path=payload.reference_audio_path,
        reference_text=payload.reference_text,
        pitch_offset=payload.pitch_offset or 1.0,
        speed=payload.speed or 1.0,
        similarity_weight=payload.similarity_weight or 0.85,
        base_voice_model=payload.base_voice_model or "am_adam",
        profile_id=payload.profile_id
    )
    return {
        "status": "success",
        "profile": profile.to_dict()
    }

@app.get("/api/voice/clones/{profile_id}")
def get_voice_clone(profile_id: str):
    """Roadmap Section 20: Retrieves single voice clone profile by ID."""
    profile = voice_cloner.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail=f"Clone profile '{profile_id}' not found")
    return {
        "status": "success",
        "profile": profile.to_dict()
    }

@app.delete("/api/voice/clones/{profile_id}")
def delete_voice_clone(profile_id: str):
    """Roadmap Section 20: Deletes voice clone profile and reference sample."""
    success = voice_cloner.delete_profile(profile_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Clone profile '{profile_id}' not found")
    return {
        "status": "success",
        "deleted_id": profile_id
    }

@app.post("/api/voice/clones/upload_sample")
async def upload_clone_sample(
    file: UploadFile = File(...),
    character_name: str = Form(...),
    reference_text: Optional[str] = Form(None),
    base_voice_model: Optional[str] = Form("am_adam")
):
    """Roadmap Section 20: Uploads reference voice audio clip and registers a new clone profile."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty audio file provided")
    profile = voice_cloner.register_sample(
        audio_bytes=content,
        filename=file.filename or "sample.wav",
        character_name=character_name,
        reference_text=reference_text,
        base_voice_model=base_voice_model or "am_adam"
    )
    return {
        "status": "success",
        "profile": profile.to_dict(),
        "message": f"Successfully registered voice clone sample for '{character_name}' ({profile.duration_seconds}s)"
    }

@app.post("/api/voice/clones/{profile_id}/synthesize")
def synthesize_voice_clone(profile_id: str, payload: VoiceCloneSynthesizeRequest):
    """Roadmap Section 20: Synthesizes dialogue speech using specified clone profile."""
    output_path, meta = voice_cloner.synthesize(
        text=payload.text,
        profile_id=profile_id,
        force=payload.force or False
    )
    if not output_path or not output_path.exists():
        raise HTTPException(status_code=500, detail=meta.get("error", "Voice clone synthesis failed"))
    rel_url = f"/data/audio/{output_path.name}"
    return {
        "status": "success",
        "audio_url": rel_url,
        "metadata": meta
    }

@app.post("/api/voice/clones/{profile_id}/assign")
def assign_voice_clone(profile_id: str, payload: VoiceCloneAssignRequest):
    """Roadmap Section 20: Assigns clone profile to character in series voice registry."""
    success = voice_cloner.assign_to_character(profile_id, payload.character_name)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to assign clone profile to character")
    return {
        "status": "success",
        "message": f"Assigned clone '{profile_id}' to character '{payload.character_name}'"
    }

# 2. AI Narrator Mode Endpoints (Roadmap Section 21)

class NarratorExpandRequest(BaseModel):
    dialogue: str
    speaker: Optional[str] = "Unknown"
    scene: Optional[str] = "slice_of_life"
    emotion: Optional[str] = "neutral"
    intensity: Optional[float] = 0.5

class NarratorSettingsRequest(BaseModel):
    mode: str

class NarratorSynthesizeFullRequest(BaseModel):
    dialogue: str
    speaker: Optional[str] = "Unknown"
    scene: Optional[str] = "slice_of_life"
    emotion: Optional[str] = "neutral"
    intensity: Optional[float] = 0.5
    character_voice: Optional[str] = "am_adam"
    narrator_voice: Optional[str] = "am_michael"

@app.post("/api/narrator/expand")
def expand_dialogue_narrator(payload: NarratorExpandRequest):
    """Roadmap Section 21: Enriches isolated comic dialogue into third-person cinematic prose."""
    expansion = narrator_engine.expand_dialogue(
        dialogue=payload.dialogue,
        speaker=payload.speaker or "Unknown",
        scene=payload.scene or "slice_of_life",
        emotion=payload.emotion or "neutral",
        intensity=payload.intensity or 0.5
    )
    return {
        "status": "success",
        "expansion": expansion.to_dict()
    }

@app.get("/api/narrator/settings")
def get_narrator_settings():
    """Roadmap Section 21: Returns active narrator mode settings and descriptions."""
    return {
        "status": "success",
        **narrator_engine.get_settings()
    }

@app.post("/api/narrator/settings")
def update_narrator_settings(payload: NarratorSettingsRequest):
    """Roadmap Section 21: Updates narrator mode (off, subtitles_only, full_audio)."""
    if payload.mode not in VALID_NARRATOR_MODES:
        raise HTTPException(status_code=400, detail=f"Invalid mode '{payload.mode}'. Choose from {VALID_NARRATOR_MODES}")
    new_mode = narrator_engine.set_mode(payload.mode)
    preferences_manager.update_preferences({"narrator_mode": new_mode})
    return {
        "status": "success",
        "mode": new_mode
    }

@app.post("/api/narrator/synthesize_full")
def synthesize_full_narration_audio(payload: NarratorSynthesizeFullRequest):
    """Roadmap Section 21: Synthesizes combined dual-voice audio (narrator lead + character dialogue)."""
    expansion = narrator_engine.expand_dialogue(
        dialogue=payload.dialogue,
        speaker=payload.speaker or "Unknown",
        scene=payload.scene or "slice_of_life",
        emotion=payload.emotion or "neutral",
        intensity=payload.intensity or 0.5
    )
    output_path, meta = narrator_engine.synthesize_full_narration(
        expansion=expansion,
        character_voice=payload.character_voice or "am_adam",
        narrator_voice=payload.narrator_voice or "am_michael"
    )
    if not output_path or not output_path.exists():
        raise HTTPException(status_code=500, detail=meta.get("error", "Narration synthesis failed"))
    rel_url = f"/data/audio/{output_path.name}"
    return {
        "status": "success",
        "audio_url": rel_url,
        "expansion": expansion.to_dict(),
        "metadata": meta
    }

# 3. Personalized Reading Experience Endpoints (Roadmap Section 22)

class UserPreferencesUpdateRequest(BaseModel):
    preferred_speed: Optional[float] = None
    favorite_characters: Optional[List[str]] = None
    preferred_zoom: Optional[float] = None
    narrator_mode: Optional[str] = None
    reading_direction: Optional[str] = None
    theme: Optional[str] = None
    auto_advance: Optional[bool] = None
    auto_advance_delay: Optional[float] = None
    vfx_enabled: Optional[bool] = None
    default_camera_style: Optional[str] = None
    tts_engine: Optional[str] = None
    audio_levels: Optional[Dict[str, float]] = None

@app.get("/api/user/preferences")
def get_user_preferences():
    """Roadmap Section 22: Returns user reading preferences, favorite characters, and audio levels."""
    prefs = preferences_manager.get_preferences()
    return {
        "status": "success",
        "preferences": prefs.to_dict()
    }

@app.post("/api/user/preferences")
def update_user_preferences(payload: UserPreferencesUpdateRequest):
    """Roadmap Section 22: Updates user preferences and persists to settings.json."""
    dump_fn = getattr(payload, "model_dump", None) or payload.dict
    updates = {k: v for k, v in dump_fn().items() if v is not None}
    updated = preferences_manager.update_preferences(updates)
    # Sync narrator mode if changed
    if "narrator_mode" in updates:
        narrator_engine.set_mode(updates["narrator_mode"])
    return {
        "status": "success",
        "preferences": updated.to_dict()
    }

@app.post("/api/user/favorites/{character_name}")
def toggle_favorite_character(character_name: str):
    """Roadmap Section 22: Toggles favorite status for a character."""
    is_fav, fav_list = preferences_manager.toggle_favorite(character_name)
    return {
        "status": "success",
        "character_name": character_name,
        "is_favorite": is_fav,
        "favorites": fav_list
    }

@app.get("/api/user/favorites")
def get_favorite_characters():
    """Roadmap Section 22: Returns list of favorite characters with voice profile details."""
    favorites = preferences_manager.get_favorite_profiles()
    return {
        "status": "success",
        "favorites": favorites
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

    # Check for layout cache
    layout_data = None
    layout_file = chapter_dir / "layout.json"
    if layout_file.exists():
        try:
            with open(layout_file, "r", encoding="utf-8") as lf:
                layout_data = json.load(lf)
        except Exception:
            pass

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
        "layout": layout_data,
        "reading_direction": reading_direction
    }

@app.get("/api/chapters/{slug}/layout")
def get_chapter_layout(slug: str):
    """
    Returns layout analysis (panels, speech bubbles, narration boxes, sfx, and reading order)
    for all pages of the specified chapter.
    """
    chapter_dir = find_chapter_dir(slug)
    if not chapter_dir or not (chapter_dir / "chapter.json").exists():
        raise HTTPException(status_code=404, detail="Chapter not found.")

    layout_file = chapter_dir / "layout.json"
    if layout_file.exists():
        try:
            with open(layout_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    from backend.layout_engine import layout_engine
    from backend.reading_order_engine import reading_order_engine

    meta_file = chapter_dir / "chapter.json"
    with open(meta_file, "r", encoding="utf-8") as f:
        meta = json.load(f)

    reading_direction = "rtl"
    for s in get_series_collection():
        s_slug = s.get("slug", "")
        if s_slug and (s_slug in slug or slug.startswith(s_slug)):
            if s.get("reading_direction"):
                reading_direction = s["reading_direction"]
            elif s.get("type") in ["manhua", "manhwa", "webtoon"]:
                reading_direction = "ltr"
            break

    pages = meta.get("pages", [])
    chapter_layout = {
        "slug": slug,
        "reading_direction": reading_direction,
        "pages": []
    }

    for p in pages:
        p_idx = p["index"]
        p_path = chapter_dir / "pages" / p["filename"]
        pw = p.get("width", 800)
        ph = p.get("height", 1200)

        if p_path.exists():
            try:
                layout = layout_engine.detect_layout(str(p_path))
                detected_panels = layout.get("panels", [])
                detected_bubbles = layout.get("speech_bubbles", [])
                detected_narration = layout.get("narration_boxes", [])
                detected_sfx = layout.get("sfx", [])

                order_info = reading_order_engine.determine_reading_order(
                    detected_panels,
                    detected_bubbles,
                    narration_boxes=detected_narration,
                    sfx=detected_sfx,
                    reading_direction=reading_direction,
                    img_w=pw,
                    img_h=ph
                )
                chapter_layout["pages"].append({
                    "page": p_idx,
                    "width": pw,
                    "height": ph,
                    "panels": detected_panels,
                    "speech_bubbles": detected_bubbles,
                    "narration_boxes": detected_narration,
                    "sfx": detected_sfx,
                    "reading_order": {
                        "panel_order": order_info.get("panel_order", []),
                        "bubble_order": order_info.get("bubble_order", [])
                    }
                })
            except Exception as e:
                print(f"[Main] Layout detection error on page {p_idx}: {e}")

    if chapter_layout["pages"]:
        try:
            with open(layout_file, "w", encoding="utf-8") as lf:
                json.dump(chapter_layout, lf, indent=2)
        except Exception:
            pass

    return chapter_layout

# ==============================================================================
# Phase 2: Dialogue Intelligence Endpoints
# ==============================================================================

@app.get("/api/chapters/{slug}/dialogue_graph")
def get_chapter_dialogue_graph(slug: str):
    """
    Returns the BubbleFlowGraph (nodes, edges, continuity chains) for the specified chapter.
    """
    chapter_dir = find_chapter_dir(slug)
    if not chapter_dir or not (chapter_dir / "chapter.json").exists():
        raise HTTPException(status_code=404, detail="Chapter not found.")

    graph_file = chapter_dir / "dialogue_graph.json"
    if graph_file.exists():
        try:
            with open(graph_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    # Generate graph dynamically from timeline if graph file not yet written
    from backend.dialogue_engine import BubbleFlowGraph, BubbleNode
    timeline_file = chapter_dir / "timeline.json"
    if timeline_file.exists():
        try:
            with open(timeline_file, "r", encoding="utf-8") as tf:
                timeline = json.load(tf)
            graph = BubbleFlowGraph()
            for idx, item in enumerate(timeline):
                node = BubbleNode(
                    id=idx,
                    page=item.get("page_index", 0),
                    panel_id=item.get("panel_index", 0),
                    text=item.get("text", ""),
                    bbox=item.get("bbox", [0.0, 0.0, 0.0, 0.0]),
                    speaker=item.get("speaker", "Narrator"),
                    speaker_confidence=item.get("speaker_confidence", 0.90),
                    speaker_method=item.get("speaker_method", "heuristic"),
                    order=idx,
                    text_type=item.get("text_type", "dialogue"),
                    confidence=item.get("confidence", 0.95)
                )
                graph.add_node(node)
                if idx > 0:
                    graph.add_edge(idx - 1, idx, relation="reading_flow")

            graph_data = graph.to_dict()
            with open(graph_file, "w", encoding="utf-8") as gf:
                json.dump(graph_data, gf, indent=2)
            return graph_data
        except Exception as e:
            print(f"[Main] Dynamic dialogue graph generation error: {e}")

    return {"nodes": [], "edges": [], "total_bubbles": 0}

class DialogueReconstructRequest(BaseModel):
    bubbles: List[Dict[str, Any]]
    reading_direction: Optional[str] = "rtl"

@app.post("/api/dialogue/reconstruct")
def reconstruct_dialogue_bubbles(payload: DialogueReconstructRequest):
    """
    Fuses split dialogue fragments across speech bubbles and returns reconstructed items + graph.
    """
    from backend.dialogue_engine import dialogue_reconstructor
    reconstructed, graph = dialogue_reconstructor.reconstruct_bubbles(
        payload.bubbles, reading_direction=payload.reading_direction or "rtl"
    )
    return {
        "status": "success",
        "reconstructed": reconstructed,
        "graph": graph.to_dict()
    }

class SpeakerIdentifyRequest(BaseModel):
    text: str
    prev_speaker: Optional[str] = "Narrator"
    series_slug: Optional[str] = ""
    text_type: Optional[str] = "dialogue"
    bubble_bbox: Optional[List[float]] = None
    tail_vector: Optional[List[float]] = None
    tail_direction: Optional[str] = None
    nearby_characters: Optional[List[Dict[str, Any]]] = None

@app.post("/api/dialogue/identify_speaker")
def identify_dialogue_speaker(payload: SpeakerIdentifyRequest):
    """
    Determines speaker with confidence score using tails, characters, context, and turn alternation.
    """
    from backend.dialogue_engine import speaker_identifier
    result = speaker_identifier.identify_speaker(
        text=payload.text,
        prev_speaker=payload.prev_speaker or "Narrator",
        series_slug=payload.series_slug or "",
        text_type=payload.text_type or "dialogue",
        bubble_bbox=payload.bubble_bbox,
        tail_vector=payload.tail_vector,
        tail_direction=payload.tail_direction,
        nearby_characters=payload.nearby_characters
    )
    return result

class OCRCleanRequest(BaseModel):
    text: str
    use_llm: Optional[bool] = False

@app.post("/api/dialogue/clean")
async def clean_dialogue_text(payload: OCRCleanRequest):
    """
    Cleans OCR text using Azure OpenAI / OpenAI or deterministic local heuristic engine.
    """
    from backend.dialogue_engine import ocr_cleanup_layer
    if payload.use_llm and ocr_cleanup_layer.is_llm_available():
        cleaned = await ocr_cleanup_layer.clean_text_llm(payload.text)
    else:
        cleaned = ocr_cleanup_layer.clean_text_offline(payload.text)
    return {"original": payload.text, "cleaned": cleaned}



def natural_sort_key(s: str) -> List[Any]:
    """Natural alphanumeric sort key, so page_2 sorts before page_10."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', str(s))]

class BubbleUpdateRequest(BaseModel):
    bubble_id: str
    text: str
    speaker: Optional[str] = None
    emotion: Optional[str] = None
    intensity: Optional[float] = None
    director_style: Optional[str] = None
    style: Optional[str] = None
    speed: Optional[float] = None
    pitch_shift: Optional[float] = None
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

    # Update emotion / intensity / director_style
    if payload.emotion:
        target["emotion"] = payload.emotion.strip()
    if payload.intensity is not None:
        target["intensity"] = round(float(payload.intensity), 2)
    if payload.director_style:
        target["director_style"] = payload.director_style.strip()
        target["style"] = payload.director_style.strip()
    elif payload.style:
        target["style"] = payload.style.strip()
        target["director_style"] = payload.style.strip()

    if payload.speed is not None:
        target["speed"] = round(float(payload.speed), 2)
    if payload.pitch_shift is not None:
        target["pitch_shift"] = round(float(payload.pitch_shift), 2)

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
                force=True,
                emotion_override=target.get("emotion"),
                intensity_override=target.get("intensity"),
                style_override=target.get("director_style") or target.get("style")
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
        save_worker_state()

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
            save_worker_state()
            download_progress["error"] = str(e)
            await asyncio.sleep(2.0)

    batch_download_worker["is_running"] = False
    batch_download_worker["current_slug"] = None
    download_progress["is_active"] = False
    download_progress["phase"] = "completed"
    download_progress["message"] = f"Batch download finished! {len(batch_download_worker['completed_slugs'])}/{len(queue)} chapters ready."
    save_worker_state()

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
    save_worker_state()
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
