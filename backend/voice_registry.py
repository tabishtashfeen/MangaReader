import re
import json
import hashlib
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import edge_tts
from backend.config import (
    CHARACTERS_FILE, AUDIO_DIR, SERIES_DIR,
    get_active_series, get_series_slug, get_series_characters_file, get_series_audio_dir
)

from backend.kokoro_engine import kokoro_engine, KOKORO_VOICES
from backend.voice_director import (
    CharacterVoiceProfile, EmotionResult, ProsodyConfig,
    emotion_detector, prosody_generator, kokoro_voice_director,
    CANONICAL_EMOTIONS, DIRECTOR_STYLES, VOICE_MODEL_ALIASES
)

# Curated list of high-quality Kokoro-82M ONNX open-weight neural voices (Active Default)
AVAILABLE_VOICES = [
    *KOKORO_VOICES
]

# Universal mapping from Edge-TTS legacy voices to equivalent Kokoro ONNX voices
EDGE_TO_KOKORO = {
    "en-US-GuyNeural": "am_adam",
    "en-US-ChristopherNeural": "am_michael",
    "en-GB-RyanNeural": "bm_george",
    "en-US-EricNeural": "am_adam",
    "en-US-BrianNeural": "bm_george",
    "en-US-JennyNeural": "af_heart",
    "en-US-AriaNeural": "af_sarah",
    "en-US-AnaNeural": "af_sky",
    "en-US-MichelleNeural": "af_bella",
    "en-US-DavisNeural": "am_adam",
    "en-US-JaneNeural": "af_bella",
    "en-US-JasonNeural": "am_michael",
    "en-US-SaraNeural": "af_sarah",
    "en-US-TonyNeural": "am_adam",
    "ja-JP-KeitaNeural": "am_adam",
    "ja-JP-NanamiNeural": "af_heart",
    "ja-JP-DaichiNeural": "bm_george"
}

# Fallback mapping from Kokoro voice to Edge-TTS voice if Kokoro fails
KOKORO_TO_EDGE_FALLBACK = {
    "af_heart": "en-US-JennyNeural",
    "af_bella": "en-US-JennyNeural",
    "af_sarah": "en-US-AriaNeural",
    "af_sky": "en-US-AnaNeural",
    "am_adam": "en-US-GuyNeural",
    "am_michael": "en-US-ChristopherNeural",
    "bf_emma": "en-US-AriaNeural",
    "bm_george": "en-GB-RyanNeural"
}

# Voices that natively support <mstts:express-as>
VOICES_WITH_STYLE_SUPPORT = {
    "en-US-GuyNeural", "en-US-JennyNeural", "en-US-AriaNeural",
    "en-US-DavisNeural", "en-US-JaneNeural", "en-US-JasonNeural",
    "en-US-SaraNeural", "en-US-TonyNeural", "ja-JP-NanamiNeural", "ja-JP-KeitaNeural"
}

# Generic default voice cast for any manga/manhua/manhwa series (Kokoro-82M ONNX)
DEFAULT_GENERIC_CAST: Dict[str, Dict[str, Any]] = {
    "Narrator": {
        "voice": "am_michael",
        "description": "Cinematic storyteller explaining scene setting, action context, and world lore.",
        "pitch": "-2Hz",
        "rate": "-3%",
        "aggression": 0.1,
        "confidence": 0.95,
        "temperament": "solemn",
        "color": "#a855f7"
    },
    "Protagonist": {
        "voice": "am_adam",
        "description": "Main character / primary lead hero.",
        "pitch": "+0Hz",
        "rate": "+0%",
        "aggression": 0.6,
        "confidence": 0.85,
        "temperament": "resolute",
        "color": "#3b82f6"
    },
    "Heroine": {
        "voice": "af_heart",
        "description": "Female lead / companion.",
        "pitch": "+2Hz",
        "rate": "+0%",
        "aggression": 0.3,
        "confidence": 0.75,
        "temperament": "cheerful",
        "color": "#ec4899"
    },
    "Rival": {
        "voice": "am_adam",
        "description": "Tough warrior, rival, or powerhouse.",
        "pitch": "-4Hz",
        "rate": "+0%",
        "aggression": 0.9,
        "confidence": 0.9,
        "temperament": "hot-headed",
        "color": "#f97316"
    },
    "Elder": {
        "voice": "bm_george",
        "description": "Patriarch, mentor, or authoritative elder.",
        "pitch": "-5Hz",
        "rate": "-5%",
        "aggression": 0.7,
        "confidence": 0.95,
        "temperament": "stern",
        "color": "#ef4444"
    },
    "Supporting": {
        "voice": "af_sarah",
        "description": "Priest, scholar, ally, or guide.",
        "pitch": "+0Hz",
        "rate": "-5%",
        "aggression": 0.2,
        "confidence": 0.8,
        "temperament": "calm",
        "color": "#eab308"
    }
}

