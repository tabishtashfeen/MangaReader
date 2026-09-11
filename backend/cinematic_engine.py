"""
Motion Manga AI - Cinematic Intelligence Engine (Phase 4 V2 Architecture)

Implements:
1. Scene Classification (Roadmap Section 14):
   - 6 canonical scene settings: battle, forest, dungeon, church, royal_hall, slice_of_life.
   - Lexical scoring, confidence metrics, and temporal hysteresis across dialogue turns.
2. Director AI (Roadmap Section 15):
   - Directs camera strategies (fast_zoom, slow_pan, dramatic_dolly, whip_pan, establishing).
   - Generates screen shake, audio mood cues, VFX triggers, and cinematic pacing.
3. Dynamic Focus System (Roadmap Section 16):
   - Computes safe bounding enclosures, rack-focus cutout geometry, and camera settle timing.
4. Voice-Synchronized Camera Protocol (Roadmap Section 17):
   - Choreographed pipeline: Move Camera -> Dynamic Settle -> Speak.
"""

import math
import re
from dataclasses import dataclass, asdict
from typing import Dict, Any, List, Optional, Tuple

# ============================================================================
# 1. Canonical Scene Types & Lexicons (Section 14)
# ============================================================================

CANONICAL_SCENES = [
    "battle",
    "forest",
    "dungeon",
    "church",
    "royal_hall",
    "slice_of_life"
]

SCENE_LEXICONS = {
    "battle": [
        "sword", "blade", "slash", "strike", "clash", "attack", "kill", "blood",
        "war", "battle", "fight", "explosion", "hit", "impact", "defense", "armor",
        "shield", "defeat", "die", "warrior", "knight", "weapon", "duel", "combat",
        "wound", "roar", "crush", "smash", "heavy knight", "skill", "burst", "charge",
        "bastard", "die!", "destroy", "pierce", "thrust", "counter"
    ],
    "forest": [
        "tree", "trees", "leaves", "branch", "forest", "woods", "jungle", "grass",
        "wind", "path", "trail", "bird", "birds", "river", "mountain", "wilderness",
        "nature", "clearing", "outdoor", "bushes", "creek", "sunlight", "canopy"
    ],
    "dungeon": [
        "dungeon", "cave", "cavern", "underground", "dark", "darkness", "torch",
        "stone", "subterranean", "ruins", "depths", "vault", "labyrinth", "crypt",
        "skeleton", "slime", "shadow", "descent", "trap", "creature", "floor",
        "corridor", "damp", "echo", "golem"
    ],
    "church": [
        "church", "chapel", "cathedral", "altar", "priest", "nun", "goddess", "god",
        "gods", "blessing", "ceremony", "divine", "holy", "prayer", "pray", "hymn",
        "sacred", "miracle", "worship", "sanctuary", "faith", "reverence", "temple",
        "monastery", "cleric", "saint"
    ],
    "royal_hall": [
        "royal", "palace", "castle", "throne", "hall", "king", "queen", "lord",
        "noble", "nobility", "prince", "princess", "court", "kingdom", "majesty",
        "banquet", "estate", "ballroom", "empire", "decree", "banished", "exile",
        "disgrace", "father", "heir", "crown", "chamber", "lineage", "family"
    ],
    "slice_of_life": [
        "town", "village", "school", "academy", "market", "shop", "street", "home",
        "house", "room", "bed", "morning", "breakfast", "meal", "food", "dinner",
        "tea", "coffee", "cook", "cooking", "laughing", "smile", "friend", "friends",
        "casual", "daily", "peace", "quiet", "tavern", "inn", "relax", "sleep",
        "stroll", "shopping", "chuckle"
    ]
}

# ============================================================================
# 2. Data Models
# ============================================================================

@dataclass
class DirectorCut:
    scene: str
    scene_confidence: float
    camera_style: str            # fast_zoom, slow_pan, dramatic_dolly, whip_pan, establishing
    zoom_scale: float            # 1.15 to 1.85
    shake: bool
    shake_intensity: float       # 0.0 to 10.0
    shake_duration_ms: int       # 200 to 500
    music_mood: str              # combat, sacred, mysterious, calm, tense, melancholy
    vfx_mode: str                # speedlines, divine, particles, vignette, heartbeat, shield, none
    settle_time_ms: int          # 180 to 450 ms (Voice-Synchronized Camera Settle)
    post_speech_hold_ms: int     # 200 to 450 ms
    focus_mode: str              # standard, macro, wide, rack_blur
    rationale: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

