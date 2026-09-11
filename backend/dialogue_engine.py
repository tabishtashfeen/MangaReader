import os
import re
import math
import json
import httpx
import numpy as np
import cv2
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field, asdict

from backend.ocr_cleaner import (
    clean_manga_ocr_text, enhance_ocr_text, smart_truecase,
    is_vertical_aspect, detect_bubble_orientation
)
from backend.voice_registry import voice_registry

# ==============================================================================
# 1. Bubble Node & Flow Graph (Roadmap Section 8)
# ==============================================================================

@dataclass
class BubbleNode:
    """
    Structured dialogue graph node representing a manga text element.
    Tracks reading order, geometric bounds, speaker attribution, and reading continuity.
    """
    id: int
    page: int
    panel_id: int
    text: str
    raw_text: str = ""
    bbox: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0]) # [ymin, xmin, ymax, xmax]
    speaker: str = "Narrator"
    speaker_confidence: float = 0.85
    speaker_method: str = "heuristic" # "tail_proximity", "conversational_turn", "lexical_context", "role_heuristic"
    order: int = 0
    text_type: str = "dialogue" # "dialogue", "narration", "sfx", "scene_text"
    confidence: float = 0.95
    tail_vector: Optional[List[float]] = None # [dx, dy] pointing from bubble centroid towards speaker
    tail_direction: Optional[str] = "none" # "bottom-left", "bottom-right", "bottom", "top-left", etc.
    is_continuation: bool = False
    parent_bubble_id: Optional[int] = None
    connected_to: List[int] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BubbleNode':
        clean_data = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**clean_data)


class BubbleFlowGraph:
    """
    Directed Dialogue Flow Graph for manga pages.
    Models reading continuity, conversational turns, and split dialogue sequences.
    """
    def __init__(self):
        self.nodes: Dict[int, BubbleNode] = {}
        self.edges: List[Dict[str, Any]] = []

    def add_node(self, node: BubbleNode):
        self.nodes[node.id] = node

    def add_edge(self, source_id: int, target_id: int, relation: str = "reading_flow"):
        """
        Adds directed edge between two bubble nodes.
        Relation types:
          - 'reading_flow': sequential order in reading direction
          - 'continuation': split dialogue phrase continuation (same speaker)
          - 'reply_to': conversational turn exchange (different speakers)
        """
        if source_id in self.nodes and target_id in self.nodes:
            self.edges.append({
                "source": source_id,
                "target": target_id,
                "relation": relation
            })
            if target_id not in self.nodes[source_id].connected_to:
                self.nodes[source_id].connected_to.append(target_id)

    def get_reading_sequence(self) -> List[BubbleNode]:
        """Returns all nodes sorted by reading order."""
        return sorted(self.nodes.values(), key=lambda n: n.order)

    def get_dialogue_chains(self) -> List[List[BubbleNode]]:
        """
        Identifies multi-bubble continuation chains.
        Returns grouped lists of BubbleNodes that belong to continuous utterances.
        """
        chains = []
        visited = set()

        for node in self.get_reading_sequence():
            if node.id in visited:
                continue

            current_chain = [node]
            visited.add(node.id)

            # Traverse continuation edges
            curr_id = node.id
            while True:
                next_in_chain = None
                for edge in self.edges:
                    if edge["source"] == curr_id and edge["relation"] == "continuation":
                        target_node = self.nodes.get(edge["target"])
                        if target_node and target_node.id not in visited:
                            next_in_chain = target_node
                            break

                if next_in_chain:
                    current_chain.append(next_in_chain)
                    visited.add(next_in_chain.id)
                    curr_id = next_in_chain.id
                else:
                    break

            chains.append(current_chain)

        return chains

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": [node.to_dict() for node in self.nodes.values()],
            "edges": self.edges,
            "total_bubbles": len(self.nodes)
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BubbleFlowGraph':
        graph = cls()
        for node_data in data.get("nodes", []):
            node = BubbleNode.from_dict(node_data)
            graph.add_node(node)
        for edge in data.get("edges", []):
            graph.add_edge(edge["source"], edge["target"], edge.get("relation", "reading_flow"))
        return graph


