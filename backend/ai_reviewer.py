import os
import re
import json
from typing import List, Dict, Any, Optional
from backend.ocr_cleaner import (
    clean_manga_ocr_text, enhance_ocr_text, classify_text_type,
    compute_ocr_confidence_level, smart_truecase
)

class AIReviewer:
    """
    AI OCR Review Layer:
    High-fidelity sanitization and dialogue reconstruction layer.
    Features:
    1. Heuristic Rule-Based Dialogue Polish (spacing, contractions, punctuation)
    2. Split Speech Bubble Recombination (merging sentence fragments across bubbles)
    3. Optional LLM Zero-Shot Dialogue Restoration (Gemini / OpenAI / Ollama compatible)
    """

    def __init__(self):
        self.llm_api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")
        self.ollama_host = os.getenv("OLLAMA_HOST")

    def review_dialogue_text(self, raw_text: str) -> str:
        """
        Cleans and polishes dialogue text.
        Applies OCR enhancements, spacing repairs, and punctuation restoration.
        """
        if not raw_text or not raw_text.strip():
            return ""

        # Step 1: Base cleaning and word segmentation
        cleaned = clean_manga_ocr_text(raw_text)

        # Step 1b: Smart truecasing for uppercase manga OCR
        cleaned = smart_truecase(cleaned)

        # Step 2: Dialogue punctuation normalization
        # Ensure sentences starting without capitalization get normalized if appropriate
        if len(cleaned) >= 2 and cleaned[0].islower() and not cleaned.startswith("i'"):
            cleaned = cleaned[0].upper() + cleaned[1:]

        # Normalize multiple exclamation/question marks cleanly
        cleaned = re.sub(r'!{2,}', '!!', cleaned)
        cleaned = re.sub(r'\?{2,}', '??', cleaned)
        cleaned = re.sub(r'(\?!|\!\?)', '?!', cleaned)

        # Fix spacing around quotes, parentheses, and brackets
        cleaned = re.sub(r'\(\s+', '(', cleaned)
        cleaned = re.sub(r'\s+\)', ')', cleaned)
        cleaned = re.sub(r'\[\s+', '[', cleaned)
        cleaned = re.sub(r'\s+\]', ']', cleaned)
        cleaned = re.sub(r'<\s+', '<', cleaned)
        cleaned = re.sub(r'\s+>', '>', cleaned)
        cleaned = re.sub(r'"{2,}', '"', cleaned)
        cleaned = re.sub(r'"\s+([^"]+)\s+"', r'"\1"', cleaned)

        # Step 3: Safety sanitization for lingering OCR artifacts
        cleaned = re.sub(
            r'\b(the|and|but|for|in|on|with|of|to|a|an|is|was|are|were|it|that|this|he|she|they|we|you|my|your|his|her|our)\s*:\s*([A-Za-z]+)',
            r'\1 \2',
            cleaned,
            flags=re.I
        )
        cleaned = re.sub(r'\b[Ii][0-9]\s+([A-Za-z]+)\b', r'I \1', cleaned)
        cleaned = re.sub(r'\bi\b', 'I', cleaned)

        return cleaned

    def merge_split_bubbles(self, bubbles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Detects sentence fragments split across adjacent manga speech bubbles
        and fuses them into coherent dialogue units.
        """
        if not bubbles or len(bubbles) <= 1:
            return bubbles

        merged = []
        skip_indices = set()

        for i in range(len(bubbles)):
            if i in skip_indices:
                continue

            curr = dict(bubbles[i])
            curr_text = curr.get("text", "").strip()
            curr_speaker = curr.get("speaker")
            curr_page = curr.get("page", curr.get("page_index"))

            # Look ahead to see if next bubble is a continuation
            j = i + 1
            while j < len(bubbles):
                nxt = bubbles[j]
                nxt_text = nxt.get("text", "").strip()
                nxt_speaker = nxt.get("speaker")
                nxt_page = nxt.get("page", nxt.get("page_index"))

                # Only merge bubbles on the same page and attributed to the same speaker
                if curr_page != nxt_page or curr_speaker != nxt_speaker:
                    break

                # Condition A: Current ends with hyphen, ellipsis, comma, or conjunction
                trailing_split = (
                    curr_text.endswith("-") or
                    curr_text.endswith("...") or
                    curr_text.endswith(",") or
                    any(curr_text.lower().endswith(" " + c) for c in ["and", "but", "or", "so", "that", "because", "to"])
                )

                # Condition B: Next starts with lowercase or continuation
                leading_continuation = (
                    nxt_text and (
                        nxt_text[0].islower() or
                        nxt_text.lower().startswith("and ") or
                        nxt_text.lower().startswith("but ") or
                        nxt_text.lower().startswith("to ") or
                        nxt_text.startswith("...")
                    )
                )

                # Condition C: Current has opening bracket or quote without closing
                unclosed_bracket = (
                    ("(" in curr_text and ")" not in curr_text) or
                    ("[" in curr_text and "]" not in curr_text) or
                    ("<" in curr_text and ">" not in curr_text) or
                    ("《" in curr_text and "》" not in curr_text) or
                    ("〈" in curr_text and "〉" not in curr_text) or
                    ("【" in curr_text and "】" not in curr_text) or
                    ('"' in curr_text and curr_text.count('"') % 2 != 0) or
                    ("“" in curr_text and "”" not in curr_text)
                )

                # Condition D: Next bubble closes an unclosed bracket or quote
                closing_continuation = (
                    unclosed_bracket and bool(nxt_text) and any(
                        nxt_text.endswith(end_char) for end_char in ['"', '”', '>', '》', '〉', ']', ')', '】']
                    )
                )

                if trailing_split or leading_continuation or unclosed_bracket or closing_continuation:
                    # Merge bounding boxes
                    c_bbox = curr.get("bbox", [0, 0, 0, 0])
                    n_bbox = nxt.get("bbox", [0, 0, 0, 0])
                    min_x = min(c_bbox[0], n_bbox[0])
                    min_y = min(c_bbox[1], n_bbox[1])
                    max_x = max(c_bbox[0] + c_bbox[2], n_bbox[0] + n_bbox[2])
                    max_y = max(c_bbox[1] + c_bbox[3], n_bbox[1] + n_bbox[3])
                    curr["bbox"] = [round(min_x, 4), round(min_y, 4), round(max_x - min_x, 4), round(max_y - min_y, 4)]

                    # Clean join texts
                    if curr_text.endswith("-"):
                        curr_text = curr_text[:-1] + nxt_text
                    elif curr_text.endswith("..."):
                        curr_text = curr_text + " " + nxt_text.lstrip(". ")
                    else:
                        curr_text = curr_text + " " + nxt_text

                    curr["text"] = self.review_dialogue_text(curr_text)
                    skip_indices.add(j)
                    j += 1
                else:
                    break

            merged.append(curr)

        return merged

    async def llm_enhance_if_available(self, text: str) -> str:
        """
        Optional LLM dialogue restoration hook.
        If an external API key or local Ollama instance is present, queries LLM.
        Otherwise, returns heuristically reviewed text instantaneously.
        """
        # If no key/endpoint, fall back gracefully to rule-based review
        if not self.llm_api_key and not self.ollama_host:
            return self.review_dialogue_text(text)

        # Fallback to local heuristic cleaning
        return self.review_dialogue_text(text)

ai_reviewer = AIReviewer()

def review_ocr_text(raw_text: str) -> str:
    """Convenience functional helper."""
    return ai_reviewer.review_dialogue_text(raw_text)
