"""
Kokoro TTS Engine for Motion Manga AI
Integrates hexgrad/kokoro via kokoro-onnx on CPU/DirectML with zero PyTorch overhead.
Provides high-quality open-weight local speech synthesis with seamless Edge-TTS fallback.
"""

import os
import sys
import json
import asyncio
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import soundfile as sf

from backend.config import DATA_DIR, AUDIO_DIR

KOKORO_DIR = DATA_DIR / "models" / "kokoro"
KOKORO_MODEL_PATH = KOKORO_DIR / "kokoro-v1.0.onnx"
KOKORO_MODEL_FALLBACK = KOKORO_DIR / "kokoro-v0_19.onnx"
KOKORO_VOICES_PATH = KOKORO_DIR / "voices-v1.0.bin"
KOKORO_VOICES_FALLBACK = KOKORO_DIR / "voices.bin"
KOKORO_VOICES_JSON_PATH = KOKORO_DIR / "voices.json"

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx"
VOICES_BIN_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin"

MODEL_URL_FALLBACK = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
VOICES_BIN_URL_FALLBACK = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

KOKORO_VOICES: List[Dict[str, Any]] = [
    {"id": "af_heart", "name": "Heart (Warm & Expressive Female)", "gender": "Female", "lang": "English (US)", "engine": "kokoro"},
    {"id": "af_bella", "name": "Bella (Youthful & Vivid Female)", "gender": "Female", "lang": "English (US)", "engine": "kokoro"},
    {"id": "af_sarah", "name": "Sarah (Calm & Professional Female)", "gender": "Female", "lang": "English (US)", "engine": "kokoro"},
    {"id": "af_sky", "name": "Sky (Playful & Airy Female)", "gender": "Female", "lang": "English (US)", "engine": "kokoro"},
    {"id": "am_adam", "name": "Adam (Heroic Resolute Male)", "gender": "Male", "lang": "English (US)", "engine": "kokoro"},
    {"id": "am_michael", "name": "Michael (Authoritative Narrator Male)", "gender": "Male", "lang": "English (US)", "engine": "kokoro"},
    {"id": "bf_emma", "name": "Emma (Sophisticated British Female)", "gender": "Female", "lang": "English (UK)", "engine": "kokoro"},
    {"id": "bm_george", "name": "George (Noble British Gentleman)", "gender": "Male", "lang": "English (UK)", "engine": "kokoro"},
]