# ==============================================================================
# 2. OCR Cleanup Layer (Roadmap Section 7)
# ==============================================================================

class OCRCleanupLayer:
    """
    High-fidelity OCR Cleanup Layer supporting:
    1. Azure OpenAI / OpenAI zero-shot dialogue correction
    2. Deterministic high-precision offline regex & heuristic repair
    Corrects:
      - Missing spaces
      - Common manga OCR confusions (e.g. 'I1' -> 'll', '|' -> 'I', 'rn' -> 'm', 'vv' -> 'w')
      - Broken punctuation
      - Vertical ordering artifacts
    """
    SYSTEM_PROMPT = (
        "You are an expert manga dialogue editor and OCR correction specialist.\n"
        "Fix OCR mistakes. Preserve meaning. Do not rewrite.\n"
        "Correct:\n"
        "- Missing spaces (e.g. 'IAMHERE' -> 'I AM HERE')\n"
        "- OCR mistakes (e.g. 'I1' -> 'll', '|' -> 'I', 'vv' -> 'w', 'cIick' -> 'click', '0' -> 'O' in words)\n"
        "- Broken punctuation (e.g. '? !' -> '?!', ',,' -> ',', '... .' -> '...')\n"
        "- Vertical ordering issues\n"
        "Output ONLY the corrected text with no quotes, formatting, or extra commentary."
    )

    def __init__(self):
        # Azure OpenAI configuration
        self.azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/")
        self.azure_api_key = os.getenv("AZURE_OPENAI_API_KEY", "")
        self.azure_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o-mini")
        self.azure_api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")

        # Standard OpenAI / Ollama configuration
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.ollama_host = os.getenv("OLLAMA_HOST", "")

    def is_llm_available(self) -> bool:
        return bool((self.azure_endpoint and self.azure_api_key) or self.openai_api_key or self.ollama_host)

    def clean_text_offline(self, raw_text: str) -> str:
        """
        High-precision deterministic rule-based cleaner for offline zero-latency execution.
        """
        if not raw_text or not raw_text.strip():
            return ""

        text = raw_text.strip()

        # Step 0: Pre-clean character-level glyph confusions before word segmentation
        text = re.sub(r'\bc[I1]ick\b', 'click', text, flags=re.IGNORECASE)
        text = re.sub(r'\bvv([a-z]+)\b', r'w\1', text, flags=re.IGNORECASE)
        text = re.sub(r'([A-Za-z])[I|1]{2}\b', r'\1ll', text)
        text = re.sub(r'\b([A-Za-z]+)[I1]l\b', r'\1ll', text)
        text = re.sub(r'\b([A-Za-z]+)l[I1]\b', r'\1ll', text)

        # Step 1: Base manga OCR clean (spacing & symbol cleanup)
        text = clean_manga_ocr_text(text)

        # Step 2: Fix missing spaces in common smashed tokens (preserve casing)
        smashed_patterns = [
            (r'\bIAMHERE\b', 'I AM HERE'),
            (r'\bYOUCANNOT\b', 'YOU CANNOT'),
            (r'\bTHEREIS\b', 'THERE IS'),
            (r'\bWHATIS\b', 'WHAT IS'),
            (r'\bTHISIS\b', 'THIS IS'),
            (r'\bIWAS\b', 'I WAS'),
            (r'\bITWAS\b', 'IT WAS'),
            (r'\bHEWAS\b', 'HE WAS'),
            (r'\bSHEWAS\b', 'SHE WAS'),
            (r'\bDONOT\b', 'DO NOT'),
            (r'\bDIDNOT\b', 'DID NOT'),
            (r'\bWILLNOT\b', 'WILL NOT'),
            (r'\bIAM\b', 'I AM'),
            (r'\bIam\b', 'I am'),
            (r'\bIwill\b', 'I will'),
            (r'\bIhave\b', 'I have'),
            (r'\bIdo\b', 'I do'),
        ]
        for pattern, repl in smashed_patterns:
            text = re.sub(pattern, repl, text)

        # Standardize CAN NOT -> CANNOT if originally CANNOT
        text = re.sub(r'\bCAN\s+NOT\b', 'CANNOT', text)

        # Step 3: Manga-specific glyph confusions
        # 'I1' or 'l1' -> 'll' (e.g. 'wiI1' -> 'will', 'kiI1' -> 'kill', 'teI1' -> 'tell')
        text = re.sub(r'([A-Za-z])[I|1]{2}\b', r'\1ll', text)
        text = re.sub(r'\b([A-Za-z]+)[I1]l\b', r'\1ll', text)
        text = re.sub(r'\b([A-Za-z]+)l[I1]\b', r'\1ll', text)

        # 'rn' -> 'm' in common words
        rn_words = {
            "corne": "come", "darnn": "damn", "horne": "home", "ti-rne": "time",
            "frorn": "from", "the-rn": "them", "narne": "name", "becorne": "become"
        }
        for wrong, right in rn_words.items():
            text = re.sub(rf'\b{re.escape(wrong)}\b', right, text, flags=re.IGNORECASE)

        # 'vv' -> 'w' at start of words (handles optional segmentation space 'vv hat' -> 'what')
        text = re.sub(r'\bvv\s*([a-z]+)\b', r'w\1', text, flags=re.IGNORECASE)

        # 'cIick' -> 'click'
        text = re.sub(r'\bc[I1]ick\b', 'click', text, flags=re.IGNORECASE)

        # Zero inside words -> O
        text = re.sub(r'\b([A-Za-z]+)0([A-Za-z]+)\b', r'\1o\2', text)
        text = re.sub(r'\bG0\b', 'GO', text)
        text = re.sub(r'\bN0\b', 'NO', text)

        # Step 4: Punctuation normalization
        # Fix spaced punctuation: '? !' -> '?!', '! !' -> '!!', '... .' -> '...'
        text = re.sub(r'\?\s+!', '?!', text)
        text = re.sub(r'!\s+\?', '!?', text)
        text = re.sub(r'!\s+!', '!!', text)
        text = re.sub(r'\?\s+\?', '??', text)
        text = re.sub(r'\.{3,}\s+\.', '...', text)
        text = re.sub(r'\s+([,.:;?!])', r'\1', text)
        text = re.sub(r'([,.:;?!])\s*([,.:;?!])', r'\1\2', text)
        text = re.sub(r',+', ',', text)

        # Fix isolated pipes / vertical bars
        text = re.sub(r'(\s|^)\|(\s|$)', r'\1I\2', text)

        # Step 5: Capitalize sentence starts if complete sentence or multi-word phrase
        if len(text) >= 2 and text[0].islower() and not text.startswith("i'"):
            has_sentence_end = any(text.endswith(p) for p in ['.', '!', '?'])
            is_multi_word = len(text.split()) > 1
            if has_sentence_end or is_multi_word:
                text = text[0].upper() + text[1:]

        return text.strip()

    async def clean_text_llm(self, raw_text: str) -> str:
        """
        Cleans OCR text using Azure OpenAI or OpenAI API if configured.
        Falls back to deterministic offline cleaner on failure or if credentials missing.
        """
        if not raw_text or not raw_text.strip():
            return ""

        if not self.is_llm_available():
            return self.clean_text_offline(raw_text)

        # 1. Try Azure OpenAI
        if self.azure_endpoint and self.azure_api_key:
            url = f"{self.azure_endpoint}/openai/deployments/{self.azure_deployment}/chat/completions?api-version={self.azure_api_version}"
            headers = {
                "api-key": self.azure_api_key,
                "Content-Type": "application/json"
            }
            body = {
                "messages": [
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": raw_text}
                ],
                "temperature": 0.1,
                "max_tokens": 200
            }
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    resp = await client.post(url, headers=headers, json=body)
                    if resp.status_code == 200:
                        data = resp.json()
                        content = data["choices"][0]["message"]["content"].strip()
                        return content.strip('"\'')
            except Exception as e:
                print(f"[OCRCleanupLayer] Azure OpenAI error: {e}")

        # 2. Try Standard OpenAI
        if self.openai_api_key:
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.openai_api_key}",
                "Content-Type": "application/json"
            }
            body = {
                "model": self.openai_model,
                "messages": [
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": raw_text}
                ],
                "temperature": 0.1,
                "max_tokens": 200
            }
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    resp = await client.post(url, headers=headers, json=body)
                    if resp.status_code == 200:
                        data = resp.json()
                        content = data["choices"][0]["message"]["content"].strip()
                        return content.strip('"\'')
            except Exception as e:
                print(f"[OCRCleanupLayer] OpenAI API error: {e}")

        # Fallback to local heuristic repair
        return self.clean_text_offline(raw_text)

    def clean_text(self, raw_text: str) -> str:
        """Synchronous wrapper defaulting to high-precision offline cleanup."""
        return self.clean_text_offline(raw_text)


