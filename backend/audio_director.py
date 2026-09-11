"""
Motion Manga AI - Audio Director & Multi-Channel Mixing Engine (Phase 5)
Manages 5-channel audio bus configuration (Master, Voice, BGM, Ambience, Combat SFX),
intelligent dynamic ducking parameters, and procedural scene ambience soundscape presets.
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional
import math
import json
from pathlib import Path
from backend.config import DATA_DIR, SETTINGS_FILE


@dataclass
class AudioMixerConfig:
    """Represents the 5-channel audio bus levels, mute states, and dynamic ducking settings."""
    master_volume: float = 1.0
    voice_volume: float = 1.0
    bgm_volume: float = 0.35
    ambience_volume: float = 0.45
    sfx_volume: float = 0.75

    master_muted: bool = False
    voice_muted: bool = False
    bgm_muted: bool = False
    ambience_muted: bool = False
    sfx_muted: bool = False

    ducking_enabled: bool = True
    ducking_attenuation_db: float = -14.0
    ducking_ratio: float = 0.25  # Linear gain multiplier during voice ducking (approx -12 to -14dB)
    attack_ms: int = 120
    release_ms: int = 400

    scene_override: Optional[str] = "auto"  # "auto", "battle", "church", "forest", "dungeon", "royal_hall", "slice_of_life"

    def clamp(self):
        """Clamps all volume levels between 0.0 and 1.0 and bounds timing values."""
        self.master_volume = max(0.0, min(1.0, float(self.master_volume)))
        self.voice_volume = max(0.0, min(1.0, float(self.voice_volume)))
        self.bgm_volume = max(0.0, min(1.0, float(self.bgm_volume)))
        self.ambience_volume = max(0.0, min(1.0, float(self.ambience_volume)))
        self.sfx_volume = max(0.0, min(1.0, float(self.sfx_volume)))
        self.ducking_ratio = max(0.05, min(0.95, float(self.ducking_ratio)))
        self.attack_ms = max(20, min(1000, int(self.attack_ms)))
        self.release_ms = max(50, min(3000, int(self.release_ms)))
        if self.ducking_attenuation_db > 0:
            self.ducking_attenuation_db = -abs(self.ducking_attenuation_db)

    def calculate_effective_gain(self, channel: str, is_speaking: bool = False) -> float:
        """
        Calculates final effective linear gain (0.0 - 1.0) for a channel,
        incorporating channel mute, master mute, and dynamic ducking.
        """
        if self.master_muted:
            return 0.0

        channel = channel.lower()
        if channel == "master":
            return self.master_volume

        if channel in ("voice", "dialogue"):
            return 0.0 if self.voice_muted else (self.voice_volume * self.master_volume)

        if channel == "sfx":
            return 0.0 if self.sfx_muted else (self.sfx_volume * self.master_volume)

        if channel == "bgm":
            if self.bgm_muted:
                return 0.0
            gain = self.bgm_volume * self.master_volume
            if is_speaking and self.ducking_enabled:
                gain *= self.ducking_ratio
            return gain

        if channel == "ambience":
            if self.ambience_muted:
                return 0.0
            gain = self.ambience_volume * self.master_volume
            if is_speaking and self.ducking_enabled:
                gain *= self.ducking_ratio
            return gain

        return 0.0


@dataclass
class AmbiencePreset:
    """Defines acoustic properties, instrumentation, and synthesis recipe for a scene soundscape."""
    scene: str
    title: str
    description: str
    instrumentation: List[str]
    mood: str
    tempo_bpm: int
    elements: Dict[str, Any] = field(default_factory=dict)


# Canonical 6 Scene Ambience Presets (Roadmap Section 18)
CANONICAL_AMBIENCE_PRESETS: Dict[str, AmbiencePreset] = {
    "church": AmbiencePreset(
        scene="church",
        title="Sacred Cathedral Choir",
        description="Luminous choir vocal formant filters simulating resonant angelic harmonics with cathedral reverb.",
        instrumentation=["Choir Formant Vowels (Aah/Ooh)", "Cathedral Acoustic Reverb", "Organ Drone Pedals", "Divine Chimes"],
        mood="peaceful",
        tempo_bpm=54,
        elements={
            "formant_frequencies": [800, 1200, 2400],
            "reverb_decay_sec": 4.5,
            "drone_root": "C3",
            "chime_intervals": ["C5", "E5", "G5", "C6"]
        }
    ),
    "forest": AmbiencePreset(
        scene="forest",
        title="Whispering Canopy & Birds",
        description="Filtered atmospheric pink noise wind gusts layered with randomized sinusoidal FM bird chirping oscillators.",
        instrumentation=["Wind Gust Noise Shapers", "Atmospheric Canopy Rustle", "Procedural FM Bird Calls", "Gentle Stream Resonance"],
        mood="mysterious",
        tempo_bpm=60,
        elements={
            "wind_filter_freq": 650,
            "wind_sweep_hz": 280,
            "bird_chirp_rate_sec": 3.2,
            "fm_mod_index": 2.5
        }
    ),
    "dungeon": AmbiencePreset(
        scene="dungeon",
        title="Cavernous Catacombs & Dripping Echoes",
        description="Deep resonant sub-bass cavern drone with high-Q water droplet pings and long stereo delay reflection tails.",
        instrumentation=["Sub Cavern Drone (45Hz)", "High-Q Water Droplets", "Multi-tap Cavern Echo Delay", "Ominous Low-end Shimmers"],
        mood="tense",
        tempo_bpm=48,
        elements={
            "drone_hz": 48.0,
            "droplet_high_q": 18.0,
            "echo_delay_ms": 380,
            "echo_feedback": 0.45
        }
    ),
    "battle": AmbiencePreset(
        scene="battle",
        title="War Drums & Combat Tension",
        description="Rhythmic low-frequency war drums, taiko pulses, and martial percussion building tension for action sequences.",
        instrumentation=["Taiko Sub-Bass Thumps", "Syncopated War Drum Beats", "Martial Percussion Shuffles", "Tension Drone"],
        mood="tense",
        tempo_bpm=128,
        elements={
            "drum_kick_hz": 85.0,
            "drum_decay_ms": 420,
            "sub_bass_pulse": True,
            "accent_interval_sec": 2.2
        }
    ),
    "royal_hall": AmbiencePreset(
        scene="royal_hall",
        title="Grand Sovereign Hall",
        description="Slow majestic chamber string pads with baroque harpsichord and piano overtone sparkles.",
        instrumentation=["Chamber String Pads", "Harpsichord Arpeggios", "Refined Marble Reflections", "Ceremonial Drone"],
        mood="dramatic",
        tempo_bpm=64,
        elements={
            "chords": [
                ["D3", "A3", "F4", "D5"],
                ["Bb2", "F3", "D4", "Bb4"],
                ["G2", "D3", "Bb3", "G4"],
                ["A2", "E3", "C#4", "A4"]
            ],
            "pad_decay_sec": 6.0
        }
    ),
    "slice_of_life": AmbiencePreset(
        scene="slice_of_life",
        title="Sunlit Breeze & Acoustic Warmth",
        description="Warm acoustic guitar and harp chord progressions layered with a gentle outdoor breeze.",
        instrumentation=["Warm Acoustic Arpeggios", "Soft Triangle Harp Plucks", "Gentle Breeze Filter", "Town Ambient Warmth"],
        mood="peaceful",
        tempo_bpm=72,
        elements={
            "chords": [
                ["F3", "A3", "C4", "E4"],
                ["C3", "G3", "C4", "E4"],
                ["D3", "F3", "A3", "D4"],
                ["G2", "D3", "G3", "B3"]
            ],
            "arpeggio_speed_ms": 280
        }
    )
}


class AudioDirector:
    """
    Subsystem managing audio mixing, discrete 5-channel gain buses,
    intelligent dynamic ducking, and canonical scene ambience soundscapes.
    """

    def __init__(self):
        self.config = self._load_initial_config()

    def _load_initial_config(self) -> AudioMixerConfig:
        """Loads audio mixer settings from persistent settings.json or defaults."""
        config = AudioMixerConfig()
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                mixer_data = data.get("audio_mixer", {})
                if mixer_data:
                    for k, v in mixer_data.items():
                        if hasattr(config, k):
                            setattr(config, k, v)
                else:
                    # Sync with legacy root fields if present
                    if "sfx_enabled" in data:
                        config.sfx_muted = not bool(data["sfx_enabled"])
                    if "bgm_enabled" in data:
                        config.bgm_muted = not bool(data["bgm_enabled"])
            except Exception as e:
                print(f"[AudioDirector] Warning: Could not read settings file: {e}")

        config.clamp()
        return config

    def save_config(self):
        """Persists mixer configuration to settings.json under the 'audio_mixer' key."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        current = {}
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    current = json.load(f)
            except Exception:
                current = {}

        current["audio_mixer"] = asdict(self.config)
        # Mirror root legacy booleans for backwards compatibility
        current["sfx_enabled"] = not self.config.sfx_muted
        current["bgm_enabled"] = not self.config.bgm_muted

        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(current, f, indent=2)
        except Exception as e:
            print(f"[AudioDirector] Error saving mixer settings: {e}")

    def get_mixer_config(self) -> Dict[str, Any]:
        """Returns the active mixer configuration dictionary."""
        return asdict(self.config)

    def update_mixer_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Applies updates to the mixer configuration, clamps values, and persists to disk."""
        for k, v in updates.items():
            if hasattr(self.config, k):
                # Type coerce
                expected_type = type(getattr(self.config, k))
                if expected_type is bool:
                    setattr(self.config, k, bool(v))
                elif expected_type is float:
                    setattr(self.config, k, float(v))
                elif expected_type is int:
                    setattr(self.config, k, int(v))
                elif expected_type is str or getattr(self.config, k) is None:
                    setattr(self.config, k, str(v) if v is not None else None)

        self.config.clamp()
        self.save_config()
        return asdict(self.config)

    def get_ambience_presets(self) -> List[Dict[str, Any]]:
        """Returns list of all canonical ambience presets."""
        return [asdict(preset) for preset in CANONICAL_AMBIENCE_PRESETS.values()]

    def get_preset_for_scene(self, scene: str) -> Optional[Dict[str, Any]]:
        """Returns the ambience preset for a specific scene type."""
        scene_key = scene.lower().strip()
        preset = CANONICAL_AMBIENCE_PRESETS.get(scene_key)
        if not preset:
            preset = CANONICAL_AMBIENCE_PRESETS.get("royal_hall")
        return asdict(preset) if preset else None


# Global singleton instance
audio_director = AudioDirector()
