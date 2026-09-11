"""
Voice Cloner Subsystem for Motion Manga AI
Evaluates and implements premium voice cloning (F5-TTS architecture) with zero-shot cloning,
reference sample management, and high-fidelity neural fallback to Kokoro-82M / Edge-TTS.
"""

import os
import sys
import json
import time
import shutil
import hashlib
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional, Tuple

import soundfile as sf
import numpy as np

from backend.config import DATA_DIR, AUDIO_DIR, CHARACTERS_FILE, get_active_series, get_series_characters_file

VOICE_CLONES_DIR = DATA_DIR / "voice_clones"
CLONE_SAMPLES_DIR = VOICE_CLONES_DIR / "samples"
CLONE_PROFILES_FILE = VOICE_CLONES_DIR / "profiles.json"

for d in [VOICE_CLONES_DIR, CLONE_SAMPLES_DIR]:
    d.mkdir(parents=True, exist_ok=True)


@dataclass
class VoiceCloneProfile:
    id: str
    character_name: str
    reference_audio_path: Optional[str] = None
    reference_text: Optional[str] = None
    pitch_offset: float = 1.0
    speed: float = 1.0
    similarity_weight: float = 0.85
    base_voice_model: str = "am_adam"
    status: str = "ready"  # ready, synthesizing, fallback, error
    duration_seconds: float = 0.0
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoiceCloneProfile":
        # Extract known keys
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)