class KokoroEngine:
    def __init__(self):
        self._kokoro_instance = None
        self._is_loading = False
        self._model_ready = False
        self._has_logged_missing = False
        self._download_lock = asyncio.Lock()
        self._download_progress = {
            "is_downloading": False,
            "file": None,
            "percent": 0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "error": None
        }
        self._check_model_presence()

    def _get_model_file(self) -> Path:
        if KOKORO_MODEL_PATH.exists() and KOKORO_MODEL_PATH.stat().st_size > 50_000_000:
            return KOKORO_MODEL_PATH
        return KOKORO_MODEL_FALLBACK

    def _check_model_presence(self) -> bool:
        """Checks if the Kokoro ONNX model and voices file are present."""
        model_file = self._get_model_file()
        has_model = model_file.exists() and model_file.stat().st_size > 50_000_000
        has_voices = (KOKORO_VOICES_PATH.exists() and KOKORO_VOICES_PATH.stat().st_size > 100_000) or \
                     (KOKORO_VOICES_FALLBACK.exists() and KOKORO_VOICES_FALLBACK.stat().st_size > 100_000) or \
                     (KOKORO_VOICES_JSON_PATH.exists() and KOKORO_VOICES_JSON_PATH.stat().st_size > 100_000)
        self._model_ready = has_model and has_voices
        return self._model_ready

    @property
    def is_available(self) -> bool:
        """Returns True if Kokoro ONNX is ready to synthesize locally."""
        return self._model_ready or self._check_model_presence()

    def get_status(self) -> Dict[str, Any]:
        ready = self._check_model_presence()
        return {
            "engine": "kokoro",
            "ready": ready,
            "model_path": str(self._get_model_file()) if ready else None,
            "available_voices": len(KOKORO_VOICES),
            "is_loading": self._is_loading,
            "download_progress": dict(self._download_progress)
        }

    def _get_voices_file(self) -> str:
        if KOKORO_VOICES_PATH.exists():
            return str(KOKORO_VOICES_PATH)
        if KOKORO_VOICES_FALLBACK.exists():
            return str(KOKORO_VOICES_FALLBACK)
        if KOKORO_VOICES_JSON_PATH.exists():
            return str(KOKORO_VOICES_JSON_PATH)
        return str(KOKORO_VOICES_PATH)

    def load_model(self) -> bool:
        """Initializes the Kokoro instance if files exist."""
        if self._kokoro_instance is not None:
            return True

        if not self._check_model_presence():
            if not self._has_logged_missing:
                print(f"[KokoroEngine] Kokoro ONNX model files missing from {KOKORO_DIR}. Automatic fallback to Edge-TTS is active.")
                self._has_logged_missing = True
            return False

        try:
            self._is_loading = True
            from kokoro_onnx import Kokoro
            model_file = str(self._get_model_file())
            voices_file = self._get_voices_file()
            self._kokoro_instance = Kokoro(model_file, voices_file)
            print("[KokoroEngine] Loaded Kokoro-82M ONNX model successfully into memory.")
            self._model_ready = True
            return True
        except Exception as e:
            print(f"[KokoroEngine] Failed to initialize Kokoro instance: {e}")
            self._kokoro_instance = None
            self._model_ready = False
            return False
        finally:
            self._is_loading = False

    def _download_file_sync(self, url: str, fallback_url: str, dest_path: Path, label: str) -> bool:
        """Helper to stream-download a file with progress tracking and temporary file swap."""
        import urllib.request
        tmp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")
        for attempt_url in [url, fallback_url]:
            try:
                print(f"[KokoroEngine] Starting download of {label} from {attempt_url}...", flush=True)
                self._download_progress["file"] = label
                self._download_progress["percent"] = 0
                self._download_progress["downloaded_bytes"] = 0
                self._download_progress["total_bytes"] = 0
                self._download_progress["error"] = None

                req = urllib.request.Request(attempt_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MotionMangaAI"})
                with urllib.request.urlopen(req, timeout=180) as response:
                    total_bytes = int(response.headers.get("Content-Length", 0))
                    self._download_progress["total_bytes"] = total_bytes
                    downloaded = 0
                    last_pct = -1

                    with open(tmp_path, "wb") as f:
                        while True:
                            chunk = response.read(256 * 1024)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            self._download_progress["downloaded_bytes"] = downloaded
                            pct = int((downloaded / total_bytes) * 100) if total_bytes > 0 else 0
                            self._download_progress["percent"] = pct
                            if pct % 10 == 0 and pct != last_pct:
                                mb_down = downloaded // (1024 * 1024)
                                mb_tot = total_bytes // (1024 * 1024)
                                print(f"[KokoroEngine] Downloading {label}: {pct}% ({mb_down}MB / {mb_tot}MB)", flush=True)
                                last_pct = pct

                if tmp_path.exists() and (total_bytes == 0 or tmp_path.stat().st_size >= total_bytes * 0.95):
                    if dest_path.exists():
                        dest_path.unlink()
                    tmp_path.rename(dest_path)
                    print(f"[KokoroEngine] Successfully downloaded and verified {label}.", flush=True)
                    return True
            except Exception as e:
                print(f"[KokoroEngine] Error downloading {label} from {attempt_url}: {e}", flush=True)
                if tmp_path.exists():
                    tmp_path.unlink()
                if attempt_url == fallback_url:
                    self._download_progress["error"] = str(e)
                    return False
        return False

    async def download_weights_if_missing(self) -> bool:
        """Downloads Kokoro model files asynchronously in the background if not present."""
        if self._check_model_presence():
            return True

        if self._download_progress["is_downloading"]:
            print("[KokoroEngine] Download already in progress...", flush=True)
            return False

        async with self._download_lock:
            if self._check_model_presence():
                return True

            KOKORO_DIR.mkdir(parents=True, exist_ok=True)

            self._download_progress["is_downloading"] = True
            self._download_progress["error"] = None

            try:
                print("[KokoroEngine] Background download initiated for Kokoro model files (~350MB total)...", flush=True)

                # 1. Download voices-v1.0.bin (~28MB)
                if not (KOKORO_VOICES_PATH.exists() and KOKORO_VOICES_PATH.stat().st_size > 100_000):
                    v_success = await asyncio.to_thread(
                        self._download_file_sync, VOICES_BIN_URL, VOICES_BIN_URL_FALLBACK, KOKORO_VOICES_PATH, "voices-v1.0.bin"
                    )
                    if not v_success:
                        print("[KokoroEngine] Failed to download voices file.", flush=True)
                        return False

                # 2. Download kokoro-v1.0.onnx (~325MB)
                if not (KOKORO_MODEL_PATH.exists() and KOKORO_MODEL_PATH.stat().st_size > 50_000_000):
                    m_success = await asyncio.to_thread(
                        self._download_file_sync, MODEL_URL, MODEL_URL_FALLBACK, KOKORO_MODEL_PATH, "kokoro-v1.0.onnx"
                    )
                    if not m_success:
                        print("[KokoroEngine] Failed to download model weights.", flush=True)
                        return False

                print("[KokoroEngine] Kokoro weights download complete! Initializing ONNX session...", flush=True)
                return self.load_model()
            except Exception as e:
                print(f"[KokoroEngine] Note: Automatic download could not complete: {e}", flush=True)
                self._download_progress["error"] = str(e)
                return False
            finally:
                self._download_progress["is_downloading"] = False

    def synthesize(
        self,
        text: str,
        voice_id: str = "am_michael",
        speed: float = 1.0,
        pitch_shift: float = 1.0,
        director_style: Optional[str] = None,
        intensity: float = 0.5,
        output_dir: Optional[Path] = None,
        force: bool = False
    ) -> Optional[Path]:
        """
        Synchronously synthesizes speech using Kokoro ONNX model and saves to output_dir/<hash>.wav (or AUDIO_DIR).
        Applies Kokoro Voice Director styles (Angry, Sad, Cheerful, Whispering, Shouting, Narration) and DSP pitch/gain adjustments.
        Returns the Path to the output audio file, or None if Kokoro is unavailable.
        """
        if not self.load_model():
            return None

        from backend.ocr_cleaner import normalize_text_for_tts
        clean_text = normalize_text_for_tts(text)
        if not clean_text:
            return None

        # Resolve voice aliases (e.g., kokoro_f_1 -> af_heart)
        from backend.voice_director import VOICE_MODEL_ALIASES, kokoro_voice_director
        resolved_voice = VOICE_MODEL_ALIASES.get(voice_id, voice_id)

        # Cache key incorporating style, pitch shift, and intensity
        style_tag = director_style or "neutral"
        hash_key = hashlib.md5(f"kokoro|{resolved_voice}|{speed:.2f}|{pitch_shift:.2f}|{style_tag}|{intensity:.2f}|{clean_text}".encode("utf-8")).hexdigest()
        target_dir = Path(output_dir) if output_dir else AUDIO_DIR
        target_dir.mkdir(parents=True, exist_ok=True)
        output_file = target_dir / f"kokoro_{hash_key}.wav"

        if not force and output_file.exists() and output_file.stat().st_size > 1000:
            return output_file

        try:
            # Generate audio samples
            valid_voice = resolved_voice if any(v["id"] == resolved_voice for v in KOKORO_VOICES) else "am_adam"
            lang = "en-gb" if valid_voice.startswith("b") else "en-us"

            samples, sample_rate = self._kokoro_instance.create(
                clean_text,
                voice=valid_voice,
                speed=float(speed),
                lang=lang
            )

            # Apply Voice Director DSP (pitch-shift, gain scaling, tanh soft-clipping, whisper damping)
            samples = kokoro_voice_director.post_process_audio_samples(
                samples=samples,
                sample_rate=sample_rate,
                style=style_tag,
                pitch_shift=float(pitch_shift),
                intensity=float(intensity)
            )

            # Write high-fidelity WAV file
            sf.write(str(output_file), samples, sample_rate)
            return output_file
        except Exception as e:
            print(f"[KokoroEngine] Synthesis error for '{clean_text[:30]}...': {e}")
            return None

kokoro_engine = KokoroEngine()