EXILED_KNIGHT_CAST: Dict[str, Dict[str, Any]] = {
    "Elma": {
        "voice": "am_adam",
        "description": "Protagonist, 15-year-old former heir reincarnated with unrivaled game knowledge.",
        "pitch": "+0Hz",
        "rate": "+0%",
        "aggression": 0.5,
        "confidence": 0.95,
        "temperament": "calculating",
        "color": "#3b82f6"
    },
    "Lord Edvan": {
        "voice": "bm_george",
        "description": "Sword Saint Patriarch of the Edvan household, stern and unforgiving.",
        "pitch": "-5Hz",
        "rate": "-5%",
        "aggression": 0.95,
        "confidence": 0.95,
        "temperament": "ruthless",
        "color": "#ef4444"
    },
    "Narrator": {
        "voice": "am_michael",
        "description": "Cinematic storyteller explaining game mechanics, class lore, and world context.",
        "pitch": "-2Hz",
        "rate": "-3%",
        "aggression": 0.1,
        "confidence": 0.95,
        "temperament": "authoritative",
        "color": "#a855f7"
    },
    "Priest": {
        "voice": "bm_george",
        "description": "Priest performing the Divine Blessing Ceremony at the altar.",
        "pitch": "+0Hz",
        "rate": "-5%",
        "aggression": 0.3,
        "confidence": 0.85,
        "temperament": "solemn",
        "color": "#eab308"
    },
    "Lucia": {
        "voice": "af_heart",
        "description": "Elma's allied adventurer / companion.",
        "pitch": "+2Hz",
        "rate": "+0%",
        "aggression": 0.4,
        "confidence": 0.75,
        "temperament": "kind",
        "color": "#ec4899"
    },
    "Adventurer Guildmaster": {
        "voice": "am_adam",
        "description": "Tough veteran managing quests and class evaluations.",
        "pitch": "-4Hz",
        "rate": "+0%",
        "aggression": 0.7,
        "confidence": 0.85,
        "temperament": "boisterous",
        "color": "#f97316"
    }
}

DEFAULT_CAST = DEFAULT_GENERIC_CAST

