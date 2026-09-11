"""
Voice Director & Voice Intelligence Engine for Motion Manga AI (Phase 3 V2 Architecture)
Implements:
1. Emotion Detection (anger, fear, shock, joy, sadness, determination, neutral + intensity scoring)
2. Character Voice Profiles (voice_model, pitch_shift, speed, confidence)
3. Dynamic Prosody Generation (dynamic pacing, emotional speed/pitch modulation, punctuation pauses)
4. Kokoro Voice Director (Angry, Sad, Cheerful, Whispering, Shouting, Narration styles with DSP)
"""

import os
import re
import json
import math
import hashlib
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union
import numpy as np

# Canonical 7 Emotions from Roadmap Section 10
CANONICAL_EMOTIONS = [
    "anger",
    "fear",
    "shock",
    "joy",
    "sadness",
    "determination",
    "neutral"
]

# Canonical 6 Voice Director Styles from Roadmap Section 13
DIRECTOR_STYLES = [
    "angry",
    "sad",
    "cheerful",
    "whispering",
    "shouting",
    "narration",
    "neutral"
]

# Voice Model Aliases for Kokoro-82M ONNX
VOICE_MODEL_ALIASES = {
    # Roadmap voice alias
    "kokoro_f_1": "af_heart",
    "kokoro_f_2": "af_bella",
    "kokoro_f_3": "af_sarah",
    "kokoro_f_4": "af_sky",
    "kokoro_m_1": "am_adam",
    "kokoro_m_2": "am_michael",
    "kokoro_m_3": "bm_george",
    "kokoro_f_british": "bf_emma",
    "kokoro_m_british": "bm_george",
}


