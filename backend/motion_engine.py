"""
Motion Manga AI - Kinetic Camera & Motion Engine (Phase 4 V2 Architecture)

Computes camera trajectories, Ken Burns pans, panel framing, dynamic focus,
and voice-synchronized settle timings directed by Director AI.
"""

import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from backend.cinematic_engine import (
    director_ai,
    scene_classifier,
    dynamic_focus_system,
    DirectorCut,
    CANONICAL_SCENES
)

class MotionEngine:
    """
    Computes camera trajectories, Ken Burns pans, and panel framing
    for cinematic animated manga presentation.
    """

    def generate_camera_keyframes(
        self,
        timeline_item: Dict[str, Any],
        page_width: int = 800,
        page_height: int = 1200,
        current_scene: Optional[str] = None,
        prev_center: Optional[Tuple[float, float]] = None,
        is_first_panel: bool = False,
        prev_speaker: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Calculates viewport transform (translateX, translateY, scale) 
        to focus the camera dynamically on the active dialogue/panel,
        directed by Director AI with dynamic focus and settle timing.
        """
        panel_bbox = timeline_item.get("panel_bbox", [0.0, 0.0, 1.0, 1.0])
        bbox = timeline_item.get("bbox", panel_bbox)
        text = timeline_item.get("text", "")
        speaker = timeline_item.get("speaker", "Narrator")
        emotion = timeline_item.get("canonical_emotion") or timeline_item.get("emotion") or "neutral"
        intensity = timeline_item.get("intensity", 0.5)

        # 1. Scene Classification (if not pre-populated)
        scene = timeline_item.get("scene") or current_scene
        if not scene or scene not in CANONICAL_SCENES:
            scene_res = scene_classifier.classify_dialogue(text, current_scene=current_scene)
            scene = scene_res["scene"]
            scene_confidence = scene_res["confidence"]
        else:
            scene_confidence = timeline_item.get("scene_confidence", 0.85)

        # 2. Director Cut Generation
        director_cut = director_ai.direct_cut(
            scene=scene,
            emotion=emotion,
            intensity=intensity,
            text=text,
            speaker=speaker,
            panel_bbox=panel_bbox,
            bubble_bbox=bbox,
            is_first_panel=is_first_panel,
            prev_speaker=prev_speaker
        )

        # 3. Dynamic Focal Target Calculation
        focal_target = dynamic_focus_system.compute_focal_target(
            panel_bbox=panel_bbox,
            bubble_bbox=bbox,
            zoom_scale=director_cut.zoom_scale
        )
        center_x = focal_target["center_x"]
        center_y = focal_target["center_y"]
        scale = focal_target["scale"]

        # 4. Ken Burns Pan Trajectory tailored to Camera Style
        camera_style = director_cut.camera_style
        if camera_style == "fast_zoom":
            pan_dx = 0.005 if center_x < 0.5 else -0.005
            pan_dy = -0.005
            end_scale = scale * 1.04  # punchy snap
        elif camera_style == "dramatic_dolly":
            pan_dx = 0.008 if center_x < 0.5 else -0.008
            pan_dy = -0.012
            end_scale = scale * 1.06  # inward creep
        elif camera_style == "establishing":
            pan_dx = 0.020 if center_x < 0.5 else -0.020
            pan_dy = -0.008
            end_scale = scale * 1.01  # wide stability
        elif camera_style == "whip_pan":
            pan_dx = 0.010 if center_x < 0.5 else -0.010
            pan_dy = -0.008
            end_scale = scale * 1.02
        else:  # slow_pan
            pan_dx = 0.015 if center_x < 0.5 else -0.015
            pan_dy = -0.010
            end_scale = scale * 1.02  # subtle breath

        # 5. Travel Settle Time Calculation (Roadmap Section 17)
        settle_time_ms = dynamic_focus_system.compute_travel_settle_time(
            prev_center=prev_center,
            new_center=(center_x, center_y),
            base_settle_ms=director_cut.settle_time_ms
        )

        # 6. Rack Focus Cutout Geometry (Roadmap Section 16)
        rack_focus_cutout = dynamic_focus_system.compute_rack_focus_cutout(
            panel_bbox=panel_bbox,
            bubble_bbox=bbox
        )

        audio_duration = timeline_item.get("audio_duration", 2.5)

        return {
            "start": {
                "center_x": round(center_x, 4),
                "center_y": round(center_y, 4),
                "scale": round(scale, 3)
            },
            "end": {
                "center_x": round(center_x + pan_dx, 4),
                "center_y": round(center_y + pan_dy, 4),
                "scale": round(end_scale, 3)
            },
            "shake": director_cut.shake_intensity if director_cut.shake else 0.0,
            "shake_intensity": director_cut.shake_intensity,
            "shake_duration_ms": director_cut.shake_duration_ms,
            "duration": audio_duration,
            "settle_time_ms": settle_time_ms,
            "post_speech_hold_ms": director_cut.post_speech_hold_ms,
            "camera_style": camera_style,
            "scene": scene,
            "scene_confidence": scene_confidence,
            "music_mood": director_cut.music_mood,
            "vfx_mode": director_cut.vfx_mode,
            "focus_mode": director_cut.focus_mode,
            "rack_focus_cutout": rack_focus_cutout,
            "director_cut": director_cut.to_dict()
        }

motion_engine = MotionEngine()
