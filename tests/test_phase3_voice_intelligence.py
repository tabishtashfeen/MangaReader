import unittest
import numpy as np
import json
from pathlib import Path
from fastapi.testclient import TestClient

from backend.voice_director import (
    EmotionDetector, ProsodyGenerator, KokoroVoiceDirector,
    CharacterVoiceProfile, EmotionResult, ProsodyConfig,
    CANONICAL_EMOTIONS, DIRECTOR_STYLES, VOICE_MODEL_ALIASES,
    emotion_detector, prosody_generator, kokoro_voice_director
)
from backend.voice_registry import voice_registry
from backend.kokoro_engine import kokoro_engine
from backend.main import app


class TestPhase3VoiceIntelligence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    # =========================================================================
    # Roadmap Section 10: Emotion Detection Tests
    # =========================================================================

    def test_canonical_seven_emotions(self):
        """
        Roadmap Section 10: Verify detection of all 7 canonical emotions:
        Anger, Fear, Shock, Joy, Sadness, Determination, Neutral.
        """
        detector = EmotionDetector()

        # 1. Anger
        res_anger = detector.detect_emotion("YOU BASTARD! I WILL CRUSH YOU AND DESTROY EVERYTHING!", speaker="Rival")
        self.assertEqual(res_anger.emotion, "anger")
        self.assertGreaterEqual(res_anger.intensity, 0.70)
        self.assertIn("intensity", res_anger.to_dict())

        # 2. Fear
        res_fear = detector.detect_emotion("Please... save me! The monster is coming... I'm terrified!", speaker="Victim")
        self.assertEqual(res_fear.emotion, "fear")
        self.assertGreaterEqual(res_fear.intensity, 0.60)

        # 3. Shock
        res_shock = detector.detect_emotion("W-What?! The crest... Class: Heavy Knight?! Impossible!", speaker="Priest")
        self.assertEqual(res_shock.emotion, "shock")
        self.assertGreaterEqual(res_shock.intensity, 0.70)

        # 4. Joy
        res_joy = detector.detect_emotion("Hahaha! We won the victory! Wonderful news, friends!", speaker="Heroine")
        self.assertEqual(res_joy.emotion, "joy")
        self.assertGreaterEqual(res_joy.intensity, 0.60)

        # 5. Sadness
        res_sad = detector.detect_emotion("I've lost everything... alone in the cold... why did you leave me?", speaker="Protagonist")
        self.assertEqual(res_sad.emotion, "sadness")
        self.assertGreaterEqual(res_sad.intensity, 0.60)

        # 6. Determination
        res_det = detector.detect_emotion("Just watch me. I will reach the pinnacle of this world!", speaker="Elma")
        self.assertEqual(res_det.emotion, "determination")
        self.assertGreaterEqual(res_det.intensity, 0.60)

        # 7. Neutral
        res_neutral = detector.detect_emotion("In this world, youths receive a class at age fifteen.", speaker="Narrator")
        self.assertEqual(res_neutral.emotion, "neutral")
        self.assertLessEqual(res_neutral.intensity, 0.45)

    def test_emotion_intensity_scaling(self):
        """Tests that intensity scales up with exclamation marks and capital letters."""
        detector = EmotionDetector()
        mild = detector.detect_emotion("You fool, don't do that.", speaker="Lord Edvan")
        extreme = detector.detect_emotion("YOU FOOL! UNFORGIVABLE TRASH! GET OUT OF MY ESTATE NOW!!", speaker="Lord Edvan")

        self.assertEqual(mild.emotion, "anger")
        self.assertEqual(extreme.emotion, "anger")
        self.assertGreater(extreme.intensity, mild.intensity)
        self.assertLessEqual(extreme.intensity, 1.0)

    def test_inner_monologue_subdued_intensity(self):
        """Parenthetical internal thoughts subdue intensity and trigger whisper style."""
        detector = EmotionDetector()
        res = detector.detect_emotion("(They have no idea... Heavy Knight is actually broken.)", speaker="Elma")
        self.assertIn(res.emotion, ["determination", "neutral"])
        self.assertLessEqual(res.intensity, 0.85)

    # =========================================================================
    # Roadmap Section 11: Character Voice Profiles Tests
    # =========================================================================

    def test_character_voice_profile_defaults_and_normalization(self):
        """
        Roadmap Section 11:
        {
          "voice_model": "kokoro_f_1",
          "pitch_shift": 1.1,
          "speed": 1.05,
          "confidence": 0.9
        }
        """
        data = {
            "voice_model": "kokoro_f_1",
            "pitch_shift": 1.1,
            "speed": 1.05,
            "confidence": 0.9
        }
        profile = CharacterVoiceProfile.from_dict("Elma", data)
        self.assertEqual(profile.name, "Elma")
        self.assertEqual(profile.voice_model, "af_heart")  # Alias resolved
        self.assertAlmostEqual(profile.pitch_shift, 1.1, places=2)
        self.assertAlmostEqual(profile.speed, 1.05, places=2)
        self.assertAlmostEqual(profile.confidence, 0.9, places=2)

        # Serialization
        d = profile.to_dict()
        self.assertIn("voice_model", d)
        self.assertIn("pitch_shift", d)
        self.assertIn("speed", d)
        self.assertIn("confidence", d)
        self.assertEqual(d["voice_model"], "af_heart")

    def test_character_voice_profile_legacy_string_compatibility(self):
        """Ensures legacy '+5%' and '+2Hz' strings convert gracefully into float multipliers."""
        legacy_data = {
            "voice": "am_adam",
            "pitch": "+4Hz",
            "rate": "+10%",
            "confidence": 0.85
        }
        profile = CharacterVoiceProfile.from_dict("Protagonist", legacy_data)
        self.assertEqual(profile.voice_model, "am_adam")
        self.assertAlmostEqual(profile.speed, 1.10, places=2)
        self.assertGreater(profile.pitch_shift, 1.0)
        self.assertEqual(profile.confidence, 0.85)

    # =========================================================================
    # Roadmap Section 12: Prosody Generation Tests
    # =========================================================================

    def test_prosody_generation_dynamic_pacing(self):
        """
        Roadmap Section 12: Dynamic pacing matching emotion and intensity.
        Anger accelerates delivery; sadness slows delivery down.
        """
        generator = ProsodyGenerator()
        profile = CharacterVoiceProfile(name="Hero", voice_model="am_adam", speed=1.0, pitch_shift=1.0)

        # Anger (intensity 0.9) -> Faster speed, higher pitch
        prosody_anger = generator.generate_prosody("GET OUT!!", emotion="anger", intensity=0.9, profile=profile)
        self.assertGreater(prosody_anger.speed, 1.10)
        self.assertGreater(prosody_anger.pitch_shift, 1.05)
        self.assertIn(prosody_anger.director_style, ["angry", "shouting"])

        # Sadness (intensity 0.9) -> Slower speed, lower pitch
        prosody_sad = generator.generate_prosody("I lost everything...", emotion="sadness", intensity=0.9, profile=profile)
        self.assertLess(prosody_sad.speed, 0.90)
        self.assertLess(prosody_sad.pitch_shift, 0.95)
        self.assertEqual(prosody_sad.director_style, "sad")

        # Punctuation pauses
        pauses = prosody_anger.pause_durations
        self.assertEqual(pauses["ellipsis"], int(850 / prosody_anger.speed))
        self.assertEqual(pauses["exclamation"], 350)
        self.assertEqual(pauses["question"], 450)

    def test_prosody_inner_monologue_whisper(self):
        """Inner thoughts in parentheses trigger whisper styling and subdued speed."""
        generator = ProsodyGenerator()
        profile = CharacterVoiceProfile(name="Elma", speed=1.0)
        prosody = generator.generate_prosody("(I must stay calm and analyze the stats.)", emotion="neutral", intensity=0.3, profile=profile)
        self.assertEqual(prosody.director_style, "whispering")
        self.assertLess(prosody.speed, 1.0)

    # =========================================================================
    # Roadmap Section 13: Kokoro Voice Director Tests
    # =========================================================================

    def test_available_director_styles_catalog(self):
        """Roadmap Section 13: Catalog of 6 native Kokoro voice director styles."""
        director = KokoroVoiceDirector()
        styles = director.get_available_styles()
        style_keys = [s["style"] for s in styles]

        expected = ["angry", "sad", "cheerful", "whispering", "shouting", "narration", "neutral"]
        for exp in expected:
            self.assertIn(exp, style_keys)

    def test_direct_dialogue_pipeline(self):
        """Verifies end-to-end direct_dialogue method."""
        director = KokoroVoiceDirector()
        profile = CharacterVoiceProfile(name="Lord Edvan", voice_model="bm_george", speed=0.95, pitch_shift=0.95)
        direct_res = director.direct_dialogue(
            text="You weakling with no purpose! Leave this estate at once!",
            speaker="Lord Edvan",
            profile=profile
        )

        self.assertEqual(direct_res["emotion"], "anger")
        self.assertGreaterEqual(direct_res["intensity"], 0.70)
        self.assertIn(direct_res["director_style"], ["angry", "shouting"])
        self.assertGreater(direct_res["speed"], 1.0)
        self.assertEqual(direct_res["voice_model"], "bm_george")

    def test_post_process_audio_samples_dsp(self):
        """
        Roadmap Section 13: DSP sample post-processing.
        Shouting/Angry soft-clipping with tanh, whisper roll-off, pitch shifting.
        """
        director = KokoroVoiceDirector()
        sr = 24000
        # Generate synthetic sine wave
        t = np.linspace(0, 0.1, int(sr * 0.1), dtype=np.float32)
        samples = np.sin(2 * np.pi * 440 * t) * 0.5

        # 1. Shouting (tanh limiting, values strictly bounded)
        shout_audio = director.post_process_audio_samples(samples, sr, style="shouting", pitch_shift=1.1, intensity=0.9)
        self.assertEqual(len(shout_audio), len(samples))
        self.assertLessEqual(np.max(np.abs(shout_audio)), 0.99)
        self.assertGreater(np.max(np.abs(shout_audio)), np.max(np.abs(samples)))

        # 2. Whispering (scaled down gain)
        whisper_audio = director.post_process_audio_samples(samples, sr, style="whispering", pitch_shift=0.95)
        self.assertLess(np.max(np.abs(whisper_audio)), np.max(np.abs(samples)))

        # 3. Empty sample protection
        empty = director.post_process_audio_samples(np.array([], dtype=np.float32), sr, style="neutral")
        self.assertEqual(len(empty), 0)

    # =========================================================================
    # FastAPI Route Integration Tests
    # =========================================================================

    def test_endpoint_detect_emotion(self):
        """Tests POST /api/voice/detect_emotion."""
        resp = self.client.post("/api/voice/detect_emotion", json={
            "text": "W-What?! Heavy Knight crest is appearing?!",
            "speaker": "Priest"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["emotion"], "shock")
        self.assertGreaterEqual(data["intensity"], 0.65)
        self.assertIn("method", data)

    def test_endpoint_prosody_preview(self):
        """Tests POST /api/voice/prosody."""
        resp = self.client.post("/api/voice/prosody", json={
            "text": "I accept my exile. Just watch me reach the pinnacle!",
            "speaker": "Elma"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["emotion"], "determination")
        self.assertIn("prosody", data)
        self.assertIn("speed", data["prosody"])
        self.assertIn("pitch_shift", data["prosody"])
        self.assertIn("pause_durations", data["prosody"])

    def test_endpoint_director_styles(self):
        """Tests GET /api/voice/director_styles."""
        resp = self.client.get("/api/voice/director_styles")
        self.assertEqual(resp.status_code, 200)
        styles = resp.json()
        self.assertGreaterEqual(len(styles), 6)
        keys = [s["style"] for s in styles]
        self.assertIn("angry", keys)
        self.assertIn("whispering", keys)
        self.assertIn("shouting", keys)

    def test_endpoint_character_profile_crud(self):
        """Tests GET and POST /api/characters/{name}/profile."""
        # 1. GET profile
        get_resp = self.client.get("/api/characters/Elma/profile")
        self.assertEqual(get_resp.status_code, 200)
        prof_data = get_resp.json()
        self.assertEqual(prof_data["name"], "Elma")
        self.assertIn("voice_model", prof_data)
        self.assertIn("speed", prof_data)
        self.assertIn("pitch_shift", prof_data)

        # 2. POST update profile
        update_resp = self.client.post("/api/characters/Elma/profile", json={
            "voice_model": "kokoro_m_1",
            "speed": 1.08,
            "pitch_shift": 1.02,
            "confidence": 0.95,
            "temperament": "calculating"
        })
        self.assertEqual(update_resp.status_code, 200)
        updated = update_resp.json()["profile"]
        self.assertEqual(updated["voice_model"], "am_adam")
        self.assertAlmostEqual(updated["speed"], 1.08, places=2)
        self.assertAlmostEqual(updated["pitch_shift"], 1.02, places=2)

    def test_directed_synthesis_generation(self):
        """Tests POST /api/voice/synthesize_directed."""
        resp = self.client.post("/api/voice/synthesize_directed", json={
            "text": "This is a test of Kokoro Voice Director synthesis.",
            "speaker": "Narrator",
            "style": "narration",
            "emotion": "neutral",
            "intensity": 0.4
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("audio_url", data)
        self.assertTrue(data["audio_url"].endswith((".wav", ".mp3")))


if __name__ == "__main__":
    unittest.main()
