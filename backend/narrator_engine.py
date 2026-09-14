"""
AI Narrator Mode Engine for Motion Manga AI
Transforms static manga dialogue into rich, cinematic third-person prose
(e.g., Edvan: "Leave immediately." -> "Lord Edvan's voice echoed through the hall. 'Leave immediately.'").
Provides dynamic contextual narrative framing and dual-voice audiobook synthesis.
"""

import os
import re
import json
import time
import hashlib
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, List, Optional, Tuple

import soundfile as sf
import numpy as np

from backend.config import DATA_DIR, AUDIO_DIR, SETTINGS_FILE

# Canonical scene soundscape and narrative categories
VALID_NARRATOR_MODES = ["off", "subtitles_only", "full_audio"]


@dataclass
class NarratorExpansion:
    original_text: str
    speaker: str
    scene: str = "slice_of_life"
    emotion: str = "neutral"
    intensity: float = 0.5
    narrative_framing: str = ""
    full_prose: str = ""
    narrator_lead_text: str = ""
    dialogue_text: str = ""
    mode: str = "subtitles_only"
    confidence: float = 0.90

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Scene- and emotion-specific cinematic framing templates
SCENE_EMOTION_TEMPLATES: Dict[Tuple[str, str], List[str]] = {
    # Royal Hall
    ("royal_hall", "anger"): [
        "{speaker}'s voice echoed coldly through the gilded hall.",
        "Standing with rigid authority atop the dais, {speaker} glared down with icy fury:",
        "The grand chamber fell dead silent as {speaker}'s anger shattered the stillness:",
    ],
    ("royal_hall", "determination"): [
        "Before the assembled court, {speaker} stood firm and declared with unyielding conviction:",
        "Echoing across the marble pillars, {speaker} delivered their solemn vow:",
    ],
    ("royal_hall", "neutral"): [
        "{speaker}'s formal decree resonated through the audience chamber.",
        "Addressing the high lords with practiced composure, {speaker} spoke:",
    ],
    ("royal_hall", "sadness"): [
        "A heavy silence fell over the throne room as {speaker} confessed softly:",
        "Looking down at the marble floor, {speaker}'s voice cracked with sorrow:",
    ],
    ("royal_hall", "joy"): [
        "A triumphant smile graced {speaker}'s face as they addressed the cheering court:",
        "The gilded hall seemed to brighten as {speaker} announced warmly:",
    ],

    # Church
    ("church", "solemn"): [
        "Under the cathedral's vaulted arches, {speaker} whispered with solemn reverence:",
        "Before the sacred altar bathed in stained-glass light, {speaker} offered their prayer:",
    ],
    ("church", "fear"): [
        "Under the imposing shadow of the altar, {speaker} trembled as they stammered:",
        "Kneeling on the cold stone nave, {speaker}'s voice quavered in terror:",
    ],
    ("church", "joy"): [
        "Basking in the warm celestial glow of the chapel, {speaker} proclaimed with joyous praise:",
        "A radiant smile crossed {speaker}'s face as the divine bells chimed:",
    ],
    ("church", "sadness"): [
        "Kneeling before the altar, tears streaming down their face, {speaker} whispered:",
        "The echoes of the cathedral felt utterly hollow as {speaker} mourned:",
    ],

    # Battle
    ("battle", "anger"): [
        "Over the deafening roar of clashing steel, {speaker} roared in raw fury:",
        "Cutting through the smoke and swirling embers, {speaker} snarled:",
        "With blade gripped tight and eyes ablaze, {speaker} bellowed across the battlefield:",
    ],
    ("battle", "determination"): [
        "Amidst the chaos of war, {speaker} braced their stance and shouted with iron resolve:",
        "Raising their weapon against the onslaught, {speaker} commanded fiercely:",
    ],
    ("battle", "shock"): [
        "The shockwave blasted across the crater as {speaker} gasped in stunned disbelief:",
        "Stumbling through the dust, eyes wide with horror, {speaker} coughed out:",
    ],
    ("battle", "sadness"): [
        "Falling to their knees amidst the devastation, {speaker} cried out in despair:",
        "Clutching their fallen comrade, {speaker}'s voice broke over the sounds of war:",
    ],
    ("battle", "joy"): [
        "Thrusting their weapon into the air in victory, {speaker} cheered:",
        "The tide of battle turning, {speaker} laughed in adrenaline-fueled triumph:",
    ],

    # Forest
    ("forest", "fear"): [
        "Peering into the encroaching gloom of the ancient woods, {speaker} whispered anxiously:",
        "The rustling canopy fell dead silent as {speaker} recoiled in panic:",
    ],
    ("forest", "shock"): [
        "A sudden snap in the underbrush caught {speaker} off-guard, gasping in alarm:",
        "Frozen along the overgrown path, {speaker} blurted out in surprise:",
    ],
    ("forest", "peaceful"): [
        "Beneath the dappled sunlight filtering through the canopy, {speaker} remarked softly:",
        "Enjoying the gentle woodland breeze, {speaker} commented pleasantly:",
    ],
    ("forest", "sadness"): [
        "The vibrant woods seemed suddenly cold and gray as {speaker} wept quietly:",
        "Leaning against an ancient oak, {speaker} sighed with heavy regret:",
    ],
    ("forest", "joy"): [
        "Skipping lightly along the mossy path, {speaker} laughed brightly:",
        "The forest seemed to come alive around them as {speaker} exclaimed:",
    ],

    # Dungeon
    ("dungeon", "fear"): [
        "In the damp subterranean gloom, {speaker}'s trembling voice echoed off the mossy stone:",
        "Pressing back against the cold cavern wall, {speaker} pleaded in hushed dread:",
    ],
    ("dungeon", "determination"): [
        "Holding the torch aloft into the cavernous depths, {speaker} pressed forward and declared:",
        "Their footsteps echoing through the dark labyrinth, {speaker} commanded firmly:",
    ],
    ("dungeon", "neutral"): [
        "Inspecting the ancient runes etched into the dungeon stones, {speaker} observed:",
        "The cavern dripped with water as {speaker} surveyed the passage ahead:",
    ],

    # Slice of Life
    ("slice_of_life", "joy"): [
        "With a bright and cheerful smile, {speaker} laughed warmly:",
        "Chuckling softly as they sat together, {speaker} chimed in:",
        "Beaming with uncontainable excitement, {speaker} exclaimed:",
    ],
    ("slice_of_life", "sadness"): [
        "Looking down with a quiet sigh, {speaker} murmured wistfully:",
        "A gentle shadow of melancholy crossed {speaker}'s expression as they spoke:",
    ],
    ("slice_of_life", "neutral"): [
        "Leaning back comfortably, {speaker} noted in a relaxed tone:",
        "Taking a thoughtful sip, {speaker} shared casually:",
    ]
}