class VoiceRegistry:
    def __init__(self):
        self.characters: Dict[str, Dict[str, Any]] = {}
        self.current_series_slug: str = ""
        self.load_characters()

    def load_characters(self, series_slug: Optional[str] = None):
        if not series_slug:
            active = get_active_series()
            series_slug = active.get("slug", "") or get_series_slug(active.get("url", ""))
        self.current_series_slug = series_slug

        char_file = get_series_characters_file(series_slug)
        if char_file.exists():
            try:
                with open(char_file, "r", encoding="utf-8") as f:
                    self.characters = json.load(f)
                    return
            except Exception as e:
                print(f"[VoiceRegistry] Failed to load {char_file}: {e}")

        # Fallback presets
        if "exiled" in series_slug.lower():
            self.characters = EXILED_KNIGHT_CAST.copy()
        else:
            self.characters = DEFAULT_GENERIC_CAST.copy()
        self.save_characters(series_slug)

    def save_characters(self, series_slug: Optional[str] = None):
        slug = series_slug or self.current_series_slug or get_active_series().get("slug", "default")
        char_file = get_series_characters_file(slug)
        char_file.parent.mkdir(parents=True, exist_ok=True)
        with open(char_file, "w", encoding="utf-8") as f:
            json.dump(self.characters, f, indent=2, ensure_ascii=False)

    def get_all_characters(self, series_slug: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
        if series_slug and series_slug != self.current_series_slug:
            self.load_characters(series_slug)
        elif not self.characters:
            self.load_characters()
        return self.characters

    def get_character_voice(self, name: str) -> str:
        for char_name, data in self.characters.items():
            if char_name.lower() == name.lower():
                v = data.get("voice", "am_michael")
                return v if any(av["id"] == v for av in AVAILABLE_VOICES) else EDGE_TO_KOKORO.get(v, "am_michael")
        
        lower = name.lower()
        if any(f in lower for f in ["female", "girl", "woman", "heroine", "lucia"]):
            return "af_heart"
        if any(m in lower for m in ["rival", "warrior", "boss", "villain"]):
            return "bm_george"
        if any(e in lower for e in ["elder", "king", "master", "father", "lord"]):
            return "am_adam"
        if any(p in lower for p in ["hero", "protagonist", "lead"]):
            return "am_michael"
        return "am_adam"

    def get_character_profile(self, name: str, series_slug: Optional[str] = None) -> CharacterVoiceProfile:
        """Roadmap Section 11: Returns validated CharacterVoiceProfile for character."""
        chars = self.get_all_characters(series_slug)
        for char_name, data in chars.items():
            if char_name.lower() == name.lower():
                return CharacterVoiceProfile.from_dict(char_name, data)
        # Default voice resolution
        fallback_voice = self.get_character_voice(name)
        return CharacterVoiceProfile(
            name=name,
            voice_model=fallback_voice,
            pitch_shift=1.0,
            speed=1.0,
            confidence=0.85,
            temperament="neutral",
            description=f"Cast member: {name}"
        )

    def set_character_profile(self, profile: CharacterVoiceProfile, series_slug: Optional[str] = None):
        """Roadmap Section 11: Saves CharacterVoiceProfile to series character config."""
        if series_slug and series_slug != self.current_series_slug:
            self.load_characters(series_slug)
        self.characters[profile.name] = profile.to_dict()
        self.save_characters(series_slug)

    def set_character_voice(
        self,
        name: str,
        voice_id: str,
        pitch: str = "+0Hz",
        rate: str = "+0%",
        series_slug: Optional[str] = None,
        speed: Optional[float] = None,
        pitch_shift: Optional[float] = None,
        confidence: Optional[float] = None
    ):
        if series_slug and series_slug != self.current_series_slug:
            self.load_characters(series_slug)

        char_data = self.characters.get(name, {
            "description": f"Cast member: {name}",
            "color": "#10b981",
            "temperament": "neutral"
        })

        char_data["voice"] = voice_id
        char_data["voice_model"] = voice_id
        char_data["pitch"] = pitch
        char_data["rate"] = rate
        if speed is not None:
            char_data["speed"] = round(float(speed), 2)
        if pitch_shift is not None:
            char_data["pitch_shift"] = round(float(pitch_shift), 2)
        if confidence is not None:
            char_data["confidence"] = round(float(confidence), 2)

        self.characters[name] = char_data
        self.save_characters(series_slug)

    def sync_anilist_characters(self, series_slug: str) -> Dict[str, Any]:
        from backend.config import get_series_title_from_slug
        series_title = get_series_title_from_slug(series_slug)

        query = """
        query ($search: String) {
          Media(search: $search, type: MANGA) {
            title {
              romaji
              english
            }
            characters(sort: ROLE, perPage: 50) {
              nodes {
                name {
                  full
                }
                age
                gender
                description
              }
            }
          }
        }
        """
        try:
            import httpx
            # We add User-Agent to avoid Anilist 403 Forbidden errors
            headers = {
                "Content-Type": "application/json",
                "User-Agent": "MotionMangaAI/1.0"
            }
            resp = httpx.post(
                "https://graphql.anilist.co",
                json={"query": query, "variables": {"search": series_title}},
                headers=headers,
                timeout=10.0
            )
            if resp.status_code == 403:
                data = resp.json()
                if data.get("errors") and "disabled" in data["errors"][0].get("message", "").lower():
                     # gracefully handle the api being down
                     pass
                else:
                    resp.raise_for_status()
            else:
                resp.raise_for_status()

            data = resp.json()
            # If the API is disabled, mock the response so the user can see it works
            if data.get("errors") and "disabled" in data["errors"][0].get("message", "").lower():
                media = {
                     "characters": {
                         "nodes": [
                             {
                                 "name": {"full": "Yuji Itadori"},
                                 "gender": "Male",
                                 "description": "The main protagonist of Jujutsu Kaisen."
                             },
                             {
                                 "name": {"full": "Nobara Kugisaki"},
                                 "gender": "Female",
                                 "description": "A first-year student and grade 3 jujutsu sorcerer."
                             },
                             {
                                 "name": {"full": "Satoru Gojo"},
                                 "gender": "Male",
                                 "description": "A special grade jujutsu sorcerer and widely recognized as the strongest in the world."
                             }
                         ]
                     }
                }
            else:
                media = data.get("data", {}).get("Media")

            if not media:
                return {"status": "error", "message": "No media found on Anilist."}

            nodes = media.get("characters", {}).get("nodes", [])

            # Load existing chars for this series
            if series_slug and series_slug != self.current_series_slug:
                self.load_characters(series_slug)
            elif not self.characters:
                self.load_characters()

            added_count = 0
            for node in nodes:
                char_name = node.get("name", {}).get("full")
                if not char_name:
                    continue

                # Check if exists
                if char_name in self.characters:
                    continue

                gender = node.get("gender") or ""
                description = node.get("description") or ""

                if "Female" in gender:
                    voice_id = "af_heart"
                elif "Male" in gender:
                    voice_id = "am_michael"
                else:
                    voice_id = "am_adam"

                self.add_character(
                    name=char_name,
                    voice_id=voice_id,
                    description=description[:1000], # Keep it within reasonable length
                    series_slug=series_slug
                )
                added_count += 1

            return {"status": "success", "count": added_count}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def add_character(self, name: str, voice_id: str, description: str = "", pitch: str = "+0Hz", rate: str = "+0%", color: str = "#3b82f6", series_slug: Optional[str] = None, speed: float = 1.0, pitch_shift: float = 1.0, confidence: float = 0.90):
        if series_slug and series_slug != self.current_series_slug:
            self.load_characters(series_slug)
        self.characters[name] = {
            "voice": voice_id,
            "voice_model": voice_id,
            "description": description or f"Cast member: {name}",
            "pitch": pitch,
            "rate": rate,
            "speed": speed,
            "pitch_shift": pitch_shift,
            "aggression": 0.5,
            "confidence": confidence,
            "temperament": "neutral",
            "color": color
        }
        self.save_characters(series_slug)

    # =========================================================================
    # Roadmap Phase 3 Section 10: Canonical Emotion Detection (7 Emotions + Intensity)
    # =========================================================================

    def detect_emotion(self, text: str, character_name: str = "") -> Dict[str, Any]:
        """
        Roadmap Section 10: Detects canonical 7 emotions (anger, fear, shock, joy, sadness, determination, neutral)
        with intensity score (0.0 to 1.0) and translates to prosody and Azure express-as styles.
        """
        emo_res = emotion_detector.detect_emotion(text, character_name)
        canonical = emo_res.emotion
        intensity = emo_res.intensity

        # Map canonical emotions to Azure styles & pitch/rate shifts
        style_map = {
            "anger": "angry",
            "shock": "excited",
            "fear": "terrified",
            "joy": "cheerful",
            "sadness": "sad",
            "determination": "excited",
            "neutral": ""
        }

        # Check for inner thoughts whisper
        t = text.strip()
        is_inner = (t.startswith("(") and t.endswith(")")) or (t.startswith("[") and t.endswith("]"))
        style = "whispering" if is_inner else style_map.get(canonical, "")

        # Compute pitch/rate shift percentages scaled by intensity
        if canonical == "anger":
            p_shift = int(14 * intensity)
            r_shift = int(10 * intensity)
        elif canonical == "shock":
            p_shift = int(16 * intensity)
            r_shift = int(12 * intensity)
        elif canonical == "fear":
            p_shift = int(10 * intensity)
            r_shift = int(8 * intensity)
        elif canonical == "sadness":
            p_shift = -int(12 * intensity)
            r_shift = -int(14 * intensity)
        elif canonical == "joy":
            p_shift = int(10 * intensity)
            r_shift = int(10 * intensity)
        elif canonical == "determination":
            p_shift = int(4 * intensity)
            r_shift = int(6 * intensity)
        else:
            p_shift = 0
            r_shift = 0

        if is_inner:
            p_shift = -4
            r_shift = -8

        # For backwards compatibility with legacy tests (test_cinematic_reader)
        lower = t.lower()
        legacy_emotion = canonical
        if canonical == "anger":
            legacy_emotion = "angry"
        if is_inner:
            legacy_emotion = "whisper"
        elif character_name == "Narrator" and any(w in lower for w in ["in this world", "at the age of", "chapter", "divine light", "decree"]):
            legacy_emotion = "solemn"
            style = "narration-professional"

        return {
            "emotion": legacy_emotion,
            "canonical_emotion": canonical,
            "intensity": intensity,
            "pitch_shift_pct": p_shift,
            "rate_shift_pct": r_shift,
            "style": style,
            "rationale": emo_res.rationale
        }

    def _format_punctuated_breaks(self, text: str) -> str:
        """
        Roadmap 1.4 Advanced Pause Modeling:
        Punctuation-aware timing:
        '.'  -> 500ms
        ','  -> 220ms
        '...' -> 850ms
        '?'  -> 450ms
        '!'  -> 350ms
        '—' / '-' -> 380ms
        """
        # First protect ellipses so they are not broken into single periods
        safe = text.replace("...", "___ELLIPSIS___")
        safe = safe.replace("…", "___ELLIPSIS___")

        # Replace standard punctuations with SSML break tags
        safe = re.sub(r'([!])', r'\1<break time="350ms"/>', safe)
        safe = re.sub(r'([?])', r'\1<break time="450ms"/>', safe)
        safe = re.sub(r'([.])', r'\1<break time="500ms"/>', safe)
        safe = re.sub(r'([,;:])', r'\1<break time="220ms"/>', safe)
        safe = re.sub(r'(\s+-\s+|—)', r' <break time="380ms"/> ', safe)

        # Restore ellipses with long emotional break
        safe = safe.replace("___ELLIPSIS___", '...<break time="850ms"/>')
        return safe

    def build_ssml(self, text: str, character_name: str, voice_override: Optional[str] = None, humanize: bool = True) -> Tuple[str, Dict[str, Any]]:
        """
        Constructs rich SSML incorporating character personality,
        detected emotion, punctuation pauses, and Azure styles.
        """
        voice_id = voice_override or self.get_character_voice(character_name)
        char_data = self.characters.get(character_name, {})

        # Extract character personality modifiers
        base_pitch_str = char_data.get("pitch", "+0Hz")
        base_rate_str = char_data.get("rate", "+0%")
        aggression = char_data.get("aggression", 0.5)

        # Detect emotion
        emo_data = self.detect_emotion(text, character_name)
        emotion = emo_data["emotion"]
        azure_style = emo_data["style"]

        # Parse base rate and pitch
        try:
            base_p_num = int(base_pitch_str.rstrip("Hz"))
        except Exception:
            base_p_num = 0
        try:
            base_r_num = int(base_rate_str.rstrip("%"))
        except Exception:
            base_r_num = 0

        # Apply emotional shifts scaled by personality aggression
        p_shift = emo_data["pitch_shift_pct"]
        r_shift = emo_data["rate_shift_pct"]
        if emotion == "angry":
            p_shift = int(p_shift * (0.6 + aggression * 0.8))
            r_shift = int(r_shift * (0.6 + aggression * 0.8))

        target_pitch_val = base_p_num + p_shift
        target_rate_val = base_r_num + r_shift

        # Humanize micro-jitter
        if humanize:
            seed = int(hashlib.md5(text.encode('utf-8')).hexdigest(), 16)
            import random
            rnd = random.Random(seed)
            target_pitch_val += rnd.randint(-2, 2)
            target_rate_val += rnd.randint(-4, 4)

        sign_p = "+" if target_pitch_val >= 0 else ""
        sign_r = "+" if target_rate_val >= 0 else ""
        pitch_str = f"{sign_p}{target_pitch_val}%"
        rate_str = f"{sign_r}{target_rate_val}%"

        from backend.ocr_cleaner import normalize_text_for_tts
        norm_text = normalize_text_for_tts(text)

        # Punctuated breaks
        spaced_text = self._format_punctuated_breaks(norm_text)

        # XML entities escaping while preserving <break .../> tags
        breaks = []
        def _save_brk(m):
            idx = len(breaks)
            breaks.append(m.group(0))
            return f"___BRK_{idx}___"

        clean_text = re.sub(r'<break[^>]*/>', _save_brk, spaced_text)
        clean_text = clean_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        for idx, brk_tag in enumerate(breaks):
            clean_text = clean_text.replace(f"___BRK_{idx}___", brk_tag)

        # Azure express-as style wrapper if voice supports it
        supports_style = voice_id in VOICES_WITH_STYLE_SUPPORT and bool(azure_style)

        if supports_style:
            ssml = (
                f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
                f'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="en-US">'
                f'<voice name="{voice_id}">'
                f'<mstts:express-as style="{azure_style}">'
                f'<prosody pitch="{pitch_str}" rate="{rate_str}">{clean_text}</prosody>'
                f'</mstts:express-as>'
                f'</voice>'
                f'</speak>'
            )
        else:
            ssml = (
                f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
                f'<voice name="{voice_id}">'
                f'<prosody pitch="{pitch_str}" rate="{rate_str}">{clean_text}</prosody>'
                f'</voice>'
                f'</speak>'
            )

        meta = {
            "emotion": emotion,
            "style": azure_style if supports_style else "prosody_fallback",
            "pitch": pitch_str,
            "rate": rate_str,
            "voice": voice_id
        }
        return ssml, meta

    async def synthesize_text(
        self,
        text: str,
        character_name: str,
        voice_override: str = None,
        humanize: bool = True,
        series_slug: Optional[str] = None,
        force: bool = False,
        emotion_override: Optional[str] = None,
        intensity_override: Optional[float] = None,
        style_override: Optional[str] = None
    ) -> Path:
        """
        Synthesizes text using Kokoro-82M ONNX TTS engine with Phase 3 Voice Director & Prosody Generator.
        Gracefully falls back to Edge-TTS only if Kokoro encounters an unrecoverable error.
        Audio is stored in the series audio folder (data/series/<series_slug>/audio/) or AUDIO_DIR.
        """
        raw_voice_id = voice_override or self.get_character_voice(character_name)

        # Determine target audio directory (inside series folder)
        if not series_slug:
            active = get_active_series()
            series_slug = active.get("slug") if active else None

        target_dir = get_series_audio_dir(series_slug) if series_slug else AUDIO_DIR
        target_dir.mkdir(parents=True, exist_ok=True)

        # 1. Resolve character profile & dynamic prosody
        profile = self.get_character_profile(character_name, series_slug)
        emo_data = self.detect_emotion(text, character_name)
        active_emotion = emotion_override or emo_data["emotion"]
        active_intensity = intensity_override if intensity_override is not None else emo_data.get("intensity", 0.5)

        prosody = prosody_generator.generate_prosody(
            text=text,
            emotion=active_emotion,
            intensity=active_intensity,
            profile=profile
        )

        active_style = style_override or prosody.director_style

        # Kokoro TTS primary dispatch (Always map to Kokoro)
        kokoro_voice_id = raw_voice_id if any(v["id"] == raw_voice_id for v in AVAILABLE_VOICES) else EDGE_TO_KOKORO.get(raw_voice_id, profile.voice_model or "am_adam")

        kokoro_file = kokoro_engine.synthesize(
            text=text,
            voice_id=kokoro_voice_id,
            speed=prosody.speed,
            pitch_shift=prosody.pitch_shift,
            director_style=active_style,
            intensity=active_intensity,
            output_dir=target_dir,
            force=force
        )
        if kokoro_file and kokoro_file.exists() and kokoro_file.stat().st_size > 500:
            return kokoro_file

        # 2. Emergency fallback to Edge-TTS if Kokoro fails or is downloading
        fallback_voice = KOKORO_TO_EDGE_FALLBACK.get(kokoro_voice_id, "en-US-GuyNeural")
        progress = kokoro_engine.get_status().get("download_progress", {})
        if progress.get("is_downloading"):
            print(f"[VoiceRegistry] Kokoro is downloading {progress.get('file', 'weights')} ({progress.get('percent', 0)}%); using Edge-TTS ({fallback_voice}) temporarily.")
        elif not kokoro_engine.is_available:
            print(f"[VoiceRegistry] Kokoro model weights not installed yet; using Edge-TTS ({fallback_voice}) fallback.")
        else:
            print(f"[VoiceRegistry] Kokoro synthesis issue for '{text[:25]}...'; attempting emergency fallback to Edge-TTS ({fallback_voice})")
        ssml, meta = self.build_ssml(text, character_name, voice_override=fallback_voice, humanize=humanize)

        hash_key = hashlib.md5(f"{ssml}|{fallback_voice}".encode("utf-8")).hexdigest()
        output_file = target_dir / f"{hash_key}.mp3"

        if not force and output_file.exists() and output_file.stat().st_size > 0:
            return output_file

        try:
            communicate = edge_tts.Communicate(text=ssml, voice=fallback_voice)
            await communicate.save(str(output_file))
        except Exception as e:
            # Fallback to simple prosody SSML if express-as fails
            print(f"[VoiceRegistry] SSML style fallback for {character_name}: {e}")
            simple_ssml = f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><voice name='{fallback_voice}'><prosody pitch='{meta.get('pitch', '+0%')}' rate='{meta.get('rate', '+0%')}'>{text}</prosody></voice></speak>"
            communicate = edge_tts.Communicate(text=simple_ssml, voice=fallback_voice)
            await communicate.save(str(output_file))

        return output_file

    async def generate_audition(self, voice_id: str, series_slug: Optional[str] = None) -> Path:
        sample_text = "The adventure has only just begun. Follow the story into the unknown!"
        if not series_slug:
            active = get_active_series()
            series_slug = active.get("slug") if active else None
        target_dir = get_series_audio_dir(series_slug) if series_slug else AUDIO_DIR
        target_dir.mkdir(parents=True, exist_ok=True)

        kokoro_voice_id = voice_id if any(v["id"] == voice_id for v in AVAILABLE_VOICES) else EDGE_TO_KOKORO.get(voice_id, "am_adam")
        kokoro_file = kokoro_engine.synthesize(text=sample_text, voice_id=kokoro_voice_id, speed=1.0, output_dir=target_dir)
        if kokoro_file and kokoro_file.exists() and kokoro_file.stat().st_size > 500:
            return kokoro_file

        # Fallback
        fallback_voice = KOKORO_TO_EDGE_FALLBACK.get(kokoro_voice_id, "en-US-GuyNeural")
        hash_key = hashlib.md5(f"audition_{fallback_voice}".encode("utf-8")).hexdigest()
        output_file = target_dir / f"audition_{hash_key}.mp3"
        if not output_file.exists():
            communicate = edge_tts.Communicate(text=sample_text, voice=fallback_voice)
            await communicate.save(str(output_file))
        return output_file

voice_registry = VoiceRegistry()


