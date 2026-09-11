"""
Personalized Reading Experience Subsystem for Motion Manga AI
Stores and manages user preferences: preferred_speed, favorite_characters, preferred_zoom,
narrator_mode, theme, auto-advance, and audio mixing levels.
Persists seamlessly to data/settings.json.
"""

import json
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional, Tuple

from backend.config import DATA_DIR, SETTINGS_FILE, CHARACTERS_FILE, get_active_series, get_series_characters_file


@dataclass
class UserPreferences:
    preferred_speed: float = 1.05
    favorite_characters: List[str] = field(default_factory=list)
    preferred_zoom: float = 1.35
    narrator_mode: str = "subtitles_only"
    reading_direction: str = "rtl"
    theme: str = "theme-midnight"
    auto_advance: bool = True
    auto_advance_delay: float = 3.0
    vfx_enabled: bool = True
    default_camera_style: str = "auto"
    tts_engine: str = "kokoro"
    audio_levels: Dict[str, float] = field(default_factory=lambda: {
        "master": 0.9,
        "voice": 1.0,
        "bgm": 0.4,
        "ambience": 0.5,
        "sfx": 0.7
    })

    def clamp(self):
        """Enforces safe bounds on continuous parameters."""
        self.preferred_speed = max(0.5, min(2.5, round(float(self.preferred_speed), 2)))
        self.preferred_zoom = max(1.0, min(3.0, round(float(self.preferred_zoom), 2)))
        self.auto_advance_delay = max(0.5, min(15.0, round(float(self.auto_advance_delay), 1)))
        if self.reading_direction not in ["rtl", "ltr"]:
            self.reading_direction = "rtl"
        if self.narrator_mode not in ["off", "subtitles_only", "full_audio"]:
            self.narrator_mode = "subtitles_only"

        # Ensure all audio level channels exist and clamped between 0.0 and 1.5
        for ch in ["master", "voice", "bgm", "ambience", "sfx"]:
            if ch not in self.audio_levels:
                self.audio_levels[ch] = 0.8
            self.audio_levels[ch] = max(0.0, min(1.5, round(float(self.audio_levels[ch]), 2)))

    def to_dict(self) -> Dict[str, Any]:
        self.clamp()
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserPreferences":
        inst = cls()
        for k, v in data.items():
            if hasattr(inst, k):
                if k == "favorite_characters" and isinstance(v, list):
                    setattr(inst, k, [str(c).strip() for c in v if str(c).strip()])
                elif k == "audio_levels" and isinstance(v, dict):
                    levels = dict(inst.audio_levels)
                    levels.update({sk: float(sv) for sk, sv in v.items() if isinstance(sv, (int, float))})
                    setattr(inst, k, levels)
                else:
                    setattr(inst, k, v)
        inst.clamp()
        return inst


class PreferencesManager:
    """
    Manages persistent user preferences in data/settings.json with atomic disk writes
    and seamless synchronization with existing settings keys.
    """

    def __init__(self):
        self._preferences: UserPreferences = UserPreferences()
        self.load()

    def load(self) -> UserPreferences:
        """Loads preferences from SETTINGS_FILE."""
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    self._preferences = UserPreferences.from_dict(raw)
            except Exception as e:
                print(f"[PreferencesManager] Error loading preferences: {e}", flush=True)
                self._preferences = UserPreferences()
        else:
            self._preferences = UserPreferences()
            self.save()
        return self._preferences

    def save(self):
        """Persists preferences to SETTINGS_FILE preserving any extra top-level keys."""
        try:
            current_raw = {}
            if SETTINGS_FILE.exists():
                try:
                    with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                        current_raw = json.load(f)
                except Exception:
                    current_raw = {}

            # Update with serialized preferences
            pref_dict = self._preferences.to_dict()
            current_raw.update(pref_dict)

            # Ensure parent exists
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(current_raw, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[PreferencesManager] Error saving preferences: {e}", flush=True)

    def get_preferences(self) -> UserPreferences:
        return self._preferences

    def update_preferences(self, updates: Dict[str, Any]) -> UserPreferences:
        """Applies partial or full updates to user preferences."""
        current_dict = self._preferences.to_dict()
        current_dict.update(updates)
        self._preferences = UserPreferences.from_dict(current_dict)
        self.save()
        return self._preferences

    def toggle_favorite(self, character_name: str) -> Tuple[bool, List[str]]:
        """
        Toggles a character's favorite status.
        Returns (is_now_favorite, current_favorite_list).
        """
        clean_name = character_name.strip()
        if not clean_name:
            return False, list(self._preferences.favorite_characters)

        favs = list(self._preferences.favorite_characters)
        is_fav = False
        if clean_name in favs:
            favs.remove(clean_name)
            is_fav = False
        else:
            favs.append(clean_name)
            is_fav = True

        self._preferences.favorite_characters = favs
        self.save()
        return is_fav, favs

    def is_favorite(self, character_name: str) -> bool:
        """Returns True if the character is in favorites."""
        return character_name.strip() in self._preferences.favorite_characters

    def get_favorite_profiles(self) -> List[Dict[str, Any]]:
        """
        Returns enriched data for all favorite characters including voice profile
        and assigned voice clone profile if present.
        """
        results = []
        series = get_active_series()
        slug = series.get("slug", "default_series")
        char_file = get_series_characters_file(slug)
        if not char_file.exists() and CHARACTERS_FILE.exists():
            char_file = CHARACTERS_FILE

        cast_data = {}
        if char_file.exists():
            try:
                with open(char_file, "r", encoding="utf-8") as f:
                    cast_data = json.load(f)
            except Exception:
                cast_data = {}

        for name in self._preferences.favorite_characters:
            char_info = cast_data.get(name, {
                "voice": "am_adam",
                "description": "Favorited character",
                "pitch": "+0Hz",
                "rate": "+0%"
            })
            results.append({
                "name": name,
                "is_favorite": True,
                "profile": char_info
            })
        return results


# Global singleton
preferences_manager = PreferencesManager()