# ==============================================================================
# 3. Dialogue Reconstruction (Roadmap Section 6)
# ==============================================================================

class DialogueReconstructor:
    """
    Dialogue Reconstruction Engine:
    Fuses split dialogue fragments across multiple speech bubbles into coherent units.
    Example:
      Bubble A: 'I WILL'
      Bubble B: 'NEVER'
      Bubble C: 'FORGIVE YOU'
      -> 'I WILL NEVER FORGIVE YOU'
    """
    def __init__(self, ocr_cleaner: Optional[OCRCleanupLayer] = None):
        self.cleaner = ocr_cleaner or OCRCleanupLayer()

    def is_sentence_fragment(self, text: str) -> bool:
        """
        Determines if a bubble text is a fragment that logically continues.
        """
        if not text:
            return False
        t = text.strip()
        # Ends with explicit continuation symbols
        if t.endswith(("-", "...", "…", ",")):
            return True
        # Ends without terminal punctuation (. ! ?)
        if not any(t.endswith(p) for p in [".", "!", "?", '"', '”', "』", "」"]):
            # Short fragment or conjunction ending
            words = t.split()
            if len(words) <= 5:
                return True
            if any(t.lower().endswith(" " + c) for c in ["and", "but", "or", "so", "that", "because", "to", "with", "of", "for"]):
                return True
        return False

    def is_continuation_start(self, text: str) -> bool:
        """
        Checks if text starts with words or symbols suggesting continuation.
        """
        if not text:
            return False
        t = text.strip()
        if t.startswith(("...", "…", "-", "—")):
            return True
        if len(t) >= 1 and t[0].islower():
            return True
        first_word = t.split()[0].lower() if t.split() else ""
        if first_word in ["and", "but", "so", "or", "because", "to", "with", "for", "never", "always", "then"]:
            return True
        return False

    def reconstruct_bubbles(
        self,
        raw_bubbles: List[Dict[str, Any]],
        reading_direction: str = "rtl"
    ) -> Tuple[List[Dict[str, Any]], BubbleFlowGraph]:
        """
        Takes raw detected bubbles on a page and reconstructs multi-bubble dialogue sequences.
        Produces:
          1. Reconstructed dialogue units list
          2. Full BubbleFlowGraph with continuity edges
        """
        if not raw_bubbles:
            return [], BubbleFlowGraph()

        graph = BubbleFlowGraph()

        # Step 1: Initialize BubbleNodes in graph
        for idx, b in enumerate(raw_bubbles):
            bbox = b.get("bbox", [0.0, 0.0, 0.0, 0.0])
            raw_t = b.get("text", "")
            cleaned_t = self.cleaner.clean_text_offline(raw_t)
            node = BubbleNode(
                id=b.get("id", idx),
                page=b.get("page", 0),
                panel_id=b.get("panel_id", 0),
                text=cleaned_t,
                raw_text=raw_t,
                bbox=bbox,
                speaker=b.get("speaker", "Narrator"),
                speaker_confidence=b.get("speaker_confidence", 0.85),
                speaker_method=b.get("speaker_method", "heuristic"),
                order=idx,
                text_type=b.get("text_type", "dialogue"),
                confidence=b.get("confidence", 0.95),
                tail_vector=b.get("tail_vector"),
                tail_direction=b.get("tail_direction", "none"),
                metadata=b.get("metadata", {})
            )
            graph.add_node(node)

        # Step 2: Establish sequential reading flow edges
        bubble_ids = [b.get("id", idx) for idx, b in enumerate(raw_bubbles)]
        for i in range(len(bubble_ids) - 1):
            graph.add_edge(bubble_ids[i], bubble_ids[i + 1], relation="reading_flow")

        # Step 3: Multi-bubble dialogue fusion
        fused_items: List[Dict[str, Any]] = []
        skip_indices = set()

        for i in range(len(raw_bubbles)):
            if i in skip_indices:
                continue

            current_b = dict(raw_bubbles[i])
            curr_node = graph.nodes[current_b.get("id", i)]
            curr_text = curr_node.text
            curr_speaker = curr_node.speaker
            curr_panel = curr_node.panel_id
            curr_bbox = list(curr_node.bbox)
            fused_bubble_ids = [curr_node.id]

            # Look ahead for continuations
            j = i + 1
            while j < len(raw_bubbles):
                next_b = raw_bubbles[j]
                nxt_node = graph.nodes[next_b.get("id", j)]

                # Must share the same panel and speaker
                if nxt_node.panel_id != curr_panel:
                    break
                if nxt_node.speaker != curr_speaker:
                    break
                if nxt_node.text_type != curr_node.text_type:
                    break

                # Continuity criteria:
                # 1. Current is a fragment
                # 2. Next starts like a continuation
                # 3. Manga all-caps split clauses (e.g. "I WILL", "NEVER", "FORGIVE YOU")
                fragment_split = self.is_sentence_fragment(curr_text)
                cont_start = self.is_continuation_start(nxt_node.text)
                clause_split = (
                    len(curr_text.split()) <= 4 and
                    len(nxt_node.text.split()) <= 4 and
                    curr_node.text_type == "dialogue"
                )

                if fragment_split or cont_start or clause_split:
                    # Link continuation edge in graph
                    graph.add_edge(fused_bubble_ids[-1], nxt_node.id, relation="continuation")
                    nxt_node.is_continuation = True
                    nxt_node.parent_bubble_id = curr_node.id

                    # Merge text
                    if curr_text.endswith("-"):
                        clean_nxt = nxt_node.text.lstrip(".…- ").lstrip()
                        if clean_nxt:
                            clean_nxt = clean_nxt[0].lower() + clean_nxt[1:]
                        curr_text = f"{curr_text[:-1]}{clean_nxt}".strip()
                    elif curr_text.endswith("..."):
                        clean_curr = curr_text[:-3].rstrip()
                        clean_nxt = nxt_node.text.lstrip(".…- ").lstrip()
                        curr_text = f"{clean_curr} {clean_nxt}".strip()
                    else:
                        clean_curr = curr_text.rstrip("-… ").rstrip()
                        clean_nxt = nxt_node.text.lstrip(".…- ").lstrip()
                        curr_text = f"{clean_curr} {clean_nxt}".strip()
                    curr_node.text = self.cleaner.clean_text_offline(curr_text)

                    # Expand bounding box to enclose both
                    c_ymin, c_xmin, c_ymax, c_xmax = curr_bbox
                    n_ymin, n_xmin, n_ymax, n_xmax = nxt_node.bbox
                    curr_bbox = [
                        min(c_ymin, n_ymin),
                        min(c_xmin, n_xmin),
                        max(c_ymax, n_ymax),
                        max(c_xmax, n_xmax)
                    ]

                    fused_bubble_ids.append(nxt_node.id)
                    skip_indices.add(j)
                    j += 1
                else:
                    # Different utterance or turn
                    graph.add_edge(fused_bubble_ids[-1], nxt_node.id, relation="reply_to")
                    break

            # Create fused output item
            item = dict(current_b)
            item["text"] = curr_node.text
            item["bbox"] = curr_bbox
            item["speaker"] = curr_speaker
            item["speaker_confidence"] = curr_node.speaker_confidence
            item["speaker_method"] = curr_node.speaker_method
            item["fused_bubble_ids"] = fused_bubble_ids
            item["bubble_id"] = curr_node.id
            fused_items.append(item)

        return fused_items, graph