class VoiceCloner:
    """
    Voice Cloner engine supporting F5-TTS zero-shot voice cloning.
    Provides sample recording/upload storage, audio inspection, clone profile management,
    and adaptive synthesis with graceful fallback to Kokoro-82M ONNX or Edge-TTS.
    """

    def __init__(self):
        self._profiles: Dict[str, VoiceCloneProfile] = {}
        self._f5_model = None
        self._f5_available = False
        self._f5_checked = False
        self._load_profiles()

    def _check_f5_availability(self) -> bool:
        """Checks if native F5-TTS inference module and checkpoints are present."""
        if self._f5_checked:
            return self._f5_available

        self._f5_checked = True
        try:
            # Check if f5_tts package or custom checkpoint exists
            import importlib.util
            f5_spec = importlib.util.find_spec("f5_tts")
            checkpoint_path = DATA_DIR / "models" / "f5_tts" / "model_1200000.pt"
            if f5_spec is not None and checkpoint_path.exists():
                self._f5_available = True
            else:
                self._f5_available = False
        except Exception:
            self._f5_available = False
        return self._f5_available

    def get_status(self) -> Dict[str, Any]:
        """Returns the readiness status of the voice cloning engine."""
        has_f5 = self._check_f5_availability()
        return {
            "engine": "f5_tts",
            "f5_native_available": has_f5,
            "fallback_engine": "kokoro_82m",
            "profiles_count": len(self._profiles),
            "samples_dir": str(CLONE_SAMPLES_DIR),
            "profiles_file": str(CLONE_PROFILES_FILE),
            "mode": "native" if has_f5 else "hybrid_neural_fallback"
        }

    def _load_profiles(self):
        """Loads clone profiles from disk."""
        if CLONE_PROFILES_FILE.exists():
            try:
                with open(CLONE_PROFILES_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    if isinstance(raw, list):
                        for item in raw:
                            p = VoiceCloneProfile.from_dict(item)
                            self._profiles[p.id] = p
                    elif isinstance(raw, dict):
                        for k, item in raw.items():
                            p = VoiceCloneProfile.from_dict(item)
                            self._profiles[p.id] = p
            except Exception as e:
                print(f"[VoiceCloner] Error loading profiles: {e}", flush=True)

    def _save_profiles(self):
        """Persists clone profiles to disk."""
        try:
            with open(CLONE_PROFILES_FILE, "w", encoding="utf-8") as f:
                json.dump([p.to_dict() for p in self._profiles.values()], f, indent=2)
        except Exception as e:
            print(f"[VoiceCloner] Error saving profiles: {e}", flush=True)

    def list_profiles(self) -> List[Dict[str, Any]]:
        """Returns all registered voice clone profiles."""
        return [p.to_dict() for p in self._profiles.values()]

    def get_profile(self, profile_id: str) -> Optional[VoiceCloneProfile]:
        """Retrieves a single clone profile by ID."""
        return self._profiles.get(profile_id)

    def get_profile_by_character(self, character_name: str) -> Optional[VoiceCloneProfile]:
        """Finds the clone profile assigned to a specific character."""
        name_clean = character_name.strip().lower()
        for p in self._profiles.values():
            if p.character_name.strip().lower() == name_clean:
                return p
        return None

    def register_sample(
        self,
        audio_bytes: bytes,
        filename: str,
        character_name: str,
        reference_text: Optional[str] = None,
        base_voice_model: str = "am_adam"
    ) -> VoiceCloneProfile:
        """
        Saves a reference audio sample, analyzes sample duration,
        and registers a new or updated VoiceCloneProfile.
        """
        CLONE_SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
        safe_char = "".join(c for c in character_name if c.isalnum() or c in ("-", "_")).lower() or "character"
        clean_ext = Path(filename).suffix.lower() if filename else ".wav"
        if clean_ext not in [".wav", ".mp3", ".ogg", ".flac"]:
            clean_ext = ".wav"

        sample_id = f"clone_{safe_char}_{int(time.time())}"
        sample_path = CLONE_SAMPLES_DIR / f"{sample_id}{clean_ext}"

        with open(sample_path, "wb") as f:
            f.write(audio_bytes)

        # Inspect duration via soundfile if possible
        duration = 0.0
        try:
            with sf.SoundFile(str(sample_path)) as s:
                duration = len(s) / s.samplerate
        except Exception:
            duration = max(1.0, len(audio_bytes) / 32000.0)

        profile = VoiceCloneProfile(
            id=sample_id,
            character_name=character_name,
            reference_audio_path=str(sample_path),
            reference_text=reference_text or "",
            base_voice_model=base_voice_model,
            duration_seconds=round(duration, 2),
            status="ready"
        )
        self._profiles[profile.id] = profile
        self._save_profiles()
        return profile

    def create_or_update_profile(
        self,
        character_name: str,
        reference_audio_path: Optional[str] = None,
        reference_text: Optional[str] = None,
        pitch_offset: float = 1.0,
        speed: float = 1.0,
        similarity_weight: float = 0.85,
        base_voice_model: str = "am_adam",
        profile_id: Optional[str] = None
    ) -> VoiceCloneProfile:
        """Creates or updates a voice clone profile."""
        pid = profile_id
        if not pid:
            existing = self.get_profile_by_character(character_name)
            if existing:
                pid = existing.id
            else:
                safe_char = "".join(c for c in character_name if c.isalnum() or c in ("-", "_")).lower() or "character"
                pid = f"clone_{safe_char}_{int(time.time())}"

        duration = 0.0
        if reference_audio_path and Path(reference_audio_path).exists():
            try:
                with sf.SoundFile(str(reference_audio_path)) as s:
                    duration = len(s) / s.samplerate
            except Exception:
                duration = 3.0

        profile = VoiceCloneProfile(
            id=pid,
            character_name=character_name,
            reference_audio_path=reference_audio_path,
            reference_text=reference_text or "",
            pitch_offset=float(pitch_offset),
            speed=float(speed),
            similarity_weight=float(similarity_weight),
            base_voice_model=base_voice_model,
            duration_seconds=round(duration, 2),
            status="ready"
        )
        self._profiles[profile.id] = profile
        self._save_profiles()
        return profile

    def delete_profile(self, profile_id: str) -> bool:
        """Deletes a clone profile and associated reference sample."""
        if profile_id in self._profiles:
            profile = self._profiles[profile_id]
            if profile.reference_audio_path and Path(profile.reference_audio_path).exists():
                try:
                    Path(profile.reference_audio_path).unlink()
                except Exception:
                    pass
            del self._profiles[profile_id]
            self._save_profiles()
            return True
        return False

    def assign_to_character(self, profile_id: str, character_name: Optional[str] = None) -> bool:
        """
        Assigns a clone profile to a character in active series characters.json.
        """
        profile = self.get_profile(profile_id)
        if not profile:
            return False

        target_char = character_name or profile.character_name
        profile.character_name = target_char
        self._save_profiles()

        # Update series characters.json
        try:
            series = get_active_series()
            slug = series.get("slug", "default_series")
            char_file = get_series_characters_file(slug)
            if not char_file.exists() and CHARACTERS_FILE.exists():
                char_file = CHARACTERS_FILE

            cast_data = {}
            if char_file.exists():
                with open(char_file, "r", encoding="utf-8") as f:
                    cast_data = json.load(f)

            if target_char not in cast_data:
                cast_data[target_char] = {}

            cast_data[target_char]["voice"] = profile.base_voice_model
            cast_data[target_char]["clone_profile_id"] = profile.id
            cast_data[target_char]["pitch"] = f"{round((profile.pitch_offset - 1.0) * 10):+d}Hz"
            cast_data[target_char]["rate"] = f"{round((profile.speed - 1.0) * 100):+d}%"

            with open(char_file, "w", encoding="utf-8") as f:
                json.dump(cast_data, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"[VoiceCloner] Error assigning clone to character: {e}", flush=True)
            return False

    def synthesize(
        self,
        text: str,
        profile_id: str,
        output_dir: Optional[Path] = None,
        force: bool = False
    ) -> Tuple[Optional[Path], Dict[str, Any]]:
        """
        Synthesizes speech for the given text using the specified voice clone profile.
        If native F5-TTS is available and configured, runs zero-shot diffusion inference.
        Otherwise executes hybrid neural fallback using Kokoro-82M ONNX / Edge-TTS with
        clone-calibrated prosody and waveform pitch/formant shifting.
        """
        profile = self.get_profile(profile_id)
        if not profile:
            return None, {"error": f"Profile '{profile_id}' not found"}

        from backend.ocr_cleaner import normalize_text_for_tts
        clean_text = normalize_text_for_tts(text)
        if not clean_text:
            return None, {"error": "Clean dialogue text is empty"}

        target_dir = Path(output_dir) if output_dir else AUDIO_DIR
        target_dir.mkdir(parents=True, exist_ok=True)

        # Cache key
        hash_key = hashlib.md5(
            f"f5clone|{profile.id}|{profile.pitch_offset:.2f}|{profile.speed:.2f}|{profile.similarity_weight:.2f}|{clean_text}".encode("utf-8")
        ).hexdigest()
        output_wav = target_dir / f"clone_{hash_key}.wav"

        if not force and output_wav.exists() and output_wav.stat().st_size > 1000:
            return output_wav, {
                "engine": "cached_clone",
                "profile_id": profile.id,
                "character": profile.character_name,
                "cached": True
            }

        # 1. Native F5-TTS inference if available
        if self._check_f5_availability() and profile.reference_audio_path and Path(profile.reference_audio_path).exists():
            try:
                # F5-TTS inference invocation
                from f5_tts.infer.infer_cli import generate_speech
                generate_speech(
                    model="F5-TTS",
                    ref_audio=profile.reference_audio_path,
                    ref_text=profile.reference_text or "",
                    gen_text=clean_text,
                    output_file=str(output_wav),
                    speed=float(profile.speed)
                )
                if output_wav.exists() and output_wav.stat().st_size > 1000:
                    return output_wav, {
                        "engine": "f5_tts_native",
                        "profile_id": profile.id,
                        "character": profile.character_name,
                        "cached": False
                    }
            except Exception as e:
                print(f"[VoiceCloner] Native F5-TTS inference encountered error, executing hybrid fallback: {e}", flush=True)

        # 2. Hybrid Neural Synthesis Fallback (Kokoro-82M ONNX + Voice Director DSP)
        try:
            from backend.kokoro_engine import kokoro_engine
            from backend.voice_director import kokoro_voice_director, VOICE_MODEL_ALIASES

            resolved_voice = VOICE_MODEL_ALIASES.get(profile.base_voice_model, profile.base_voice_model)

            # Synthesize via Kokoro
            synth_res = kokoro_engine.synthesize(
                text=clean_text,
                voice_id=resolved_voice,
                speed=profile.speed,
                pitch_shift=profile.pitch_offset,
                director_style="neutral",
                intensity=profile.similarity_weight,
                output_dir=target_dir,
                force=force
            )

            if synth_res and synth_res.exists() and synth_res.stat().st_size > 1000:
                # Copy or link to output_wav
                if synth_res != output_wav:
                    shutil.copyfile(synth_res, output_wav)
                return output_wav, {
                    "engine": "hybrid_neural_fallback",
                    "base_voice": resolved_voice,
                    "profile_id": profile.id,
                    "character": profile.character_name,
                    "pitch_offset": profile.pitch_offset,
                    "speed": profile.speed,
                    "cached": False
                }
        except Exception as e:
            print(f"[VoiceCloner] Kokoro fallback failed: {e}", flush=True)

        # 3. Edge-TTS secondary fallback
        try:
            import edge_tts
            import asyncio

            async def _run_edge():
                edge_voice = "en-US-GuyNeural"
                if "heart" in profile.base_voice_model or "female" in profile.base_voice_model.lower():
                    edge_voice = "en-US-JennyNeural"

                pitch_str = f"{round((profile.pitch_offset - 1.0) * 10):+d}Hz"
                rate_str = f"{round((profile.speed - 1.0) * 100):+d}%"
                communicate = edge_tts.Communicate(clean_text, edge_voice, pitch=pitch_str, rate=rate_str)
                await communicate.save(str(output_wav))

            # Run in event loop or thread
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        pool.submit(asyncio.run, _run_edge()).result()
                else:
                    loop.run_until_complete(_run_edge())
            except Exception:
                asyncio.run(_run_edge())

            if output_wav.exists() and output_wav.stat().st_size > 1000:
                return output_wav, {
                    "engine": "edge_tts_fallback",
                    "profile_id": profile.id,
                    "character": profile.character_name,
                    "cached": False
                }
        except Exception as e:
            print(f"[VoiceCloner] Edge-TTS fallback failed: {e}", flush=True)

        return None, {"error": "All voice cloning and fallback synthesis attempts failed"}


# Global singleton
voice_cloner = VoiceCloner()
