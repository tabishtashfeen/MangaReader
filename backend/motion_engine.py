import json
from pathlib import Path
from typing import Dict, Any, List

class MotionEngine:
    """
    Computes camera trajectories, Ken Burns pans, and panel framing
    for cinematic animated manga presentation.
    """

    def generate_camera_keyframes(self, timeline_item: Dict[str, Any], page_width: int = 800, page_height: int = 1200) -> Dict[str, Any]:
        """
        Calculates viewport transform (translateX, translateY, scale) 
        to focus the camera dynamically on the active dialogue/panel.
        """
        panel_bbox = timeline_item.get("panel_bbox", [0.0, 0.0, 1.0, 1.0])
        bbox = timeline_item.get("bbox", panel_bbox)
        px, py, pw, ph = panel_bbox
        bx, by, bw, bh = bbox

        # Center of target panel blended with dialogue bubble
        # Dialogue bubble is what the user is actively reading
        bubble_cx = bx + (bw / 2.0)
        bubble_cy = by + (bh / 2.0)
        panel_cx = px + (pw / 2.0)
        panel_cy = py + (ph / 2.0)

        # For bottom panels (by > 0.65), weight the dialogue bubble more strongly
        # so the camera follows the text downwards without losing framing
        weight = 0.70 if by > 0.65 else 0.50
        center_x = round(bubble_cx * weight + panel_cx * (1.0 - weight), 4)
        center_y = round(bubble_cy * weight + panel_cy * (1.0 - weight), 4)

        # Scale calculation: zoom in comfortably (capped at 1.85 to avoid clipping page edges)
        target_w_ratio = 1.0 / max(0.30, pw)
        target_h_ratio = 1.0 / max(0.30, ph)
        scale = min(1.85, max(1.15, min(target_w_ratio, target_h_ratio) * 0.80))

        # Ken Burns subtle pan offset during dialogue duration
        pan_dx = 0.015 if center_x < 0.5 else -0.015
        pan_dy = -0.010

        # Check for action/shock intensity (screams, exclamations, explosions)
        text = timeline_item.get("text", "")
        is_action = "!" in text or "what?!" in text.lower() or "impossible" in text.lower()
        shake_intensity = 5.0 if is_action else 0.0

        return {
            "start": {
                "center_x": round(center_x, 4),
                "center_y": round(center_y, 4),
                "scale": round(scale, 3)
            },
            "end": {
                "center_x": round(center_x + pan_dx, 4),
                "center_y": round(center_y + pan_dy, 4),
                "scale": round(scale * 1.02, 3) # subtle breathing zoom
            },
            "shake": shake_intensity,
            "duration": timeline_item.get("audio_duration", 2.5)
        }

motion_engine = MotionEngine()
