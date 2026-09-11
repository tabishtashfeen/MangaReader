import unittest
import numpy as np
import cv2
import json
from fastapi.testclient import TestClient

from backend.dialogue_engine import (
    BubbleNode, BubbleFlowGraph, OCRCleanupLayer,
    DialogueReconstructor, SpeakerIdentifier,
    ocr_cleanup_layer, dialogue_reconstructor, speaker_identifier
)
from backend.main import app

class TestPhase2DialogueIntelligence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_dialogue_reconstruction_multi_bubble_fusion(self):
        """
        Roadmap Section 6: Merge split bubbles across reading flow.
        Bubble A: 'I WILL'
        Bubble B: 'NEVER'
        Bubble C: 'FORGIVE YOU'
        into: 'I WILL NEVER FORGIVE YOU'
        """
        reconstructor = DialogueReconstructor()
        raw_bubbles = [
            {
                "id": 1,
                "page": 1,
                "panel_id": 0,
                "text": "I WILL",
                "speaker": "Elma",
                "bbox": [0.10, 0.50, 0.18, 0.65],
                "text_type": "dialogue"
            },
            {
                "id": 2,
                "page": 1,
                "panel_id": 0,
                "text": "NEVER",
                "speaker": "Elma",
                "bbox": [0.20, 0.48, 0.28, 0.62],
                "text_type": "dialogue"
            },
            {
                "id": 3,
                "page": 1,
                "panel_id": 0,
                "text": "FORGIVE YOU!",
                "speaker": "Elma",
                "bbox": [0.30, 0.45, 0.40, 0.70],
                "text_type": "dialogue"
            }
        ]

        fused, graph = reconstructor.reconstruct_bubbles(raw_bubbles, reading_direction="rtl")

        # Must merge into 1 fused item
        self.assertEqual(len(fused), 1)
        self.assertEqual(fused[0]["text"], "I WILL NEVER FORGIVE YOU!")
        self.assertEqual(fused[0]["speaker"], "Elma")
        self.assertEqual(fused[0]["fused_bubble_ids"], [1, 2, 3])

        # Bounding box should enclose all three bubbles
        ymin, xmin, ymax, xmax = fused[0]["bbox"]
        self.assertAlmostEqual(ymin, 0.10, places=2)
        self.assertAlmostEqual(xmin, 0.45, places=2)
        self.assertAlmostEqual(ymax, 0.40, places=2)
        self.assertAlmostEqual(xmax, 0.70, places=2)

        # BubbleFlowGraph continuation edges
        continuation_edges = [e for e in graph.edges if e["relation"] == "continuation"]
        self.assertEqual(len(continuation_edges), 2)
        self.assertEqual(continuation_edges[0], {"source": 1, "target": 2, "relation": "continuation"})
        self.assertEqual(continuation_edges[1], {"source": 2, "target": 3, "relation": "continuation"})

    def test_dialogue_reconstruction_hyphen_and_lowercase(self):
        """Tests continuation via trailing hyphen and lowercase continuation."""
        reconstructor = DialogueReconstructor()
        raw_bubbles = [
            {
                "id": 10,
                "page": 2,
                "panel_id": 1,
                "text": "Wait-",
                "speaker": "Priest",
                "bbox": [0.1, 0.1, 0.2, 0.2]
            },
            {
                "id": 11,
                "page": 2,
                "panel_id": 1,
                "text": "ing for the divine blessing?",
                "speaker": "Priest",
                "bbox": [0.22, 0.1, 0.35, 0.2]
            }
        ]
        fused, _ = reconstructor.reconstruct_bubbles(raw_bubbles)
        self.assertEqual(len(fused), 1)
        self.assertTrue("Waiting for the divine blessing?" in fused[0]["text"])

    def test_ocr_cleanup_layer_offline(self):
        """
        Roadmap Section 7: Correct missing spaces, OCR mistakes, broken punctuation.
        """
        cleaner = OCRCleanupLayer()

        # 1. Missing spaces in smashed words
        self.assertEqual(cleaner.clean_text_offline("IAMHERE"), "I AM HERE")
        self.assertEqual(cleaner.clean_text_offline("YOUCANNOT escape"), "YOU CANNOT escape")
        self.assertEqual(cleaner.clean_text_offline("THEREIS a way"), "THERE IS a way")

        # 2. Common OCR mistakes: 'I1' -> 'll', 'vv' -> 'w', 'corne' -> 'come', 'cIick' -> 'click', '0' -> 'o'
        self.assertEqual(cleaner.clean_text_offline("wiI1"), "will")
        self.assertEqual(cleaner.clean_text_offline("corne here!"), "Come here!")
        self.assertEqual(cleaner.clean_text_offline("vvhat is that?"), "What is that?")
        self.assertEqual(cleaner.clean_text_offline("cIick to open"), "Click to open")
        self.assertEqual(cleaner.clean_text_offline("G0 away!"), "GO away!")

        # 3. Broken punctuation
        self.assertEqual(cleaner.clean_text_offline("WHAT ? !"), "WHAT?!")
        self.assertEqual(cleaner.clean_text_offline("NO ! !"), "NO!!")
        self.assertEqual(cleaner.clean_text_offline("Wait ... ."), "Wait...")

        # 4. Vertical bar / pipe cleanup
        self.assertEqual(cleaner.clean_text_offline("| know the truth."), "I know the truth.")

    def test_ocr_cleanup_layer_prompt_structure(self):
        """Roadmap Section 7: Azure OpenAI prompt instructions verification."""
        cleaner = OCRCleanupLayer()
        self.assertIn("Fix OCR mistakes", cleaner.SYSTEM_PROMPT)
        self.assertIn("Preserve meaning", cleaner.SYSTEM_PROMPT)
        self.assertIn("Do not rewrite", cleaner.SYSTEM_PROMPT)
        self.assertIn("Missing spaces", cleaner.SYSTEM_PROMPT)
        self.assertIn("Broken punctuation", cleaner.SYSTEM_PROMPT)
        self.assertIn("Vertical ordering issues", cleaner.SYSTEM_PROMPT)

    def test_bubble_flow_graph_dag(self):
        """
        Roadmap Section 8: BubbleNode & BubbleFlowGraph DAG.
        Nodes have text, position, speaker, order, confidence, etc.
        """
        graph = BubbleFlowGraph()

        node_a = BubbleNode(
            id=1,
            page=1,
            panel_id=0,
            text="First bubble",
            bbox=[0.1, 0.2, 0.3, 0.4],
            speaker="Elma",
            speaker_confidence=0.92,
            speaker_method="lexical_context",
            order=0,
            text_type="dialogue"
        )
        node_b = BubbleNode(
            id=2,
            page=1,
            panel_id=0,
            text="Second bubble",
            bbox=[0.4, 0.2, 0.6, 0.4],
            speaker="Lord Edvan",
            speaker_confidence=0.95,
            speaker_method="conversational_turn",
            order=1,
            text_type="dialogue"
        )

        graph.add_node(node_a)
        graph.add_node(node_b)
        graph.add_edge(1, 2, relation="reply_to")

        seq = graph.get_reading_sequence()
        self.assertEqual(len(seq), 2)
        self.assertEqual(seq[0].id, 1)
        self.assertEqual(seq[1].id, 2)

        # Graph serialization & deserialization
        graph_dict = graph.to_dict()
        self.assertEqual(graph_dict["total_bubbles"], 2)
        self.assertEqual(len(graph_dict["edges"]), 1)
        self.assertEqual(graph_dict["edges"][0]["relation"], "reply_to")

        reconstructed_graph = BubbleFlowGraph.from_dict(graph_dict)
        self.assertEqual(len(reconstructed_graph.nodes), 2)
        self.assertEqual(reconstructed_graph.nodes[1].speaker, "Elma")
        self.assertEqual(reconstructed_graph.nodes[2].speaker, "Lord Edvan")

    def test_speaker_identification_with_confidence(self):
        """
        Roadmap Section 9: Determine speaker using context, vocatives, and turn alternation.
        Output: {"speaker": "Elma", "confidence": 0.92, ...}
        """
        identifier = SpeakerIdentifier()

        # 1. Narration box -> Narrator (0.98)
        res_narr = identifier.identify_speaker("In the sacred capital...", text_type="narration")
        self.assertEqual(res_narr["speaker"], "Narrator")
        self.assertGreaterEqual(res_narr["confidence"], 0.95)

        # 2. Vocative detection: Addressing 'Elma' means speaker is NOT Elma
        res_voc = identifier.identify_speaker(
            "Elma, how dare you bring disgrace!",
            prev_speaker="Lord Edvan",
            series_slug="the_exiled_reincarnated_heavy_knight"
        )
        self.assertNotEqual(res_voc["speaker"], "Elma")
        self.assertGreaterEqual(res_voc["confidence"], 0.90)

        # 3. Series contextual rule: Elma gaming knowledge / heavy knight class
        res_elma = identifier.identify_speaker(
            "(This world functions exactly like the game settings of my previous life... Heavy Knight is my favorite class.)",
            prev_speaker="Narrator",
            series_slug="the_exiled_reincarnated_heavy_knight"
        )
        self.assertEqual(res_elma["speaker"], "Elma")
        self.assertGreaterEqual(res_elma["confidence"], 0.90)

        # 4. Lord Edvan decrees
        res_edvan = identifier.identify_speaker(
            "You have betrayed my expectations! Leave this estate immediately!",
            prev_speaker="Elma",
            series_slug="the_exiled_reincarnated_heavy_knight"
        )
        self.assertEqual(res_edvan["speaker"], "Lord Edvan")
        self.assertGreaterEqual(res_edvan["confidence"], 0.92)

        # 5. Priest baptism ritual
        res_priest = identifier.identify_speaker(
            "O divine light, reveal unto us the decree of the gods!",
            prev_speaker="Narrator",
            series_slug="the_exiled_reincarnated_heavy_knight"
        )
        self.assertEqual(res_priest["speaker"], "Priest")
        self.assertGreaterEqual(res_priest["confidence"], 0.90)

    def test_bubble_tail_vector_detection(self):
        """
        Roadmap Section 9: Bubble tail detection from contour.
        """
        identifier = SpeakerIdentifier()

        # Create a synthetic bubble with a tail pointing towards bottom-left
        mask = np.zeros((200, 200), dtype=np.uint8)
        # Main circular bubble body
        cv2.circle(mask, (100, 80), 50, 255, -1)
        # Tail triangle pointing towards (30, 170) -> bottom-left
        pts = np.array([[80, 110], [120, 110], [30, 170]], np.int32)
        cv2.fillPoly(mask, [pts], 255)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        self.assertTrue(len(contours) >= 1)

        tail_info = identifier.detect_bubble_tail_from_contour(contours[0], (0, 0, 200, 200))
        self.assertTrue(tail_info["has_tail"])
        self.assertIn("bottom-left", tail_info["direction"])
        # dx < 0 and dy > 0 for bottom-left
        self.assertLess(tail_info["vector"][0], 0)
        self.assertGreater(tail_info["vector"][1], 0)

    def test_api_dialogue_endpoints(self):
        """Tests Phase 2 REST API endpoints."""
        # 1. /api/dialogue/clean
        res_clean = self.client.post("/api/dialogue/clean", json={"text": "IAMHERE and wiI1 win!"})
        self.assertEqual(res_clean.status_code, 200)
        data_clean = res_clean.json()
        self.assertIn("I AM HERE", data_clean["cleaned"])
        self.assertIn("will", data_clean["cleaned"])

        # 2. /api/dialogue/identify_speaker
        res_spk = self.client.post("/api/dialogue/identify_speaker", json={
            "text": "(I know the skill tree synergy for Heavy Knight.)",
            "series_slug": "the_exiled_reincarnated_heavy_knight"
        })
        self.assertEqual(res_spk.status_code, 200)
        data_spk = res_spk.json()
        self.assertEqual(data_spk["speaker"], "Elma")
        self.assertGreaterEqual(data_spk["confidence"], 0.90)

        # 3. /api/dialogue/reconstruct
        res_recon = self.client.post("/api/dialogue/reconstruct", json={
            "bubbles": [
                {"id": 0, "panel_id": 0, "text": "I WILL", "speaker": "Hero"},
                {"id": 1, "panel_id": 0, "text": "NEVER GIVE UP!", "speaker": "Hero"}
            ]
        })
        self.assertEqual(res_recon.status_code, 200)
        data_recon = res_recon.json()
        self.assertEqual(len(data_recon["reconstructed"]), 1)
        self.assertEqual(data_recon["reconstructed"][0]["text"], "I WILL NEVER GIVE UP!")

        # 4. /api/chapters/{slug}/dialogue_graph 404 for nonexistent chapter
        res_graph = self.client.get("/api/chapters/non_existent_slug_test_123/dialogue_graph")
        self.assertEqual(res_graph.status_code, 404)

if __name__ == "__main__":
    unittest.main()
