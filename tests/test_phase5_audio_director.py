"""
Tests for Phase 5 — Audio Director & Multi-Channel Mixing Engine
Covers:
1. AudioMixerConfig dataclass, boundaries, clamping, and effective gain calculations
2. 5-Channel Gain Bus routing (Master, Voice, BGM, Ambience, SFX) and mute logic
3. Intelligent Dynamic Ducking calculations on BGM and Ambience buses
4. Canonical scene ambience soundscapes (Church, Forest, Dungeon, Battle, Royal Hall, Slice of Life)
5. FastAPI Endpoints: /api/audio/mixer (GET/POST) and /api/audio/ambience_presets (GET)
"""

import unittest
import json
from fastapi.testclient import TestClient

from backend.audio_director import (
    AudioMixerConfig, AmbiencePreset, AudioDirector,
    CANONICAL_AMBIENCE_PRESETS, audio_director
)
from backend.main import app


class TestPhase5AudioDirector(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    # =========================================================================
    # 1. AudioMixerConfig & Clamping Tests
    # =========================================================================

    def test_mixer_config_defaults(self):
        config = AudioMixerConfig()
        self.assertEqual(config.master_volume, 1.0)
        self.assertEqual(config.voice_volume, 1.0)
        self.assertEqual(config.bgm_volume, 0.35)
        self.assertEqual(config.ambience_volume, 0.45)
        self.assertEqual(config.sfx_volume, 0.75)
        self.assertFalse(config.master_muted)
        self.assertFalse(config.voice_muted)
        self.assertFalse(config.bgm_muted)
        self.assertFalse(config.ambience_muted)
        self.assertFalse(config.sfx_muted)
        self.assertTrue(config.ducking_enabled)
        self.assertEqual(config.ducking_ratio, 0.25)
        self.assertEqual(config.attack_ms, 120)
        self.assertEqual(config.release_ms, 400)

    def test_mixer_config_clamping(self):
        config = AudioMixerConfig(
            master_volume=1.8,
            voice_volume=-0.5,
            bgm_volume=2.5,
            ambience_volume=-1.0,
            sfx_volume=1.1,
            ducking_ratio=1.5,
            attack_ms=5,
            release_ms=9000
        )
        config.clamp()
        self.assertEqual(config.master_volume, 1.0)
        self.assertEqual(config.voice_volume, 0.0)
        self.assertEqual(config.bgm_volume, 1.0)
        self.assertEqual(config.ambience_volume, 0.0)
        self.assertEqual(config.sfx_volume, 1.0)
        self.assertEqual(config.ducking_ratio, 0.95)
        self.assertEqual(config.attack_ms, 20)
        self.assertEqual(config.release_ms, 3000)

    # =========================================================================
    # 2. 5-Channel Gain Bus & Mute Tests
    # =========================================================================

    def test_master_mute_mutes_all_channels(self):
        config = AudioMixerConfig(master_volume=0.8, master_muted=True)
        self.assertEqual(config.calculate_effective_gain("master"), 0.0)
        self.assertEqual(config.calculate_effective_gain("voice"), 0.0)
        self.assertEqual(config.calculate_effective_gain("bgm"), 0.0)
        self.assertEqual(config.calculate_effective_gain("ambience"), 0.0)
        self.assertEqual(config.calculate_effective_gain("sfx"), 0.0)

    def test_individual_channel_mutes(self):
        config = AudioMixerConfig(
            master_volume=1.0,
            voice_volume=0.9,
            bgm_volume=0.4,
            ambience_volume=0.5,
            sfx_volume=0.8,
            bgm_muted=True,
            sfx_muted=True
        )
        self.assertEqual(config.calculate_effective_gain("voice"), 0.9)
        self.assertEqual(config.calculate_effective_gain("bgm"), 0.0)
        self.assertEqual(config.calculate_effective_gain("ambience"), 0.5)
        self.assertEqual(config.calculate_effective_gain("sfx"), 0.0)

    # =========================================================================
    # 3. Intelligent Dynamic Ducking Tests (Roadmap Section 19)
    # =========================================================================

    def test_dynamic_ducking_attenuation(self):
        config = AudioMixerConfig(
            master_volume=1.0,
            bgm_volume=0.40,
            ambience_volume=0.60,
            ducking_enabled=True,
            ducking_ratio=0.25
        )
        # Without speech
        self.assertAlmostEqual(config.calculate_effective_gain("bgm", is_speaking=False), 0.40)
        self.assertAlmostEqual(config.calculate_effective_gain("ambience", is_speaking=False), 0.60)

        # With active speech (Ducked to 25%)
        self.assertAlmostEqual(config.calculate_effective_gain("bgm", is_speaking=True), 0.10)
        self.assertAlmostEqual(config.calculate_effective_gain("ambience", is_speaking=True), 0.15)

    def test_dynamic_ducking_disabled(self):
        config = AudioMixerConfig(
            master_volume=1.0,
            bgm_volume=0.50,
            ambience_volume=0.50,
            ducking_enabled=False,
            ducking_ratio=0.20
        )
        # Even when speaking, ducking does not attenuate if disabled
        self.assertAlmostEqual(config.calculate_effective_gain("bgm", is_speaking=True), 0.50)
        self.assertAlmostEqual(config.calculate_effective_gain("ambience", is_speaking=True), 0.50)

    def test_voice_and_sfx_not_ducked(self):
        config = AudioMixerConfig(
            master_volume=1.0,
            voice_volume=0.95,
            sfx_volume=0.80,
            ducking_enabled=True,
            ducking_ratio=0.20
        )
        self.assertEqual(config.calculate_effective_gain("voice", is_speaking=True), 0.95)
        self.assertEqual(config.calculate_effective_gain("sfx", is_speaking=True), 0.80)

    # =========================================================================
    # 4. Canonical Scene Ambience Soundscapes Tests (Roadmap Section 18)
    # =========================================================================

    def test_canonical_ambience_presets_exist(self):
        expected_scenes = ["church", "battle", "forest", "dungeon", "royal_hall", "slice_of_life"]
        for scene in expected_scenes:
            self.assertIn(scene, CANONICAL_AMBIENCE_PRESETS)
            preset = CANONICAL_AMBIENCE_PRESETS[scene]
            self.assertEqual(preset.scene, scene)
            self.assertTrue(len(preset.instrumentation) > 0)
            self.assertTrue(len(preset.description) > 0)

    def test_church_choir_preset_properties(self):
        church = CANONICAL_AMBIENCE_PRESETS["church"]
        self.assertIn("Choir", church.title)
        self.assertIn("formant_frequencies", church.elements)
        self.assertEqual(church.mood, "peaceful")

    def test_battle_drums_preset_properties(self):
        battle = CANONICAL_AMBIENCE_PRESETS["battle"]
        self.assertIn("War Drums", battle.title)
        self.assertIn("Taiko", battle.instrumentation[0])
        self.assertIn("drum_kick_hz", battle.elements)

    def test_forest_wind_birds_preset_properties(self):
        forest = CANONICAL_AMBIENCE_PRESETS["forest"]
        self.assertIn("Birds", forest.title)
        self.assertIn("wind_filter_freq", forest.elements)
        self.assertIn("bird_chirp_rate_sec", forest.elements)

    def test_dungeon_echoes_preset_properties(self):
        dungeon = CANONICAL_AMBIENCE_PRESETS["dungeon"]
        self.assertIn("Echoes", dungeon.title)
        self.assertIn("droplet_high_q", dungeon.elements)
        self.assertIn("echo_delay_ms", dungeon.elements)

    def test_audio_director_preset_fallback(self):
        director = AudioDirector()
        preset = director.get_preset_for_scene("unknown_alien_landscape")
        self.assertIsNotNone(preset)
        self.assertEqual(preset["scene"], "royal_hall")

    # =========================================================================
    # 5. REST API Integration Tests
    # =========================================================================

    def test_api_get_audio_mixer(self):
        res = self.client.get("/api/audio/mixer")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        mixer = data["mixer"]
        self.assertIn("master_volume", mixer)
        self.assertIn("voice_volume", mixer)
        self.assertIn("bgm_volume", mixer)
        self.assertIn("ambience_volume", mixer)
        self.assertIn("sfx_volume", mixer)
        self.assertIn("ducking_enabled", mixer)
        self.assertIn("ducking_ratio", mixer)

    def test_api_post_audio_mixer_update(self):
        payload = {
            "master_volume": 0.90,
            "bgm_volume": 0.42,
            "ambience_volume": 0.55,
            "ducking_enabled": True,
            "ducking_ratio": 0.28,
            "scene_override": "dungeon"
        }
        res = self.client.post("/api/audio/mixer", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        mixer = data["mixer"]
        self.assertAlmostEqual(mixer["master_volume"], 0.90)
        self.assertAlmostEqual(mixer["bgm_volume"], 0.42)
        self.assertAlmostEqual(mixer["ambience_volume"], 0.55)
        self.assertEqual(mixer["ducking_enabled"], True)
        self.assertAlmostEqual(mixer["ducking_ratio"], 0.28)
        self.assertEqual(mixer["scene_override"], "dungeon")

    def test_api_get_ambience_presets(self):
        res = self.client.get("/api/audio/ambience_presets")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        self.assertIsInstance(data["presets"], list)
        self.assertEqual(len(data["presets"]), 6)

    def test_api_get_specific_ambience_preset(self):
        res = self.client.get("/api/audio/ambience_presets/church")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "success")
        preset = data["preset"]
        self.assertEqual(preset["scene"], "church")
        self.assertIn("Cathedral", preset["title"])


if __name__ == "__main__":
    unittest.main()