# ============================================================================
# 3. Scene Classifier (Roadmap Section 14)
# ============================================================================

class SceneClassifier:
    """
    Classifies comic dialogue and page context into 6 canonical scenes
    with confidence scores and temporal smoothing across dialogue turns.
    """

    def __init__(self):
        self.recent_scenes: List[str] = []
        self.history_window: int = 5

    def classify_dialogue(
        self,
        text: str,
        visual_hints: Optional[Dict[str, Any]] = None,
        current_scene: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Classifies scene from dialogue text and visual cues.
        Returns: { "scene": str, "confidence": float, "keywords": List[str], "rationale": str }
        """
        lower = (text or "").lower()
        scores: Dict[str, float] = {s: 0.0 for s in CANONICAL_SCENES}
        matched_keywords: Dict[str, List[str]] = {s: [] for s in CANONICAL_SCENES}

        # Lexical matching
        for scene, keywords in SCENE_LEXICONS.items():
            for kw in keywords:
                # Word boundary match
                pattern = r"\b" + re.escape(kw) + r"\b"
                matches = len(re.findall(pattern, lower))
                if matches > 0:
                    weight = 1.0 + (0.5 if len(kw) > 6 else 0.0)
                    scores[scene] += matches * weight
                    matched_keywords[scene].append(kw)

        # Visual hints integration if provided (e.g. SFX, panel layout)
        if visual_hints:
            if visual_hints.get("has_combat_sfx"):
                scores["battle"] += 2.5
                matched_keywords["battle"].append("combat_sfx")
            if visual_hints.get("has_speedlines"):
                scores["battle"] += 1.5
                matched_keywords["battle"].append("speedlines")
            if visual_hints.get("is_dark_background"):
                scores["dungeon"] += 1.5
                matched_keywords["dungeon"].append("dark_background")

        # Find best candidate
        sorted_scenes = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_scene, top_score = sorted_scenes[0]

        # Temporal Hysteresis: prevent rapid flip-flop on weak evidence
        if top_score < 1.0:
            if current_scene and current_scene in CANONICAL_SCENES:
                top_scene = current_scene
                confidence = 0.65
                rationale = f"Preserved active scene context '{current_scene}' due to low keyword density."
            elif self.recent_scenes:
                # Majority vote from history
                top_scene = max(set(self.recent_scenes), key=self.recent_scenes.count)
                confidence = 0.60
                rationale = f"Inherited recent scene context '{top_scene}' from preceding panels."
            else:
                top_scene = "royal_hall"  # Default fantasy premise setting
                confidence = 0.50
                rationale = "Default establishing setting for fantasy manga context."
        else:
            confidence = min(0.98, 0.65 + (top_score * 0.08))
            kws = ", ".join(matched_keywords[top_scene][:3])
            rationale = f"Identified '{top_scene}' based on matched keywords: [{kws}] (score: {top_score:.1f})."

        # Update history
        self.recent_scenes.append(top_scene)
        if len(self.recent_scenes) > self.history_window:
            self.recent_scenes.pop(0)

        return {
            "scene": top_scene,
            "confidence": round(confidence, 2),
            "keywords": matched_keywords.get(top_scene, []),
            "rationale": rationale
        }

    def reset_history(self):
        self.recent_scenes.clear()

scene_classifier = SceneClassifier()

# ============================================================================
# 4. Director AI (Roadmap Section 15)
# ============================================================================

class DirectorAI:
    """
    Transforms scene context, dialogue emotion, and bubble geometry into
    choreographed cinematographic cuts (camera styles, zoom scaling, screen shake,
    soundscape mood, and dynamic settle timing).
    """

    def direct_cut(
        self,
        scene: str,
        emotion: str,
        intensity: float = 0.5,
        text: str = "",
        speaker: str = "Narrator",
        panel_bbox: Optional[List[float]] = None,
        bubble_bbox: Optional[List[float]] = None,
        is_first_panel: bool = False,
        prev_speaker: Optional[str] = None
    ) -> DirectorCut:
        scene = scene if scene in CANONICAL_SCENES else "royal_hall"
        emotion = (emotion or "neutral").lower()
        intensity = max(0.0, min(1.0, float(intensity)))
        text_lower = (text or "").lower()

        is_action = ("!" in text) or ("what?!" in text_lower) or any(
            w in text_lower for w in ["impossible", "die!", "bastard", "exile", "strike", "slash", "boom"]
        )

        # -------------------------------------------------------------
        # 1. Camera Style Determination
        # -------------------------------------------------------------
        if is_first_panel:
            camera_style = "establishing"
            zoom_scale = 1.20
            focus_mode = "wide"
        elif (emotion in ["anger", "shock"] or is_action) and intensity >= 0.65:
            camera_style = "fast_zoom"
            zoom_scale = min(1.85, 1.45 + (intensity * 0.40))
            focus_mode = "macro"
        elif emotion in ["fear", "sadness"] or "whisper" in emotion or "..." in text:
            camera_style = "dramatic_dolly"
            zoom_scale = min(1.65, 1.30 + (intensity * 0.30))
            focus_mode = "rack_blur"
        elif prev_speaker and prev_speaker != speaker and speaker != "Narrator" and emotion in ["anger", "determination"]:
            camera_style = "whip_pan"
            zoom_scale = 1.45
            focus_mode = "standard"
        elif speaker == "Narrator" or emotion == "neutral":
            camera_style = "slow_pan"
            zoom_scale = 1.30
            focus_mode = "standard"
        else:
            camera_style = "slow_pan"
            zoom_scale = 1.35
            focus_mode = "standard"

        # -------------------------------------------------------------
        # 2. Screen Shake Calculation
        # -------------------------------------------------------------
        if (is_action or emotion in ["anger", "shock"]) and intensity >= 0.60:
            shake = True
            shake_intensity = round(min(10.0, 3.5 + (intensity * 6.5)), 1)
            shake_duration_ms = int(250 + (intensity * 250))
        else:
            shake = False
            shake_intensity = 0.0
            shake_duration_ms = 0

        # -------------------------------------------------------------
        # 3. Soundscape Mood Determination
        # -------------------------------------------------------------
        if scene == "battle":
            music_mood = "combat"
        elif scene == "church":
            music_mood = "sacred"
        elif scene == "dungeon":
            music_mood = "mysterious"
        elif scene == "forest":
            music_mood = "tense" if (is_action or emotion in ["fear", "anger"]) else "calm"
        elif scene == "royal_hall":
            music_mood = "melancholy" if emotion in ["sadness", "fear"] else ("tense" if emotion == "anger" else "sacred")
        elif scene == "slice_of_life":
            music_mood = "calm"
        else:
            music_mood = "calm"

        # -------------------------------------------------------------
        # 4. Visual Comic FX Trigger Mode
        # -------------------------------------------------------------
        if camera_style == "fast_zoom" or is_action:
            vfx_mode = "speedlines"
        elif scene == "church" or speaker == "Priest" or (scene != "royal_hall" and any(w in text_lower for w in ["altar", "holy light", "sacred prayer"])):
            vfx_mode = "divine"
        elif emotion in ["fear", "shock"] and intensity >= 0.70:
            vfx_mode = "heartbeat"
        elif scene == "dungeon":
            vfx_mode = "vignette"
        elif scene == "forest":
            vfx_mode = "particles"
        elif "shield" in text_lower or "heavy knight" in text_lower:
            vfx_mode = "shield"
        else:
            vfx_mode = "none"

        # -------------------------------------------------------------
        # 5. Dynamic Camera Settle Time (Voice-Synchronized Protocol)
        # -------------------------------------------------------------
        # Fast zooms snap into place quickly; whip pans and wide moves require longer to settle
        settle_map = {
            "fast_zoom": 220,
            "slow_pan": 250,
            "dramatic_dolly": 320,
            "whip_pan": 420,
            "establishing": 380
        }
        base_settle = settle_map.get(camera_style, 260)
        # Intense actions allow a slightly punchier settle
        settle_time_ms = int(base_settle * (0.90 if is_action else 1.0))

        # Post speech pause (breathing room before camera cuts to next panel)
        post_speech_hold_ms = 220 if is_action else 350

        rationale = (
            f"Scene '{scene}' paired with emotion '{emotion}' (intensity {intensity:.2f}) "
            f"triggered camera '{camera_style}', mood '{music_mood}', and {settle_time_ms}ms settle."
        )

        return DirectorCut(
            scene=scene,
            scene_confidence=round(0.85 + (intensity * 0.1), 2),
            camera_style=camera_style,
            zoom_scale=round(zoom_scale, 2),
            shake=shake,
            shake_intensity=shake_intensity,
            shake_duration_ms=shake_duration_ms,
            music_mood=music_mood,
            vfx_mode=vfx_mode,
            settle_time_ms=settle_time_ms,
            post_speech_hold_ms=post_speech_hold_ms,
            focus_mode=focus_mode,
            rationale=rationale
        )

director_ai = DirectorAI()

# ============================================================================
# 5. Dynamic Focus System (Roadmap Section 16 & 17)
# ============================================================================

class DynamicFocusSystem:
    """
    Computes viewport focal centers, bounding box unions, rack-focus cutouts,
    and distance-based travel settle durations.
    """

    def compute_focal_target(
        self,
        panel_bbox: List[float],
        bubble_bbox: List[float],
        zoom_scale: float = 1.35
    ) -> Dict[str, Any]:
        """
        Blends panel center with dialogue bubble center.
        Prevents bottom panels from hiding behind bottom HUDs.
        """
        px, py, pw, ph = panel_bbox or [0.0, 0.0, 1.0, 1.0]
        bx, by, bw, bh = bubble_bbox or [px, py, pw, ph]

        bubble_cx = bx + (bw / 2.0)
        bubble_cy = by + (bh / 2.0)
        panel_cx = px + (pw / 2.0)
        panel_cy = py + (ph / 2.0)

        # For lower-page dialogue, weight bubble heavily to preserve subtitle clear zone
        weight = 0.75 if by > 0.60 else 0.55
        center_x = round(bubble_cx * weight + panel_cx * (1.0 - weight), 4)
        center_y = round(bubble_cy * weight + panel_cy * (1.0 - weight), 4)

        return {
            "center_x": center_x,
            "center_y": center_y,
            "scale": zoom_scale
        }

    def compute_travel_settle_time(
        self,
        prev_center: Optional[Tuple[float, float]],
        new_center: Tuple[float, float],
        base_settle_ms: int = 250
    ) -> int:
        """
        Computes dynamic camera travel time based on distance delta across the page.
        Large diagonal shifts receive up to +140ms to prevent speaking mid-flight.
        """
        if not prev_center:
            return base_settle_ms

        dx = new_center[0] - prev_center[0]
        dy = new_center[1] - prev_center[1]
        dist = math.sqrt(dx * dx + dy * dy)

        # Dist ranges from 0.0 (same location) to ~1.41 (opposite corners)
        added_ms = int(min(140.0, dist * 180.0))
        return base_settle_ms + added_ms

    def compute_rack_focus_cutout(
        self,
        panel_bbox: List[float],
        bubble_bbox: List[float],
        pad_x: float = 0.04,
        pad_y: float = 0.03
    ) -> Dict[str, float]:
        """
        Calculates safe rack-focus hole cutout bounds in percentage coordinates (0 - 100).
        """
        px, py, pw, ph = panel_bbox or [0.0, 0.0, 1.0, 1.0]
        bx, by, bw, bh = bubble_bbox or [px, py, pw, ph]

        min_x = max(0.0, min(px, bx) - pad_x)
        min_y = max(0.0, min(py, by) - pad_y)
        max_x = min(1.0, max(px + pw, bx + bw) + pad_x)
        max_y = min(1.0, max(py + ph, by + bh) + pad_y)

        return {
            "x1_pct": round(min_x * 100.0, 2),
            "y1_pct": round(min_y * 100.0, 2),
            "x2_pct": round(max_x * 100.0, 2),
            "y2_pct": round(max_y * 100.0, 2)
        }

dynamic_focus_system = DynamicFocusSystem()