# Emotion fallback templates
EMOTION_FALLBACK_TEMPLATES: Dict[str, List[str]] = {
    "anger": [
        "{speaker}'s eyes flashed with anger as they snapped:",
        "{speaker} grit their teeth and demanded coldly:",
    ],
    "fear": [
        "{speaker}'s throat tightened, their voice trembling:",
        "{speaker} shrank back with anxious hesitation:",
    ],
    "shock": [
        "{speaker} froze in sheer disbelief, blurted out:",
        "Eyes wide with sudden astonishment, {speaker} gasped:",
    ],
    "joy": [
        "{speaker} beamed with joy and exclaimed:",
        "With a broad grin, {speaker} said cheerfully:",
    ],
    "sadness": [
        "{speaker} looked away, voice heavy with quiet sorrow:",
        "Fighting back tears, {speaker} whispered mournfully:",
    ],
    "determination": [
        "{speaker} clenched their fists with iron resolve and spoke:",
        "Standing tall with unshakable conviction, {speaker} announced:",
    ],
    "neutral": [
        "{speaker} paused thoughtfully before speaking:",
        "{speaker} spoke with measured calm:",
    ]
}


class NarratorEngine:
    """
    AI Narrator engine providing dynamic narrative expansion and
    dual-voice audiobook synthesis.
    """

    def __init__(self):
        self.mode: str = "subtitles_only"
        self._load_settings()

    def _load_settings(self):
        """Loads narrator mode preferences from settings.json."""
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    saved_mode = data.get("narrator_mode")
                    if saved_mode in VALID_NARRATOR_MODES:
                        self.mode = saved_mode
            except Exception:
                pass

    def get_settings(self) -> Dict[str, Any]:
        """Returns active narrator engine settings."""
        return {
            "mode": self.mode,
            "available_modes": VALID_NARRATOR_MODES,
            "description": {
                "off": "Original manga speech bubbles only (no narrative enrichment).",
                "subtitles_only": "Cinema Subtitle HUD renders rich cinematic prose while character speaks.",
                "full_audio": "Audiobook mode: Narrator introduces scene framing followed by character voice."
            }
        }

    def set_mode(self, mode: str) -> str:
        """Sets narrator mode and persists in settings.json."""
        if mode in VALID_NARRATOR_MODES:
            self.mode = mode
            try:
                current = {}
                if SETTINGS_FILE.exists():
                    with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                        current = json.load(f)
                current["narrator_mode"] = mode
                with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                    json.dump(current, f, indent=2)
            except Exception as e:
                print(f"[NarratorEngine] Error persisting mode: {e}", flush=True)
        return self.mode

    def expand_dialogue(
        self,
        dialogue: str,
        speaker: str = "Unknown",
        scene: str = "slice_of_life",
        emotion: str = "neutral",
        intensity: float = 0.5
    ) -> NarratorExpansion:
        """
        Transforms a dialogue line into cinematic third-person narrative prose.
        """
        clean_speaker = speaker.strip() if speaker else "The speaker"
        clean_text = dialogue.strip()
        clean_scene = scene.lower().strip() if scene else "slice_of_life"
        clean_emotion = emotion.lower().strip() if emotion else "neutral"

        # Check if already in narration form or speaker is Narrator
        if clean_speaker.lower() == "narrator":
            return NarratorExpansion(
                original_text=clean_text,
                speaker=clean_speaker,
                scene=clean_scene,
                emotion=clean_emotion,
                intensity=float(intensity),
                narrative_framing="",
                full_prose=clean_text,
                narrator_lead_text=clean_text,
                dialogue_text="",
                mode=self.mode,
                confidence=0.98
            )

        # Select contextual template based on (scene, emotion)
        template_candidates = SCENE_EMOTION_TEMPLATES.get((clean_scene, clean_emotion))
        if not template_candidates:
            # Try emotion fallback
            template_candidates = EMOTION_FALLBACK_TEMPLATES.get(clean_emotion, EMOTION_FALLBACK_TEMPLATES["neutral"])

        # Deterministic template picker based on text hash for consistency
        idx = int(hashlib.md5(f"{clean_speaker}_{clean_text}".encode("utf-8")).hexdigest(), 16) % len(template_candidates)
        chosen_template = template_candidates[idx]
        framing = chosen_template.format(speaker=clean_speaker)

        # Construct full prose and lead
        # Format: Framing. "Dialogue." or Framing: "Dialogue."
        if framing.endswith(":"):
            full_prose = f'{framing} "{clean_text}"'
            lead_text = framing.rstrip(":") + "."
        elif framing.endswith("."):
            full_prose = f'{framing} "{clean_text}"'
            lead_text = framing
        else:
            full_prose = f'{framing}: "{clean_text}"'
            lead_text = f"{framing}."

        return NarratorExpansion(
            original_text=clean_text,
            speaker=clean_speaker,
            scene=clean_scene,
            emotion=clean_emotion,
            intensity=float(intensity),
            narrative_framing=framing,
            full_prose=full_prose,
            narrator_lead_text=lead_text,
            dialogue_text=clean_text,
            mode=self.mode,
            confidence=0.92
        )

    def synthesize_full_narration(
        self,
        expansion: NarratorExpansion,
        character_voice: str = "am_adam",
        narrator_voice: str = "am_michael",
        output_dir: Optional[Path] = None
    ) -> Tuple[Optional[Path], Dict[str, Any]]:
        """
        Synthesizes dual-voice audio for full narrator mode:
        1. Narrator speaks the lead framing prose.
        2. 250ms subtle pause.
        3. Character speaks the original dialogue line.
        Combines waveforms and saves to disk.
        """
        from backend.kokoro_engine import kokoro_engine
        from backend.voice_director import VOICE_MODEL_ALIASES

        resolved_char = VOICE_MODEL_ALIASES.get(character_voice, character_voice)
        resolved_narr = VOICE_MODEL_ALIASES.get(narrator_voice, narrator_voice)

        target_dir = Path(output_dir) if output_dir else AUDIO_DIR
        target_dir.mkdir(parents=True, exist_ok=True)

        hash_key = hashlib.md5(
            f"narr_full|{resolved_narr}|{expansion.narrator_lead_text}|{resolved_char}|{expansion.dialogue_text}".encode("utf-8")
        ).hexdigest()
        output_wav = target_dir / f"narrated_{hash_key}.wav"

        if output_wav.exists() and output_wav.stat().st_size > 1000:
            return output_wav, {"cached": True, "path": str(output_wav)}

        try:
            # 1. Synthesize narrator lead
            narr_wav = kokoro_engine.synthesize(
                text=expansion.narrator_lead_text,
                voice_id=resolved_narr,
                speed=0.98,
                director_style="narration",
                output_dir=target_dir
            )

            # 2. Synthesize character dialogue
            char_wav = kokoro_engine.synthesize(
                text=expansion.dialogue_text,
                voice_id=resolved_char,
                speed=1.0,
                director_style=expansion.emotion if expansion.emotion in ["angry", "sad", "cheerful", "whispering", "shouting"] else "neutral",
                intensity=expansion.intensity,
                output_dir=target_dir
            )

            if narr_wav and char_wav and narr_wav.exists() and char_wav.exists():
                # Read both audio files
                data_narr, sr_narr = sf.read(str(narr_wav))
                data_char, sr_char = sf.read(str(char_wav))

                # Normalize sampling rate if needed
                if sr_narr != sr_char:
                    target_sr = max(sr_narr, sr_char)
                    # Resample if needed or take sr_narr
                target_sr = sr_narr

                # Create 220ms pause of silence
                pause_samples = int(target_sr * 0.22)
                silence = np.zeros((pause_samples,) if data_narr.ndim == 1 else (pause_samples, data_narr.shape[1]), dtype=data_narr.dtype)

                # Concatenate: Narrator + Silence + Character
                combined = np.concatenate([data_narr, silence, data_char])
                sf.write(str(output_wav), combined, target_sr)

                return output_wav, {
                    "cached": False,
                    "sample_rate": target_sr,
                    "duration_seconds": round(len(combined) / target_sr, 2),
                    "path": str(output_wav)
                }
            elif char_wav and char_wav.exists():
                # Fallback to character alone
                return char_wav, {"cached": False, "fallback_to_character": True}
        except Exception as e:
            print(f"[NarratorEngine] Full narration audio synthesis error: {e}", flush=True)

        return None, {"error": "Failed to synthesize combined narration audio"}


# Global singleton
narrator_engine = NarratorEngine()