# ==============================================================================
# 4. Multi-Modal Speaker Identification (Roadmap Section 9)
# ==============================================================================

class SpeakerIdentifier:
    """
    Multi-modal Speaker Identification Engine:
    Determines speaker and confidence using:
      1. Bubble tail vector analysis
      2. Spatial proximity to character regions
      3. Previous dialogue turn-taking
      4. Conversation context (vocatives, catchphrases, cast profiles)
    Output:
      {"speaker": "Elma", "confidence": 0.92, "method": "tail_proximity"}
    """
    def __init__(self):
        pass

    def detect_bubble_tail_from_contour(
        self,
        contour: np.ndarray,
        bubble_bbox: Tuple[int, int, int, int]
    ) -> Dict[str, Any]:
        """
        Analyzes OpenCV contour geometry to detect bubble tails (speech pointer).
        Returns tail direction and unit vector.
        """
        bx, by, bw, bh = bubble_bbox
        cx = bx + (bw / 2.0)
        cy = by + (bh / 2.0)

        if len(contour) < 5:
            return {"has_tail": False, "direction": "none", "vector": [0.0, 0.0]}

        try:
            ellipse = cv2.fitEllipse(contour)
            (ecx, ecy), (e_ax1, e_ax2), angle = ellipse
            mean_radius = (e_ax1 + e_ax2) / 4.0

            # Find points with maximum protrusion outside fitted ellipse
            max_dist = 0.0
            tail_pt = None
            for pt in contour:
                px, py = pt[0][0], pt[0][1]
                dist = math.hypot(px - ecx, py - ecy)
                if dist > max_dist:
                    max_dist = dist
                    tail_pt = (px, py)

            # Protrusion threshold: tail must extend at least 15% past mean radius
            if tail_pt and max_dist > (mean_radius * 1.15):
                dx = tail_pt[0] - ecx
                dy = tail_pt[1] - ecy
                mag = math.hypot(dx, dy)
                if mag > 0:
                    ndx = round(dx / mag, 3)
                    ndy = round(dy / mag, 3)

                    # Map vector to compass direction
                    direction = self._vector_to_direction(ndx, ndy)
                    return {
                        "has_tail": True,
                        "direction": direction,
                        "vector": [ndx, ndy],
                        "tip": list(tail_pt),
                        "protrusion_ratio": round(max_dist / max(1.0, mean_radius), 3)
                    }
        except Exception:
            pass

        return {"has_tail": False, "direction": "none", "vector": [0.0, 0.0]}

    def _vector_to_direction(self, dx: float, dy: float) -> str:
        """Converts unit vector into compass direction string."""
        angle = math.degrees(math.atan2(dy, dx)) # -180 to 180 (0 is +x right, 90 is +y down)
        if 22.5 <= angle < 67.5:
            return "bottom-right"
        elif 67.5 <= angle < 112.5:
            return "bottom"
        elif 112.5 <= angle < 157.5:
            return "bottom-left"
        elif 157.5 <= angle or angle < -157.5:
            return "left"
        elif -157.5 <= angle < -112.5:
            return "top-left"
        elif -112.5 <= angle < -67.5:
            return "top"
        elif -67.5 <= angle < -22.5:
            return "top-right"
        else:
            return "right"

    def identify_speaker(
        self,
        text: str,
        prev_speaker: str = "Narrator",
        series_slug: str = "",
        text_type: str = "dialogue",
        bubble_bbox: Optional[List[float]] = None,
        tail_vector: Optional[List[float]] = None,
        tail_direction: Optional[str] = None,
        nearby_characters: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Determines the speaker with a confidence score (0.0 to 1.0) and reasoning method.
        """
        clean_text = text.strip()
        lower = clean_text.lower()

        # 1. Narration box / Title headers -> Narrator with high confidence
        if text_type in ["narration", "scene_text"]:
            return {
                "speaker": "Narrator",
                "confidence": 0.98,
                "method": "text_type",
                "rationale": "Identified as narration box"
            }

        # 2. SFX -> Scene SFX
        if text_type == "sfx":
            return {
                "speaker": "Narrator",
                "confidence": 0.95,
                "method": "text_type",
                "rationale": "Sound effect region"
            }

        # Load active characters for series
        if series_slug and series_slug != voice_registry.current_series_slug:
            voice_registry.load_characters(series_slug)
        active_chars = list(voice_registry.characters.keys())
        proto_name = next((c for c in active_chars if c in ["Protagonist", "Hero", "Elma", "Denji"] or "lead" in c.lower()), "Protagonist")
        heroine_name = next((c for c in active_chars if c in ["Heroine", "Female Lead", "Makima", "Power"] or "female" in c.lower()), "Heroine")
        rival_name = next((c for c in active_chars if c in ["Rival", "Warrior", "Antagonist", "Lord Edvan", "Aki Hayakawa"]), "Rival")

        # 3. Bubble tail pointing towards a character region
        if tail_vector and nearby_characters and bubble_bbox:
            bx, by, bw, bh = bubble_bbox
            bcx, bcy = bx + (bw / 2.0), by + (bh / 2.0)
            tdx, tdy = tail_vector

            best_char = None
            best_dot = -1.0
            for char in nearby_characters:
                c_name = char.get("name")
                c_bbox = char.get("bbox", [0, 0, 0, 0])
                ccx = c_bbox[1] + (c_bbox[3] / 2.0)
                ccy = c_bbox[0] + (c_bbox[2] / 2.0)
                # Vector from bubble to character
                v_char_x = ccx - bcx
                v_char_y = ccy - bcy
                c_mag = math.hypot(v_char_x, v_char_y)
                if c_mag > 0:
                    dot = (tdx * (v_char_x / c_mag)) + (tdy * (v_char_y / c_mag))
                    if dot > 0.70 and dot > best_dot:
                        best_dot = dot
                        best_char = c_name

            if best_char:
                return {
                    "speaker": best_char,
                    "confidence": round(min(0.96, 0.75 + best_dot * 0.2), 2),
                    "method": "tail_proximity",
                    "rationale": f"Bubble tail aligns with character {best_char} (dot={best_dot:.2f})"
                }

        # 4. Vocative expressions: "Hey [Name]!" -> Speaker is someone else
        for name in active_chars:
            if re.search(rf'\b{re.escape(name)}\b', clean_text, re.IGNORECASE):
                # Speaker is addressing 'name', so speaker is not 'name'
                alt_speaker = heroine_name if name == proto_name else proto_name
                if prev_speaker and prev_speaker != name:
                    alt_speaker = prev_speaker
                return {
                    "speaker": alt_speaker,
                    "confidence": 0.91,
                    "method": "vocative_context",
                    "rationale": f"Dialogue directly addresses {name}"
                }

        # 5. Series-specific contextual matching (High confidence)
        # Exiled Heavy Knight rules
        if "exiled" in series_slug.lower() or "heavy_knight" in series_slug.lower():
            if (clean_text.startswith("(") and clean_text.endswith(")")) or any(k in lower for k in [
                "magic world", "my past life", "previous life", "game setting", "skill tree", "status",
                "favorite class", "online game", "vr supported", "vrmmo", "heavy knight"
            ]):
                return {
                    "speaker": "Elma",
                    "confidence": 0.94,
                    "method": "lexical_context",
                    "rationale": "Elma gaming monologue or class knowledge"
                }

            if any(w in lower for w in [
                "betrayed my expectations", "bring nothing but shame", "don't let me see your face",
                "cut your head off", "successor of the edvan", "weakling", "strip you", "banished",
                "leave this estate", "how dare", "insolent", "disgrace", "faulty class"
            ]):
                return {
                    "speaker": "Lord Edvan",
                    "confidence": 0.95,
                    "method": "lexical_context",
                    "rationale": "Lord Edvan authority decree"
                }

            if any(w in lower for w in ["baptism", "decree of the gods", "perform the baptism", "o divine light", "reveal unto us"]):
                return {
                    "speaker": "Priest",
                    "confidence": 0.93,
                    "method": "lexical_context",
                    "rationale": "Priest baptism ritual dialogue"
                }

        # Chainsaw Man rules
        if "chainsaw" in series_slug.lower():
            if any(k in lower for k in ["denji-kun", "good dog", "good boy", "listen to me", "my pet"]):
                return {"speaker": "Makima", "confidence": 0.94, "method": "lexical_context", "rationale": "Makima command to Denji"}
            if any(k in lower for k in ["woof", "bark", "whimper"]):
                return {"speaker": "Pochita", "confidence": 0.96, "method": "lexical_context", "rationale": "Pochita barking"}
            if any(k in lower for k in ["blood", "bow before me", "tis my", "meowzy", "nobel prize"]):
                return {"speaker": "Power", "confidence": 0.93, "method": "lexical_context", "rationale": "Power blood devil speech"}
            if any(k in lower for k in ["gun devil", "kon", "fox devil", "curse devil"]):
                return {"speaker": "Aki Hayakawa", "confidence": 0.92, "method": "lexical_context", "rationale": "Aki Hayakawa contract call"}

        # 6. Generic conversational turn alternation
        if prev_speaker == proto_name and heroine_name in active_chars:
            return {
                "speaker": heroine_name,
                "confidence": 0.82,
                "method": "conversational_turn",
                "rationale": f"Dialogue turn exchange following {prev_speaker}"
            }
        elif prev_speaker == heroine_name:
            return {
                "speaker": proto_name,
                "confidence": 0.82,
                "method": "conversational_turn",
                "rationale": f"Dialogue turn exchange following {prev_speaker}"
            }
        elif prev_speaker == rival_name:
            return {
                "speaker": proto_name,
                "confidence": 0.80,
                "method": "conversational_turn",
                "rationale": f"Dialogue turn exchange following {prev_speaker}"
            }

        # 7. Long descriptive text -> Narrator
        if len(clean_text.split()) > 16 and not any(p in clean_text for p in ['"', "'", "!", "?"]):
            return {
                "speaker": "Narrator",
                "confidence": 0.88,
                "method": "text_length_narrative",
                "rationale": "Long exposition without dialogue punctuation"
            }

        # 8. Fallback to previous speaker or default hero
        fallback_spk = prev_speaker if prev_speaker and prev_speaker != "Narrator" else proto_name
        return {
            "speaker": fallback_spk,
            "confidence": 0.75,
            "method": "default_cast",
            "rationale": "Contextual continuation of active scene speaker"
        }


# Singleton instances for application-wide use
ocr_cleanup_layer = OCRCleanupLayer()
dialogue_reconstructor = DialogueReconstructor(ocr_cleaner=ocr_cleanup_layer)
speaker_identifier = SpeakerIdentifier()