@dataclass
class CharacterVoiceProfile:
    """
    Roadmap Section 11: Character Voice Profile specification.
    Example:
    {
      "voice_model": "kokoro_f_1",
      "pitch_shift": 1.1,
      "speed": 1.05,
      "confidence": 0.9
    }
    """
    name: str
    voice_model: str = "am_adam"
    pitch_shift: float = 1.0     # 1.0 = normal, 1.1 = +10% higher, 0.9 = -10% lower
    speed: float = 1.0           # 1.0 = normal, 1.05 = +5% faster
    confidence: float = 0.90     # 0.0 to 1.0 assignment confidence
    temperament: str = "neutral"
    description: str = ""
    color: str = "#3b82f6"
    emotion_modifiers: Dict[str, Dict[str, float]] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> "CharacterVoiceProfile":
        """Constructs and normalizes a voice profile from dict, supporting legacy fields."""
        raw_voice = data.get("voice_model") or data.get("voice") or "am_adam"
        resolved_voice = VOICE_MODEL_ALIASES.get(raw_voice, raw_voice)

        # Parse speed (support float, or legacy rate string like "+5%" or "-10%")
        raw_speed = data.get("speed") if data.get("speed") is not None else data.get("rate", 1.0)
        if isinstance(raw_speed, str):
            try:
                rate_num = int(raw_speed.rstrip("%"))
                speed_val = max(0.6, min(1.8, 1.0 + (rate_num / 100.0)))
            except Exception:
                speed_val = 1.0
        else:
            speed_val = float(raw_speed if raw_speed is not None else 1.0)

        # Parse pitch_shift (support float, or legacy pitch string like "+2Hz", "+10%")
        raw_pitch = data.get("pitch_shift") if data.get("pitch_shift") is not None else data.get("pitch", 1.0)
        if isinstance(raw_pitch, str):
            try:
                clean_p = raw_pitch.replace("Hz", "").replace("%", "")
                p_num = int(clean_p)
                pitch_val = max(0.7, min(1.5, 1.0 + (p_num / 100.0 if "%" in raw_pitch else p_num * 0.02)))
            except Exception:
                pitch_val = 1.0
        else:
            pitch_val = float(raw_pitch if raw_pitch is not None else 1.0)

        confidence_val = float(data.get("confidence", 0.90))

        return cls(
            name=name,
            voice_model=resolved_voice,
            pitch_shift=round(pitch_val, 2),
            speed=round(speed_val, 2),
            confidence=round(confidence_val, 2),
            temperament=data.get("temperament", "neutral"),
            description=data.get("description", ""),
            color=data.get("color", "#3b82f6"),
            emotion_modifiers=data.get("emotion_modifiers", {})
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serializes profile matching the roadmap schema and legacy compatibility."""
        return {
            "name": self.name,
            "voice_model": self.voice_model,
            "voice": self.voice_model,  # Legacy compatibility
            "pitch_shift": self.pitch_shift,
            "speed": self.speed,
            "confidence": self.confidence,
            "temperament": self.temperament,
            "description": self.description,
            "color": self.color,
            "pitch": f"{'+' if self.pitch_shift >= 1.0 else ''}{int((self.pitch_shift - 1.0) * 100)}%",
            "rate": f"{'+' if self.speed >= 1.0 else ''}{int((self.speed - 1.0) * 100)}%",
            "emotion_modifiers": self.emotion_modifiers
        }


@dataclass
class EmotionResult:
    """Roadmap Section 10: Emotion detection output schema."""
    emotion: str            # anger, fear, shock, joy, sadness, determination, neutral
    intensity: float        # 0.0 to 1.0
    method: str = "lexicon_heuristic"
    rationale: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "emotion": self.emotion,
            "intensity": round(float(self.intensity), 2),
            "method": self.method,
            "rationale": self.rationale
        }


@dataclass
class ProsodyConfig:
    """Roadmap Section 12: Prosody Generation configuration for Kokoro synthesis."""
    speed: float            # Dynamic tempo
    pitch_shift: float      # Pitch scaling multiplier
    pause_durations: Dict[str, int] = field(default_factory=lambda: {
        "period": 500,
        "comma": 220,
        "ellipsis": 850,
        "question": 450,
        "exclamation": 350,
        "dash": 380
    })
    director_style: str = "neutral"
    intensity: float = 0.5
    ssml: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "speed": round(self.speed, 2),
            "pitch_shift": round(self.pitch_shift, 2),
            "pause_durations": self.pause_durations,
            "director_style": self.director_style,
            "intensity": round(self.intensity, 2)
        }


# =============================================================================
# 1. EMOTION DETECTOR (Roadmap Section 10)
# =============================================================================

class EmotionDetector:
    """
    Roadmap Section 10: Emotion Detection.
    Detects 7 canonical emotions:
    - anger
    - fear
    - shock
    - joy
    - sadness
    - determination
    - neutral
    Outputs: { "emotion": "anger", "intensity": 0.85 }
    """

    def __init__(self):
        # Weighted lexicons for manga dialogue emotions
        self.anger_lexicon = {
            "KILL": 1.0, "DIE": 1.0, "BASTARD": 0.9, "TRASH": 0.9, "DISGRACE": 0.85,
            "UNFORGIVABLE": 0.95, "FOOL": 0.75, "COWARD": 0.85, "INSOLENT": 0.85,
            "WEAKLING": 0.8, "CURSE": 0.8, "DAMN": 0.75, "SHUT": 0.75, "CRUSH": 0.85,
            "DESTROY": 0.9, "RUTHLESS": 0.8, "EXECUTE": 0.95, "BANISHED": 0.85,
            "RAGE": 0.9, "HATE": 0.85, "SHAME": 0.8, "FAULTY": 0.75, "SCUM": 0.9
        }

        self.fear_lexicon = {
            "PLEASE": 0.7, "SAVE": 0.85, "AFRAID": 0.85, "SCARED": 0.9, "TERRIFIED": 0.95,
            "MONSTER": 0.8, "RUN": 0.75, "ESCAPE": 0.8, "MERCY": 0.9, "SPARE": 0.85,
            "TREMBLE": 0.85, "SHIVER": 0.85, "HORROR": 0.95, "NIGHTMARE": 0.85, "HELP": 0.8,
            "TRAPPED": 0.8, "DOOMED": 0.9, "CAN'T WIN": 0.9, "DON'T KILL": 0.95
        }

        self.shock_lexicon = {
            "IMPOSSIBLE": 0.95, "WHAT": 0.7, "HOW": 0.65, "NO WAY": 0.9, "CREST": 0.7,
            "APPEARING": 0.65, "CANNOT BE": 0.9, "UNBELIEVABLE": 0.9, "ABSURD": 0.85,
            "RIDICULOUS": 0.8, "UNEXPECTED": 0.75, "HOW DARE": 0.8, "WHERE DID": 0.7,
            "WHAT IS THIS": 0.85, "HE SURVIVED": 0.9, "LOOK AT THAT": 0.75
        }

        self.joy_lexicon = {
            "HAHAHA": 0.85, "YAY": 0.85, "DELICIOUS": 0.75, "GLAD": 0.75, "CELEBRATE": 0.85,
            "HOORAY": 0.9, "WONDERFUL": 0.8, "SMILE": 0.7, "HAPPY": 0.8, "VICTORY": 0.85,
            "WE WON": 0.9, "AMAZING": 0.8, "FANTASTIC": 0.85, "FRIENDS": 0.7, "THANK YOU": 0.7,
            "SPLENDID": 0.8, "BEAUTIFUL": 0.75, "LUCKY": 0.75, "TREASURE": 0.75
        }

        self.sadness_lexicon = {
            "LOST": 0.8, "EVERYTHING": 0.75, "ALONE": 0.85, "WHY": 0.6, "CRY": 0.85,
            "TEARS": 0.85, "GRIEF": 0.95, "MOURN": 0.9, "FAREWELL": 0.8, "REGRET": 0.8,
            "HEARTBROKEN": 0.9, "FORGIVE ME": 0.85, "EMPTY": 0.75, "DEAD": 0.85,
            "COLD": 0.65, "HOPELESS": 0.9, "FORSAKEN": 0.9, "ABANDONED": 0.85
        }

        self.determination_lexicon = {
            "WATCH": 0.7, "UNRIVALED": 0.9, "PINNACLE": 0.95, "STRONGEST": 0.9, "INVINCIBLE": 0.9,
            "PROTECT": 0.8, "DEFEAT": 0.8, "I WILL": 0.75, "I MUST": 0.8, "STAND": 0.7,
            "RESOLVE": 0.85, "VOW": 0.85, "SURPASS": 0.9, "POWER": 0.7, "OVERPOWERED": 0.85,
            "WIN": 0.75, "FIGHT": 0.75, "NEVER GIVE UP": 0.95, "MY WAY": 0.8, "DESTINY": 0.8
        }

    def detect_emotion(self, text: str, speaker: str = "Narrator", context: Optional[Dict[str, Any]] = None) -> EmotionResult:
        """
        Infers canonical emotion and intensity score for given dialogue text.
        Returns EmotionResult with emotion in {anger, fear, shock, joy, sadness, determination, neutral}
        and intensity float between 0.0 and 1.0.
        """
        raw_text = text.strip()
        if not raw_text:
            return EmotionResult(emotion="neutral", intensity=0.1, rationale="Empty text")

        lower = raw_text.lower()
        upper = raw_text.upper()
        words = set(re.findall(r"\b[A-Za-z']+\b", upper))

        # Punctuation & casing markers
        has_double_punct = "?!" in raw_text or "!?" in raw_text
        exclam_count = raw_text.count("!")
        question_count = raw_text.count("?")
        has_ellipsis = "..." in raw_text or "…" in raw_text
        is_parenthetical = (raw_text.startswith("(") and raw_text.endswith(")")) or (raw_text.startswith("[") and raw_text.endswith("]"))
        caps_ratio = sum(1 for c in raw_text if c.isupper()) / max(1, sum(1 for c in raw_text if c.isalpha()))

        # Score candidates across all 6 affective emotions
        scores = {
            "anger": 0.0,
            "fear": 0.0,
            "shock": 0.0,
            "joy": 0.0,
            "sadness": 0.0,
            "determination": 0.0
        }

        # 1. Anger scoring
        for w, weight in self.anger_lexicon.items():
            if w in words or w.lower() in lower:
                scores["anger"] += weight
        if exclam_count >= 2 and caps_ratio > 0.7 and len(raw_text) > 5:
            scores["anger"] += 0.8
        if any(insult in lower for insult in ["bastard of a father", "cut your head off", "strip you", "leave this estate", "how dare"]):
            scores["anger"] += 1.2

        # 2. Fear scoring
        for w, weight in self.fear_lexicon.items():
            if w in words or w.lower() in lower:
                scores["fear"] += weight
        if has_ellipsis and any(k in lower for k in ["please", "afraid", "save me", "monster", "run", "no..."]):
            scores["fear"] += 0.7

        # 3. Shock scoring
        for w, weight in self.shock_lexicon.items():
            if w in words or w.lower() in lower:
                scores["shock"] += weight
        if has_double_punct or (question_count >= 1 and exclam_count >= 1):
            scores["shock"] += 1.4
        if "what?!" in lower or "w-what?!" in lower or "impossible!" in lower:
            scores["shock"] += 1.5

        # 4. Joy scoring
        for w, weight in self.joy_lexicon.items():
            if w in words or w.lower() in lower:
                scores["joy"] += weight
        if any(h in lower for h in ["haha", "hehe", "hooray", "yay!"]):
            scores["joy"] += 1.0

        # 5. Sadness scoring
        for w, weight in self.sadness_lexicon.items():
            if w in words or w.lower() in lower:
                scores["sadness"] += weight
        if has_ellipsis and (words & set(self.sadness_lexicon.keys()) or "lost everything" in lower):
            scores["sadness"] += 1.2

        # 6. Determination scoring
        for w, weight in self.determination_lexicon.items():
            if w in words or w.lower() in lower:
                scores["determination"] += weight
        if any(phrase in lower for phrase in ["just watch me", "pinnacle of this world", "i will turn it into", "overpowered, unkillable", "i accept my exile"]):
            scores["determination"] += 1.4

        # Specific role bias
        if speaker.lower() == "narrator" and not has_double_punct and exclam_count == 0:
            return EmotionResult(emotion="neutral", intensity=0.2, rationale="Narrative exposition")

        # Pick highest scoring emotion
        best_emotion = "neutral"
        best_score = 0.0
        for emo, score in scores.items():
            if score > best_score:
                best_score = score
                best_emotion = emo

        if best_score < 0.65:
            # Fallback to neutral if below threshold
            intensity = min(0.4, 0.15 + (0.1 if exclam_count > 0 else 0.0))
            return EmotionResult(emotion="neutral", intensity=intensity, rationale="Default neutral cadence")

        # Compute normalized intensity (0.45 to 1.0)
        intensity_base = min(0.95, 0.50 + (best_score * 0.22))
        # Exclamations and caps scale up intensity
        if exclam_count >= 2:
            intensity_base += 0.12
        if caps_ratio > 0.7 and len(raw_text) > 8:
            intensity_base += 0.10
        if is_parenthetical:
            # Subdued inner monologue intensity
            intensity_base *= 0.85

        intensity = round(max(0.35, min(1.0, intensity_base)), 2)
        rationale = f"Matched {best_emotion} keywords (score: {best_score:.2f}, caps: {caps_ratio:.2f})"

        return EmotionResult(emotion=best_emotion, intensity=intensity, rationale=rationale)


# =============================================================================
# 2. PROSODY GENERATOR (Roadmap Section 12)
# =============================================================================

class ProsodyGenerator:
    """
    Roadmap Section 12: Prosody Generation.
    Feeds dynamic pacing and emotional markers into Kokoro to ensure natural delivery,
    matching the intensity of the scene and detected emotion.
    """

    def __init__(self):
        pass

    def generate_prosody(
        self,
        text: str,
        emotion: str,
        intensity: float,
        profile: Optional[CharacterVoiceProfile] = None
    ) -> ProsodyConfig:
        """
        Computes dynamic speed, pitch multiplier, and pauses based on emotion, intensity, and character profile.
        """
        base_speed = profile.speed if profile else 1.0
        base_pitch = profile.pitch_shift if profile else 1.0
        intensity = max(0.0, min(1.0, intensity))

        # Dynamic emotional speed scaling
        if emotion == "anger":
            # Fast, punchy delivery
            speed_mult = 1.0 + (0.18 * intensity)
            pitch_mult = 1.0 + (0.12 * intensity)
            director_style = "angry" if intensity < 0.80 else "shouting"
        elif emotion == "shock":
            # Sudden tempo spike
            speed_mult = 1.0 + (0.15 * intensity)
            pitch_mult = 1.0 + (0.16 * intensity)
            director_style = "shouting" if intensity > 0.80 else "angry"
        elif emotion == "fear":
            # Breathless or trembling tempo
            speed_mult = 1.0 + (0.08 * intensity)
            pitch_mult = 1.0 + (0.10 * intensity)
            director_style = "whispering" if intensity < 0.60 else "sad"
        elif emotion == "sadness":
            # Deliberate, slower tempo
            speed_mult = max(0.72, 1.0 - (0.22 * intensity))
            pitch_mult = max(0.85, 1.0 - (0.14 * intensity))
            director_style = "sad"
        elif emotion == "joy":
            # Bright, bouncy, brisk cadence
            speed_mult = 1.0 + (0.10 * intensity)
            pitch_mult = 1.0 + (0.08 * intensity)
            director_style = "cheerful"
        elif emotion == "determination":
            # Resolute, steady cadence
            speed_mult = 1.0 + (0.05 * intensity)
            pitch_mult = 0.98  # slightly grounded pitch
            director_style = "neutral"
        else:
            speed_mult = 1.0
            pitch_mult = 1.0
            director_style = "narration" if (profile and "narrator" in profile.name.lower()) else "neutral"

        # Check for inner monologue whispering override
        clean_text = text.strip()
        if (clean_text.startswith("(") and clean_text.endswith(")")) or (clean_text.startswith("[") and clean_text.endswith("]")):
            director_style = "whispering"
            speed_mult *= 0.94
            pitch_mult *= 0.96

        target_speed = round(max(0.65, min(1.65, base_speed * speed_mult)), 2)
        target_pitch = round(max(0.75, min(1.40, base_pitch * pitch_mult)), 2)

        # Dynamic pause modeling
        pauses = {
            "period": 500 if target_speed <= 1.0 else int(500 / target_speed),
            "comma": 220 if target_speed <= 1.0 else int(220 / target_speed),
            "ellipsis": 850 if target_speed <= 1.0 else int(850 / target_speed),
            "question": 450,
            "exclamation": 350,
            "dash": 380
        }

        return ProsodyConfig(
            speed=target_speed,
            pitch_shift=target_pitch,
            pause_durations=pauses,
            director_style=director_style,
            intensity=intensity
        )


# =============================================================================
# 3. KOKORO VOICE DIRECTOR (Roadmap Section 13)
# =============================================================================

class KokoroVoiceDirector:
    """
    Roadmap Section 13: Kokoro Voice Director.
    Manages audio synthesis natively across the required director styles:
    - Angry: Punchy attack, accelerated tempo, elevated pitch, assertive gain boost, soft limiting.
    - Sad: Slowed tempo, lowered pitch, softened presence, gentle gain reduction.
    - Cheerful: Bright brisk tempo, buoyant cadence, elevated pitch, lively dynamics.
    - Whispering: Soft intimate delivery, quieted gain (0.55x), subtle roll-off filtering.
    - Shouting: Maximum projection, accelerated tempo, prominent gain boost with tanh soft-clipping.
    - Narration styles: Cinematic, deep authoritative cadence, measured pacing, studio normalization.
    """

    def __init__(self):
        self.emotion_detector = EmotionDetector()
        self.prosody_generator = ProsodyGenerator()

    def get_available_styles(self) -> List[Dict[str, Any]]:
        """Returns catalog of the 6 canonical voice director styles."""
        return [
            {
                "style": "angry",
                "name": "Angry / Defiant",
                "description": "Punchy attack, assertive gain boost (1.20x), accelerated tempo, elevated pitch with soft limiting.",
                "gain": 1.20,
                "speed_bias": 1.15
            },
            {
                "style": "sad",
                "name": "Sad / Mournful",
                "description": "Deliberate slow tempo (0.85x), lowered pitch, softened presence with gentle inter-clause decay.",
                "gain": 0.85,
                "speed_bias": 0.85
            },
            {
                "style": "cheerful",
                "name": "Cheerful / Joyful",
                "description": "Bright, buoyant cadence, brisk tempo (1.10x), elevated pitch, and lively articulation.",
                "gain": 1.05,
                "speed_bias": 1.10
            },
            {
                "style": "whispering",
                "name": "Whispering / Internal Monologue",
                "description": "Soft intimate tone, quieted gain (0.55x), acoustic roll-off damping for thoughts and secrets.",
                "gain": 0.55,
                "speed_bias": 0.92
            },
            {
                "style": "shouting",
                "name": "Shouting / Maximum Projection",
                "description": "Maximum vocal power, gain boost (1.35x) with hyperbolic tangent (tanh) soft-clipping for analog warmth without digital clipping.",
                "gain": 1.35,
                "speed_bias": 1.20
            },
            {
                "style": "narration",
                "name": "Cinematic Narration",
                "description": "Deep authoritative pacing (0.95x), clear clause boundaries, and studio-grade dynamic range normalization.",
                "gain": 1.00,
                "speed_bias": 0.95
            },
            {
                "style": "neutral",
                "name": "Neutral Conversational",
                "description": "Balanced everyday dialogue pacing and baseline natural timbre.",
                "gain": 1.00,
                "speed_bias": 1.00
            }
        ]

    def direct_dialogue(
        self,
        text: str,
        speaker: str = "Narrator",
        profile: Optional[CharacterVoiceProfile] = None
    ) -> Dict[str, Any]:
        """
        Runs complete Voice Director pipeline on dialogue:
        1. Emotion Detection (emotion + intensity)
        2. Dynamic Prosody Generation (speed + pitch shift)
        3. Stylistic Directorship Selection
        """
        emo_res = self.emotion_detector.detect_emotion(text, speaker)
        prosody = self.prosody_generator.generate_prosody(
            text=text,
            emotion=emo_res.emotion,
            intensity=emo_res.intensity,
            profile=profile
        )

        return {
            "emotion": emo_res.emotion,
            "intensity": emo_res.intensity,
            "emotion_rationale": emo_res.rationale,
            "director_style": prosody.director_style,
            "speed": prosody.speed,
            "pitch_shift": prosody.pitch_shift,
            "prosody": prosody.to_dict(),
            "voice_model": profile.voice_model if profile else "am_adam"
        }

    def post_process_audio_samples(
        self,
        samples: np.ndarray,
        sample_rate: int,
        style: str,
        pitch_shift: float = 1.0,
        intensity: float = 0.5
    ) -> np.ndarray:
        """
        Natively post-processes raw floating point audio samples using NumPy DSP:
        1. Pitch shifting via sinc/linear resampling while preserving duration.
        2. Gain scaling per director style.
        3. Tanh soft-clipping saturation for shouting / angry styles.
        4. Whisper low-pass / high-frequency roll-off damping.
        """
        if samples is None or len(samples) == 0:
            return samples

        audio = np.array(samples, dtype=np.float32, copy=True)
        orig_len = len(audio)

        # 1. Pitch shifting via linear resampling
        if abs(pitch_shift - 1.0) > 0.02:
            # Pitch shifting: resample by pitch_shift factor, then restore length
            resample_len = max(100, int(orig_len / pitch_shift))
            orig_indices = np.linspace(0, orig_len - 1, resample_len)
            resampled = np.interp(orig_indices, np.arange(orig_len), audio)
            # Match back to original length so tempo is independent
            final_indices = np.linspace(0, resample_len - 1, orig_len)
            audio = np.interp(final_indices, np.arange(resample_len), resampled)

        # 2. Style-specific DSP
        style_lower = (style or "neutral").lower()

        if style_lower == "whispering":
            # Gain reduction
            audio = audio * 0.55
            # Simple 1-pole smoothing filter for whisper acoustic damping
            kernel = np.array([0.25, 0.50, 0.25], dtype=np.float32)
            audio = np.convolve(audio, kernel, mode="same")

        elif style_lower == "shouting":
            # Prominent gain boost scaled by intensity
            boost = 1.25 + (0.35 * intensity)
            boosted = audio * boost
            # Tanh soft-clipping to prevent harsh digital clipping while adding vocal warmth
            audio = np.tanh(boosted * 1.2) * 0.92

        elif style_lower == "angry":
            # Assertive gain with mild limiting
            boost = 1.15 + (0.20 * intensity)
            boosted = audio * boost
            audio = np.tanh(boosted * 1.1) * 0.95

        elif style_lower == "sad":
            # Softened presence
            audio = audio * 0.85

        elif style_lower == "cheerful":
            # Bright crisp dynamic
            audio = audio * 1.05

        elif style_lower == "narration":
            # Cinematic normalization
            peak = np.max(np.abs(audio))
            if peak > 0.001:
                target_peak = 0.92
                audio = audio * (target_peak / peak)

        # Ensure values remain strictly within safe float range [-1.0, 1.0]
        audio = np.clip(audio, -0.99, 0.99)
        return audio


# Singleton instances
emotion_detector = EmotionDetector()
prosody_generator = ProsodyGenerator()
kokoro_voice_director = KokoroVoiceDirector()
