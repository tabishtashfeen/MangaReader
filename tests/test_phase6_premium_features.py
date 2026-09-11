"""
Tests for Phase 6 — Premium Features
Covers:
1. Section 20: F5-TTS Voice Cloning (profile management, sample registration, hybrid synthesis fallback, cast assignment)
2. Section 21: AI Narrator Mode (contextual narrative framing across canonical scenes and emotions, settings persistence)
3. Section 22: Personalized Reading Experience (user preferences schema, clamping, atomic persistence, favorites toggling)
4. FastAPI REST Endpoints for all Phase 6 features
"""

import os
import sys
import json
import shutil
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.voice_cloner import (
    voice_cloner, VoiceCloneProfile, CLONE_SAMPLES_DIR, CLONE_PROFILES_FILE
)
from backend.narrator_engine import (
    narrator_engine, NarratorExpansion, VALID_NARRATOR_MODES
)
from backend.preferences import (
    preferences_manager, UserPreferences
)
from backend.main import app

client = TestClient(app)


class TestPhase6PremiumFeatures(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(__file__).resolve().parent / "tmp_phase6"
        self.test_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        if self.test_dir.exists():
            shutil.rmtree(self.test_dir, ignore_errors=True)

    # =========================================================================
    # 1. F5-TTS Voice Cloning Subsystem Tests (Roadmap Section 20)
    # =========================================================================

    def test_voice_clone_profile_dataclass(self):
        p = VoiceCloneProfile(
            id="clone_test_01",
            character_name="Elma",
            reference_audio_path="/data/samples/elma.wav",
            reference_text="I will never forgive you!",
            pitch_offset=1.05,
            speed=1.0,
            similarity_weight=0.90,
            base_voice_model="am_adam"
        )
        self.assertEqual(p.id, "clone_test_01")
        self.assertEqual(p.character_name, "Elma")
        d = p.to_dict()
        self.assertEqual(d["pitch_offset"], 1.05)
        self.assertEqual(d["base_voice_model"], "am_adam")

        # Deserialization
        p2 = VoiceCloneProfile.from_dict(d)
        self.assertEqual(p2.id, p.id)
        self.assertEqual(p2.similarity_weight, 0.90)

    def test_voice_cloner_engine_status(self):
        status = voice_cloner.get_status()
        self.assertEqual(status["engine"], "f5_tts")
        self.assertIn("f5_native_available", status)
        self.assertIn("mode", status)
        self.assertIn("profiles_count", status)

    def test_voice_cloner_crud(self):
        # Create
        profile = voice_cloner.create_or_update_profile(
            character_name="TestHero",
            reference_text="Testing zero shot voice cloning.",
            pitch_offset=1.08,
            speed=1.02,
            similarity_weight=0.88,
            base_voice_model="am_adam",
            profile_id="clone_testhero_unit"
        )
        self.assertEqual(profile.id, "clone_testhero_unit")
        self.assertEqual(profile.character_name, "TestHero")

        # Get
        retrieved = voice_cloner.get_profile("clone_testhero_unit")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.character_name, "TestHero")

        # Get by character
        by_char = voice_cloner.get_profile_by_character("TestHero")
        self.assertIsNotNone(by_char)
        self.assertEqual(by_char.id, "clone_testhero_unit")

        # List
        profiles = voice_cloner.list_profiles()
        self.assertTrue(any(p["id"] == "clone_testhero_unit" for p in profiles))

        # Delete
        deleted = voice_cloner.delete_profile("clone_testhero_unit")
        self.assertTrue(deleted)
        self.assertIsNone(voice_cloner.get_profile("clone_testhero_unit"))

    def test_voice_cloner_sample_registration(self):
        # Dummy audio bytes
        dummy_wav = b"RIFF....WAVEfmt ...." + b"\x00" * 2000
        profile = voice_cloner.register_sample(
            audio_bytes=dummy_wav,
            filename="elma_sample.wav",
            character_name="ElmaVoiceTest",
            reference_text="This is a test transcript.",
            base_voice_model="am_adam"
        )
        self.assertTrue(profile.id.startswith("clone_elmavoicetest_"))
        self.assertEqual(profile.character_name, "ElmaVoiceTest")
        self.assertGreater(profile.duration_seconds, 0)

        # Cleanup
        voice_cloner.delete_profile(profile.id)

    def test_voice_cloner_hybrid_synthesis(self):
        profile = voice_cloner.create_or_update_profile(
            character_name="LuciaClone",
            pitch_offset=1.02,
            speed=1.0,
            base_voice_model="af_heart",
            profile_id="clone_lucia_synth_test"
        )
        out_path, meta = voice_cloner.synthesize(
            text="Welcome to the adventurer guild!",
            profile_id="clone_lucia_synth_test",
            output_dir=self.test_dir
        )
        self.assertIsNotNone(out_path)
        self.assertTrue(out_path.exists())
        self.assertIn("engine", meta)

        # Cleanup
        voice_cloner.delete_profile("clone_lucia_synth_test")

    # =========================================================================
    # 2. AI Narrator Mode Tests (Roadmap Section 21)
    # =========================================================================

    def test_narrator_settings_and_modes(self):
        initial = narrator_engine.get_settings()
        self.assertIn("mode", initial)
        self.assertIn("available_modes", initial)
        self.assertEqual(len(initial["available_modes"]), 3)

        # Change mode
        new_mode = narrator_engine.set_mode("full_audio")
        self.assertEqual(new_mode, "full_audio")
        self.assertEqual(narrator_engine.mode, "full_audio")

        # Revert
        narrator_engine.set_mode("subtitles_only")

    def test_narrator_expand_royal_hall_anger(self):
        exp = narrator_engine.expand_dialogue(
            dialogue="Leave immediately.",
            speaker="Lord Edvan",
            scene="royal_hall",
            emotion="anger",
            intensity=0.9
        )
        self.assertEqual(exp.speaker, "Lord Edvan")
        self.assertEqual(exp.dialogue_text, "Leave immediately.")
        self.assertIn("Lord Edvan", exp.narrative_framing)
        self.assertIn('"Leave immediately."', exp.full_prose)
        self.assertTrue(len(exp.narrator_lead_text) > 0)

    def test_narrator_expand_battle_determination(self):
        exp = narrator_engine.expand_dialogue(
            dialogue="I will stand and fight!",
            speaker="Elma",
            scene="battle",
            emotion="determination",
            intensity=0.85
        )
        self.assertEqual(exp.speaker, "Elma")
        self.assertIn("Elma", exp.narrative_framing)
        self.assertIn('"I will stand and fight!"', exp.full_prose)

    def test_narrator_expand_church_solemn(self):
        exp = narrator_engine.expand_dialogue(
            dialogue="May the light grant you blessings.",
            speaker="Priest",
            scene="church",
            emotion="solemn",
            intensity=0.6
        )
        self.assertIn("Priest", exp.narrative_framing)
        self.assertIn('"May the light grant you blessings."', exp.full_prose)

    def test_narrator_expand_dungeon_fear(self):
        exp = narrator_engine.expand_dialogue(
            dialogue="There's something lurking in the dark...",
            speaker="Adventurer",
            scene="dungeon",
            emotion="fear",
            intensity=0.75
        )
        self.assertIn("Adventurer", exp.narrative_framing)
        self.assertIn("dark", exp.full_prose)

    def test_narrator_expand_slice_of_life_joy(self):
        exp = narrator_engine.expand_dialogue(
            dialogue="Let's grab lunch together!",
            speaker="Lucia",
            scene="slice_of_life",
            emotion="joy",
            intensity=0.8
        )
        self.assertIn("Lucia", exp.narrative_framing)
        self.assertIn('"Let\'s grab lunch together!"', exp.full_prose)

    def test_narrator_expand_narrator_speaker_pass_through(self):
        exp = narrator_engine.expand_dialogue(
            dialogue="Chapter 1: The Descent.",
            speaker="Narrator",
            scene="royal_hall",
            emotion="neutral"
        )
        # Narrator text is not re-wrapped with redundant "Narrator said" framing
        self.assertEqual(exp.full_prose, "Chapter 1: The Descent.")
        self.assertEqual(exp.narrator_lead_text, "Chapter 1: The Descent.")

    # =========================================================================
    # 3. Personalized Reading Experience Tests (Roadmap Section 22)
    # =========================================================================

    def test_preferences_dataclass_and_clamping(self):
        prefs = UserPreferences(
            preferred_speed=3.5,  # Exceeds max 2.5
            preferred_zoom=0.5,   # Below min 1.0
            auto_advance_delay=-2 # Below min 0.5
        )
        prefs.clamp()
        self.assertEqual(prefs.preferred_speed, 2.5)
        self.assertEqual(prefs.preferred_zoom, 1.0)
        self.assertEqual(prefs.auto_advance_delay, 0.5)

    def test_preferences_manager_persistence(self):
        initial = preferences_manager.get_preferences().to_dict()

        # Update speed and zoom
        updated = preferences_manager.update_preferences({
            "preferred_speed": 1.15,
            "preferred_zoom": 1.45
        })
        self.assertEqual(updated.preferred_speed, 1.15)
        self.assertEqual(updated.preferred_zoom, 1.45)

        # Reload from disk
        reloaded = preferences_manager.load()
        self.assertEqual(reloaded.preferred_speed, 1.15)
        self.assertEqual(reloaded.preferred_zoom, 1.45)

        # Restore initial
        preferences_manager.update_preferences(initial)

    def test_favorites_toggle(self):
        # Toggle add
        is_fav, favs = preferences_manager.toggle_favorite("Elma")
        self.assertTrue(is_fav)
        self.assertIn("Elma", favs)
        self.assertTrue(preferences_manager.is_favorite("Elma"))

        # Toggle remove
        is_fav2, favs2 = preferences_manager.toggle_favorite("Elma")
        self.assertFalse(is_fav2)
        self.assertNotIn("Elma", favs2)
        self.assertFalse(preferences_manager.is_favorite("Elma"))

    # =========================================================================
    # 4. FastAPI REST Endpoints Tests
    # =========================================================================

    def test_api_voice_clones_list_and_crud(self):
        # 1. Create clone
        create_res = client.post("/api/voice/clones", json={
            "character_name": "ApiHero",
            "reference_text": "Sample voice line.",
            "pitch_offset": 1.04,
            "speed": 1.0,
            "base_voice_model": "am_adam"
        })
        self.assertEqual(create_res.status_code, 200)
        create_data = create_res.json()
        self.assertEqual(create_data["status"], "success")
        clone_id = create_data["profile"]["id"]

        # 2. Get clone
        get_res = client.get(f"/api/voice/clones/{clone_id}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["profile"]["character_name"], "ApiHero")

        # 3. List clones
        list_res = client.get("/api/voice/clones")
        self.assertEqual(list_res.status_code, 200)
        self.assertTrue(any(p["id"] == clone_id for p in list_res.json()["profiles"]))

        # 4. Delete clone
        del_res = client.delete(f"/api/voice/clones/{clone_id}")
        self.assertEqual(del_res.status_code, 200)

        # 5. Verify deleted
        get_del_res = client.get(f"/api/voice/clones/{clone_id}")
        self.assertEqual(get_del_res.status_code, 404)

    def test_api_narrator_expand(self):
        res = client.post("/api/narrator/expand", json={
            "dialogue": "Defend the gate!",
            "speaker": "Commander",
            "scene": "battle",
            "emotion": "anger",
            "intensity": 0.8
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("Commander", data["expansion"]["narrative_framing"])
        self.assertIn("Defend the gate!", data["expansion"]["full_prose"])

    def test_api_narrator_settings(self):
        # GET
        get_res = client.get("/api/narrator/settings")
        self.assertEqual(get_res.status_code, 200)
        self.assertIn("mode", get_res.json())

        # POST
        post_res = client.post("/api/narrator/settings", json={"mode": "subtitles_only"})
        self.assertEqual(post_res.status_code, 200)
        self.assertEqual(post_res.json()["mode"], "subtitles_only")

    def test_api_user_preferences_endpoints(self):
        # GET
        get_res = client.get("/api/user/preferences")
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("preferred_speed", data["preferences"])
        self.assertIn("preferred_zoom", data["preferences"])

        # POST update
        post_res = client.post("/api/user/preferences", json={
            "preferred_speed": 1.12,
            "preferred_zoom": 1.40
        })
        self.assertEqual(post_res.status_code, 200)
        updated = post_res.json()["preferences"]
        self.assertAlmostEqual(updated["preferred_speed"], 1.12)
        self.assertAlmostEqual(updated["preferred_zoom"], 1.40)

        # Favorites toggle
        fav_res = client.post("/api/user/favorites/LuciaTest")
        self.assertEqual(fav_res.status_code, 200)
        self.assertTrue(fav_res.json()["is_favorite"])

        # Favorites list
        fav_list_res = client.get("/api/user/favorites")
        self.assertEqual(fav_list_res.status_code, 200)
        self.assertTrue(any(f["name"] == "LuciaTest" for f in fav_list_res.json()["favorites"]))

        # Untoggle favorite
        fav_untoggle = client.post("/api/user/favorites/LuciaTest")
        self.assertFalse(fav_untoggle.json()["is_favorite"])


if __name__ == "__main__":
    unittest.main()
