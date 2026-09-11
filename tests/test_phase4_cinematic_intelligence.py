import unittest
import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.cinematic_engine import (
    scene_classifier,
    director_ai,
    dynamic_focus_system,
    CANONICAL_SCENES,
    DirectorCut
)
from backend.motion_engine import motion_engine
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

class TestPhase4CinematicIntelligence(unittest.TestCase):

    def setUp(self):
        scene_classifier.reset_history()

    # =========================================================================
    # Roadmap Section 14: Scene Classification Tests
    # =========================================================================

    def test_canonical_scenes_catalog(self):
        expected = ["battle", "forest", "dungeon", "church", "royal_hall", "slice_of_life"]
        self.assertEqual(sorted(CANONICAL_SCENES), sorted(expected))

    def test_scene_classification_battle(self):
        text = "Draw your sword and strike down the enemy warrior in combat!"
        res = scene_classifier.classify_dialogue(text)
        self.assertEqual(res["scene"], "battle")
        self.assertGreater(res["confidence"], 0.70)
        self.assertIn("sword", res["keywords"])

    def test_scene_classification_church(self):
        text = "Before the sacred altar, the priest offered a divine blessing from the goddess."
        res = scene_classifier.classify_dialogue(text)
        self.assertEqual(res["scene"], "church")
        self.assertGreater(res["confidence"], 0.75)
        self.assertTrue(any(k in res["keywords"] for k in ["altar", "priest", "blessing", "goddess"]))

    def test_scene_classification_forest(self):
        text = "The autumn leaves rustled in the wind along the mountain woods path."
        res = scene_classifier.classify_dialogue(text)
        self.assertEqual(res["scene"], "forest")
        self.assertTrue(any(k in res["keywords"] for k in ["leaves", "wind", "path", "woods"]))

    def test_scene_classification_dungeon(self):
        text = "Deep in the dark underground cavern ruins, torches flickered in the labyrinth."
        res = scene_classifier.classify_dialogue(text)
        self.assertEqual(res["scene"], "dungeon")
        self.assertTrue(any(k in res["keywords"] for k in ["dark", "cavern", "ruins", "torch", "labyrinth"]))

    def test_scene_classification_royal_hall(self):
        text = "Lord Edvan stood in the castle banquet hall and decreed my exile from the estate."
        res = scene_classifier.classify_dialogue(text)
        self.assertEqual(res["scene"], "royal_hall")
        self.assertTrue(any(k in res["keywords"] for k in ["lord", "castle", "hall", "exile", "estate"]))

    def test_scene_classification_slice_of_life(self):
        text = "We walked to the town market academy for morning tea and breakfast with friends."
        res = scene_classifier.classify_dialogue(text)
        self.assertEqual(res["scene"], "slice_of_life")
        self.assertTrue(any(k in res["keywords"] for k in ["town", "market", "morning", "tea", "friends"]))

    def test_scene_classification_visual_hints(self):
        # Even with minimal text, combat visual cues tip the classification to battle
        text = "Take this!"
        hints = {"has_combat_sfx": True, "has_speedlines": True}
        res = scene_classifier.classify_dialogue(text, visual_hints=hints)
        self.assertEqual(res["scene"], "battle")
        self.assertIn("combat_sfx", res["keywords"])

    def test_scene_temporal_hysteresis(self):
        # Pre-populate history with church scene
        scene_classifier.classify_dialogue("The priest blessed the holy altar.")
        scene_classifier.classify_dialogue("The goddess answered our sacred prayer.")
        
        # Now a neutral statement with no keywords should inherit the active church scene
        neutral_res = scene_classifier.classify_dialogue("Yes, indeed.")
        self.assertEqual(neutral_res["scene"], "church")
        self.assertTrue("Inherited" in neutral_res["rationale"] or "Preserved" in neutral_res["rationale"])

    # =========================================================================
    # Roadmap Section 15: Director AI Tests
    # =========================================================================

    def test_director_ai_fast_zoom_on_anger(self):
        cut = director_ai.direct_cut(
            scene="battle",
            emotion="anger",
            intensity=0.85,
            text="I will never forgive you, bastard! Die!",
            speaker="Elma"
        )
        self.assertEqual(cut.camera_style, "fast_zoom")
        self.assertTrue(cut.shake)
        self.assertGreater(cut.shake_intensity, 5.0)
        self.assertEqual(cut.music_mood, "combat")
        self.assertEqual(cut.vfx_mode, "speedlines")
        self.assertLessEqual(cut.settle_time_ms, 250)

    def test_director_ai_slow_pan_on_narration(self):
        cut = director_ai.direct_cut(
            scene="royal_hall",
            emotion="neutral",
            intensity=0.30,
            text="In this world, every youth receives their blessing at the age of fifteen.",
            speaker="Narrator"
        )
        self.assertEqual(cut.camera_style, "slow_pan")
        self.assertFalse(cut.shake)
        self.assertEqual(cut.music_mood, "sacred")
        self.assertEqual(cut.vfx_mode, "none")

    def test_director_ai_dramatic_dolly_on_fear(self):
        cut = director_ai.direct_cut(
            scene="dungeon",
            emotion="fear",
            intensity=0.80,
            text="What is that ominous shadow lurking in the depths...",
            speaker="Elma"
        )
        self.assertEqual(cut.camera_style, "dramatic_dolly")
        self.assertEqual(cut.music_mood, "mysterious")
        self.assertEqual(cut.vfx_mode, "heartbeat")
        self.assertGreater(cut.settle_time_ms, 260)

    def test_director_ai_establishing_shot(self):
        cut = director_ai.direct_cut(
            scene="forest",
            emotion="neutral",
            intensity=0.40,
            text="Chapter 2: The Forest of Treachery.",
            speaker="Narrator",
            is_first_panel=True
        )
        self.assertEqual(cut.camera_style, "establishing")
        self.assertLessEqual(cut.zoom_scale, 1.25)
        self.assertEqual(cut.focus_mode, "wide")

    # =========================================================================
    # Roadmap Section 16 & 17: Dynamic Focus & Voice-Synchronized Camera
    # =========================================================================

    def test_dynamic_focus_target_calculation(self):
        panel_bbox = [0.1, 0.1, 0.8, 0.4]
        bubble_bbox = [0.2, 0.15, 0.3, 0.1]
        target = dynamic_focus_system.compute_focal_target(panel_bbox, bubble_bbox, zoom_scale=1.45)
        self.assertEqual(target["scale"], 1.45)
        self.assertGreater(target["center_x"], 0.20)
        self.assertLess(target["center_x"], 0.60)

    def test_travel_settle_time_distance_scaling(self):
        # Short distance move
        short_settle = dynamic_focus_system.compute_travel_settle_time(
            prev_center=(0.5, 0.3),
            new_center=(0.52, 0.32),
            base_settle_ms=220
        )
        # Long diagonal move across page
        long_settle = dynamic_focus_system.compute_travel_settle_time(
            prev_center=(0.1, 0.1),
            new_center=(0.9, 0.9),
            base_settle_ms=220
        )
        self.assertGreater(long_settle, short_settle)
        self.assertGreaterEqual(long_settle - short_settle, 80)

    def test_rack_focus_cutout_computation(self):
        panel_bbox = [0.10, 0.20, 0.50, 0.40]
        bubble_bbox = [0.15, 0.22, 0.25, 0.10]
        cutout = dynamic_focus_system.compute_rack_focus_cutout(panel_bbox, bubble_bbox)
        self.assertIn("x1_pct", cutout)
        self.assertIn("y1_pct", cutout)
        self.assertIn("x2_pct", cutout)
        self.assertIn("y2_pct", cutout)
        self.assertLess(cutout["x1_pct"], 10.0)  # Padded beyond panel left (10%)
        self.assertGreater(cutout["x2_pct"], 60.0) # Padded beyond panel right (10% + 50% = 60%)

    def test_motion_engine_keyframes_enrichment(self):
        item = {
            "text": "Die, monster! Sword attack!",
            "speaker": "Elma",
            "canonical_emotion": "anger",
            "intensity": 0.88,
            "panel_bbox": [0.05, 0.1, 0.9, 0.4],
            "bbox": [0.15, 0.15, 0.35, 0.15],
            "audio_duration": 2.2
        }
        kf = motion_engine.generate_camera_keyframes(item)
        self.assertIn("start", kf)
        self.assertIn("end", kf)
        self.assertIn("director_cut", kf)
        self.assertIn("camera_style", kf)
        self.assertIn("settle_time_ms", kf)
        self.assertIn("rack_focus_cutout", kf)
        self.assertEqual(kf["camera_style"], "fast_zoom")
        self.assertGreater(kf["shake"], 0.0)

    # =========================================================================
    # FastAPI REST Endpoints Tests
    # =========================================================================

    def test_api_classify_scene(self):
        res = client.post("/api/cinematic/classify_scene", json={
            "text": "Deep in the dark dungeon ruins, the slime monster attacked."
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["scene"], "dungeon")
        self.assertGreater(data["confidence"], 0.60)

    def test_api_direct_cut(self):
        res = client.post("/api/cinematic/direct", json={
            "scene": "battle",
            "emotion": "anger",
            "intensity": 0.85,
            "text": "I will strike you down!",
            "speaker": "Elma"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["camera_style"], "fast_zoom")
        self.assertTrue(data["shake"])
        self.assertEqual(data["music_mood"], "combat")

    def test_api_camera_keyframe(self):
        res = client.post("/api/cinematic/camera_keyframe", json={
            "panel_bbox": [0.05, 0.05, 0.9, 0.45],
            "bbox": [0.12, 0.10, 0.76, 0.22],
            "text": "Chapter 1: The Divine Blessing Ceremony.",
            "speaker": "Narrator",
            "emotion": "neutral",
            "intensity": 0.35,
            "scene": "church"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("start", data)
        self.assertIn("end", data)
        self.assertIn("director_cut", data)
        self.assertEqual(data["director_cut"]["scene"], "church")
        self.assertEqual(data["director_cut"]["music_mood"], "sacred")

if __name__ == "__main__":
    unittest.main()
