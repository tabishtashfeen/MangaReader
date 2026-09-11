import unittest
import os
import sys

from backend.ocr_cleaner import (
    detect_bubble_orientation, reconstruct_vertical_lines,
    is_likely_sfx_or_noise, classify_text_type,
    clean_manga_ocr_text, compute_ocr_confidence_level,
    smart_truecase, is_credits_or_metadata, normalize_text_for_tts
)
from backend.ai_reviewer import ai_reviewer
from backend.voice_registry import voice_registry
from backend.speech_engine import speech_engine

class TestCinematicReaderCore(unittest.TestCase):

    def test_bubble_orientation_detection(self):
        # Vertical bubble: height is > 1.5 * width
        self.assertEqual(detect_bubble_orientation(10, 10, 50, 150), "vertical")
        # Horizontal bubble: width is greater than height
        self.assertEqual(detect_bubble_orientation(10, 10, 200, 60), "horizontal")

    def test_character_level_vertical_reconstruction(self):
        # Stacked single-char lines (Roadmap 9.8)
        stacked = ["W", "H", "A", "T", "?"]
        result = reconstruct_vertical_lines(stacked)
        self.assertEqual(result, "WHAT?")

        # Stacked with punctuation
        stacked2 = ["N", "E", "V", "E", "R", "!"]
        self.assertEqual(reconstruct_vertical_lines(stacked2), "NEVER!")

    def test_sfx_and_noise_filtering(self):
        # Comic SFX noise should be flagged
        self.assertTrue(is_likely_sfx_or_noise("EINN"))
        self.assertTrue(is_likely_sfx_or_noise("GYAA"))
        self.assertTrue(is_likely_sfx_or_noise("KSHH"))
        self.assertTrue(is_likely_sfx_or_noise("ZZZT"))

        # Valid conversational words should NOT be flagged
        self.assertFalse(is_likely_sfx_or_noise("WHAT"))
        self.assertFalse(is_likely_sfx_or_noise("WAIT"))
        self.assertFalse(is_likely_sfx_or_noise("I STILL HAVE THE STRONGEST CLASS"))

    def test_text_type_classification(self):
        self.assertEqual(classify_text_type("EINN"), "sfx")
        self.assertEqual(classify_text_type("[Class: Heavy Knight]"), "system_box")
        self.assertEqual(classify_text_type("Chapter 1: The Divine Blessing Ceremony"), "scene_text")
        self.assertEqual(classify_text_type("I will never forgive you, father!"), "dialogue")

    def test_compound_word_and_contraction_cleaning(self):
        raw = "THAT BASTARDOFA FATHER.WHAT AHEARTLESS"
        cleaned = clean_manga_ocr_text(raw)
        self.assertIn("BASTARD OF A", cleaned)
        self.assertIn("FATHER. WHAT", cleaned)

        raw2 = "IVELOSTEVERYTHING MYJHOME,FAMILY AND.FRIENDS."
        cleaned2 = clean_manga_ocr_text(raw2)
        self.assertIn("I'VE LOST EVERYTHING", cleaned2)
        self.assertIn("MY HOME", cleaned2)

    def test_butif_and_compound_contraction_segmentation(self):
        # 1. Direct segmentation of fused 'BUTIF' and 'BUTIFTHAT'S'
        self.assertEqual(clean_manga_ocr_text("BUTIF"), "BUT IF")
        self.assertEqual(clean_manga_ocr_text("BUTIFTHAT'S"), "BUT IF THAT'S")
        self.assertEqual(clean_manga_ocr_text("ANDTHAT'S"), "AND THAT'S")
        self.assertEqual(clean_manga_ocr_text("WHATIFIT'S"), "WHAT IF IT'S")
        self.assertEqual(clean_manga_ocr_text("THAT'STHE"), "THAT'S THE")

        # 2. Spurious colons and digit noise around pronoun I
        self.assertEqual(clean_manga_ocr_text("THE:CASE,I4STILL"), "THE CASE, I STILL")
        self.assertEqual(clean_manga_ocr_text("CLASS:HEAVYKNIGHT"), "CLASS: HEAVY KNIGHT")

        # 3. Full raw manga OCR bubble reconstruction
        raw_bubble = "BUTIFTHAT'S THE:CASE,I4STILL WANTTOGETMY FAVORITE-CLASS"
        cleaned = clean_manga_ocr_text(raw_bubble)
        self.assertEqual(cleaned, "BUT IF THAT'S THE CASE, I STILL WANT TO GET MY FAVORITE CLASS")
        reviewed = ai_reviewer.review_dialogue_text(cleaned)
        self.assertEqual(reviewed, "But if that's the case, I still want to get my favorite class")

        # 4. Normalization immediately prior to TTS speech generation
        tts_norm = normalize_text_for_tts("Butifthat's the:case, i4 still want to get my favorite class")
        self.assertEqual(tts_norm, "But if that's the case, I still want to get my favorite class")


    def test_ai_reviewer_split_bubble_merger(self):
        bubbles = [
            {"page": 1, "speaker": "Lord Edvan", "bbox": [0.1, 0.1, 0.2, 0.1], "text": "Leave this estate at once..."},
            {"page": 1, "speaker": "Lord Edvan", "bbox": [0.1, 0.25, 0.2, 0.1], "text": "and never return!"}
        ]
        merged = ai_reviewer.merge_split_bubbles(bubbles)
        self.assertEqual(len(merged), 1)
        self.assertIn("Leave this estate at once...", merged[0]["text"])
        self.assertIn("and never return!", merged[0]["text"])

    def test_emotion_detection_and_azure_styles(self):
        # Angry
        emo_angry = voice_registry.detect_emotion("HOW DARE YOU INSOLENT FOOL, DIE!", "Lord Edvan")
        self.assertEqual(emo_angry["emotion"], "angry")
        self.assertGreater(emo_angry["pitch_shift_pct"], 0)

        # Shock
        emo_shock = voice_registry.detect_emotion("W-What?! That is completely impossible!", "Priest")
        self.assertEqual(emo_shock["emotion"], "shock")

        # Whisper / internal monologue
        emo_whisper = voice_registry.detect_emotion("(With my game knowledge, I will turn this into an invincible build.)", "Elma")
        self.assertEqual(emo_whisper["emotion"], "whisper")
        self.assertEqual(emo_whisper["style"], "whispering")

        # Solemn narration
        emo_narration = voice_registry.detect_emotion("In this world, at the age of fifteen, every youth stands before the altar.", "Narrator")
        self.assertEqual(emo_narration["emotion"], "solemn")

    def test_punctuation_pause_modeling(self):
        text = "Leave immediately. Do you hear me? Never come back!"
        ssml, meta = voice_registry.build_ssml(text, "Lord Edvan", humanize=False)
        self.assertIn('<break time="500ms"/>', ssml) # Period pause
        self.assertIn('<break time="450ms"/>', ssml) # Question pause
        self.assertIn('<break time="350ms"/>', ssml) # Exclamation pause

    def test_confidence_level_computation(self):
        lvl_high, col_high = compute_ocr_confidence_level(0.96)
        self.assertEqual(lvl_high, "high")
        self.assertEqual(col_high, "#10b981")

        lvl_med, col_med = compute_ocr_confidence_level(0.82)
        self.assertEqual(lvl_med, "medium")
        self.assertEqual(col_med, "#f59e0b")

        lvl_low, col_low = compute_ocr_confidence_level(0.65)
        self.assertEqual(lvl_low, "low")
        self.assertEqual(col_low, "#ef4444")

    def test_bottom_panel_camera_framing(self):
        from backend.motion_engine import motion_engine
        # Panel and bubble at the bottom of the page
        item = {
            "panel_bbox": [0.05, 0.65, 0.90, 0.35],
            "bbox": [0.15, 0.85, 0.70, 0.12],
            "text": "Perhaps it is because the assessment of the classes' real potential has not progressed."
        }
        cam = motion_engine.generate_camera_keyframes(item)
        # Verify center_y targets the dialogue bubble comfortably in the lower region
        self.assertGreater(cam["start"]["center_y"], 0.80)
        # Verify scale is bounded and comfortable (<= 1.85)
        self.assertLessEqual(cam["start"]["scale"], 1.85)
        self.assertGreaterEqual(cam["start"]["scale"], 1.15)

    def test_smart_truecase_and_pronunciation_fixes(self):
        # Solitary IT and US capitalization fixes
        self.assertEqual(smart_truecase("IT WAS EVEN SAID"), "It was even said")
        self.assertEqual(smart_truecase("WHAT IS IT?"), "What is it?")
        self.assertEqual(smart_truecase("LEAVE US ALONE!"), "Leave us alone!")

        # Gaming acronyms preservation
        acronym_sample = smart_truecase("VR SUPPORTED VRMMO GAME WITH HP AND MP.")
        self.assertIn("VR", acronym_sample)
        self.assertIn("VRMMO", acronym_sample)
        self.assertIn("HP", acronym_sample)
        self.assertIn("MP", acronym_sample)

        # Personal pronoun 'I' and contractions
        contract_sample = smart_truecase("I'VE LOST EVERYTHING AND I CAN'T FORGIVE HIM.")
        self.assertTrue(contract_sample.startswith("I've"))
        self.assertIn("I can't", contract_sample)

    def test_credits_and_metadata_filtering(self):
        # User reported exact splash card junk
        user_junk = "Khou Ledge knowledge HEA YY KNIGHT The exiled Reincarnated Heavy Knight is unrivaled in ORIGINAL:NEKOKO MANGA:BU ROKKO CHARACTERDRAFT:JA GIA UNR IATE DE"
        self.assertTrue(is_credits_or_metadata(user_junk))
        self.assertEqual(classify_text_type(user_junk), "credits")

        # Scanlation watermarks & discord invites
        self.assertTrue(is_credits_or_metadata("Translated by Asura Scans. Join our discord: discord.gg/asura"))
        self.assertTrue(is_credits_or_metadata("Patreon.com/releases All Rights Reserved"))
        self.assertTrue(is_credits_or_metadata("ORIGINAL: NEKOKO"))
        self.assertTrue(is_credits_or_metadata("MANGA: BU ROKKO"))

        # Valid story dialogue must NOT be filtered
        self.assertFalse(is_credits_or_metadata("It was even said to be the most defective class."))
        self.assertFalse(is_credits_or_metadata("Heavy knight is a class that specializes in defense."))
        self.assertFalse(is_credits_or_metadata("I will never forgive you, father!"))

    def test_tts_normalization(self):
        # Guaranteed clean text for Kokoro/Edge-TTS
        self.assertEqual(normalize_text_for_tts("IT WAS EVEN SAID"), "It was even said")
        self.assertEqual(normalize_text_for_tts("WHAT IS IT?"), "What is it?")
        self.assertEqual(normalize_text_for_tts("<mstts:express-as>DON'T DO IT!</mstts:express-as>"), "Don't do it!")
        # Preserves manga bracketed terms and quotes without dropping text
        self.assertEqual(normalize_text_for_tts("<STATUS>"), "Status")
        self.assertEqual(normalize_text_for_tts("<HEAVY KNIGHT>"), "Heavy knight")
        self.assertEqual(normalize_text_for_tts("<FIREBALL>"), "Fireball")
        self.assertIn("divine blessing ceremony", normalize_text_for_tts("Supposed to have my <divine blessing ceremony> today as well").lower())
        self.assertEqual(normalize_text_for_tts('""QUOTES""'), '"Quotes"')
        self.assertEqual(normalize_text_for_tts('""HELLO""'), '"Hello"')

    def test_quotes_and_angle_brackets_preservation(self):
        # Boundary spacing around glued quotes and brackets
        cleaned_dejavu = clean_manga_ocr_text('"DEJAVU"IN')
        self.assertEqual(cleaned_dejavu, '"DEJA VU" IN')
        cleaned_divine = clean_manga_ocr_text('THE<DIVINE')
        self.assertEqual(cleaned_divine, 'THE <DIVINE')
        cleaned_brackets = clean_manga_ocr_text('ASTHE<MAGICWORLD>')
        self.assertIn("MAGIC WORLD", cleaned_brackets)

        # RPG stats and bracketed words are NOT noise
        self.assertFalse(is_likely_sfx_or_noise("<HP: 100/100>"))
        self.assertFalse(is_likely_sfx_or_noise("<DEF>"))
        self.assertFalse(is_likely_sfx_or_noise("<MP>"))
        self.assertFalse(is_likely_sfx_or_noise("<STATUS>"))
        self.assertFalse(is_likely_sfx_or_noise('"RUN"'))

        # Classification of bracketed terms as system_box
        self.assertEqual(classify_text_type("<Skill: Shield Bash>"), "system_box")
        self.assertEqual(classify_text_type("<Status>"), "system_box")
        self.assertEqual(classify_text_type("【Skill tree】"), "system_box")

    def test_two_tier_column_clustering_and_separation(self):
        from backend.speech_engine import SpeechEngine
        se = SpeechEngine()
        img_w, img_h = 800, 1200
        # Simulated raw OCR boxes for right column, center banner, and left column
        r1 = [[[560, 600], [700, 600], [700, 640], [560, 640]], "THIS WORLD IS", 0.92]
        r2 = [[[580, 650], [690, 650], [690, 690], [580, 690]], "EXACTLY", 0.95]
        r3 = [[[560, 700], [710, 700], [710, 740], [560, 740]], "THE SAME AS THE", 0.90]

        banner = [[[170, 680], [570, 680], [570, 720], [170, 720]], "MAGIC WORLD", 0.94]

        l1 = [[[30, 605], [150, 605], [150, 645], [30, 645]], "I USED TO", 0.88]
        l2 = [[[35, 655], [145, 655], [145, 695], [35, 695]], "PLAY THIS GAME", 0.91]
        l3 = [[[40, 710], [140, 710], [140, 750], [40, 750]], "IN MY PREVIOUS LIFE?", 0.89]

        raw_ocr = [r1, l1, r2, banner, l2, r3, l3]
        bubbles = se.cluster_ocr_boxes_into_bubbles(raw_ocr, img_w, img_h, reading_direction="rtl")

        # Must NOT merge into 1 cluster
        self.assertEqual(len(bubbles), 3)

        # In Manga RTL: Right column is read first, then banner, then Left column
        self.assertIn("This world is exactly", bubbles[0]["text"])
        self.assertIn("Magic world", bubbles[1]["text"])
        self.assertIn("I used to play this game", bubbles[2]["text"])

if __name__ == "__main__":
    unittest.main()

