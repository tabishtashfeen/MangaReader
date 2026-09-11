import os
import re
import sys
import json
import math
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from backend.config import AUDIO_DIR, SERIES_DIR, find_chapter_dir, get_series_collection, get_active_series, get_series_audio_dir
from backend.voice_registry import voice_registry
from backend.ocr_cleaner import (
    clean_manga_ocr_text, is_likely_sfx_or_noise, is_credits_or_metadata,
    detect_bubble_orientation, reconstruct_vertical_lines,
    classify_text_type, compute_ocr_confidence_level,
    smart_truecase, normalize_text_for_tts
)
from backend.ai_reviewer import ai_reviewer

# Lazy load RapidOCR
_ocr_engine = None

def get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _ocr_engine = RapidOCR(use_cls=False)
            print("[SpeechEngine] RapidOCR initialized successfully on-device with upright comic text handling (use_cls=False).")
        except Exception as e:
            print(f"[SpeechEngine] RapidOCR initialization note: {e}")
            _ocr_engine = False
    return _ocr_engine if _ocr_engine is not False else None


class SpeechEngine:
    def __init__(self):
        pass

    def attribute_speaker(self, text: str, prev_speaker: str = "Narrator", series_slug: str = "", text_type: str = "dialogue") -> str:
        """
        Intelligently infers who is speaking based on lexical clues, tone, text type, and active character roles.
        Supports both generic manga dialogues and series-specific cast configurations.
        """
        if text_type in ["narration", "scene_text"]:
            return "Narrator"

        clean_text = text.strip()
        upper = clean_text.upper()
        lower = clean_text.lower()

        # Title or chapter header
        if upper in ["HEAVY KNIGHT", "THE EXILED REINCARNATED HEAVY KNIGHT", "DIVINE BLESSING CEREMONY"]:
            return "Narrator"

        # 1. Series-specific rules for Exiled Heavy Knight
        if "exiled" in series_slug.lower() or "heavy_knight" in series_slug.lower():
            # Elma first-person inner monologue or gaming knowledge
            if (clean_text.startswith("(") and clean_text.endswith(")")) or any(k in lower for k in [
                "magic world", "my past life", "previous life", "game setting", "skill tree", "synergy", "status",
                "whenever i saw", "i, as the heir", "i feel a strange sense", "deja vu", "crap, i mix up",
                "bad feeling i had", "i did it, father", "favorite class", "online game", "vr supported", "vrmmo"
            ]):
                return "Elma"

            if any(k in lower for k in ["bastard of a father", "heartless", "lost everything", "my home", "my family", "i still have", "watch me", "unrivaled"]):
                return "Elma"

            if any(w in lower for w in [
                "betrayed my expectations", "bring nothing but shame", "don't let me see your face",
                "cut your head off", "successor of the edvan", "weakling", "strip you", "banished",
                "leave this estate", "how dare", "insolent", "disgrace", "faulty class", "what a faulty",
                "will bestow a powerful", "you are my child"
            ]):
                return "Lord Edvan"

            if any(w in lower for w in [
                "baptism", "decree of the gods", "perform the baptism", "provide you a class", "o divine light",
                "reveal unto us", "pedestal", "sacred"
            ]):
                return "Priest"

            if "elma sama" in lower or "elma-sama" in lower or "robbed your talent" in lower:
                return "Maris"

            if "heavy knight" in lower:
                if any(k in lower for k in ["disgrace", "coward", "trash", "fool", "unforgivable", "useless", "faulty", "hell does"]):
                    return "Lord Edvan"
                return "Elma"

            if any(w in lower for w in ["guild", "quest", "dungeon", "receptionist", "adventurer", "rank", "commission"]):
                return "Adventurer Guildmaster"

            if len(clean_text.split()) > 16 and not any(p in clean_text for p in ['"', "'", "!", "?"]):
                return "Narrator"

            return prev_speaker or "Narrator"

        # 2. Generic Speaker Attribution for any manga series
        if series_slug and series_slug != voice_registry.current_series_slug:
            voice_registry.load_characters(series_slug)
        active_chars = list(voice_registry.characters.keys())
        proto_name = next((c for c in active_chars if c in ["Protagonist", "Hero"] or "lead" in c.lower()), "Protagonist")
        heroine_name = next((c for c in active_chars if c in ["Heroine", "Female Lead"] or "female" in c.lower()), "Heroine")
        rival_name = next((c for c in active_chars if c in ["Rival", "Warrior", "Antagonist"]), "Rival")
        elder_name = next((c for c in active_chars if c in ["Elder", "Mentor", "Master"]), "Elder")
        narrator_name = next((c for c in active_chars if "narrator" in c.lower()), "Narrator")

        # Long descriptive sentences without quotes or exclamations -> Narrator
        if len(text.split()) > 16 and not any(p in text for p in ['"', "'", "!", "?"]):
            return narrator_name

        # Scene transitions or chapter headers
        if any(lower.startswith(prefix) for prefix in ["meanwhile", "at that time", "chapter", "episode", "the next day", "years later", "in the year"]):
            return narrator_name

        # Internal monologue (in parentheses or brackets) -> Protagonist thoughts
        if (text.startswith("(") and text.endswith(")")) or (text.startswith("[") and text.endswith("]")):
            return proto_name

        # Hero internal thoughts / determination
        if any(k in lower for k in ["i will", "i must", "my power", "my strength", "my past", "i can't give up", "i have to", "my choice"]):
            return proto_name

        # Aggressive shouting / antagonist decrees
        if any(w in lower for w in ["bastard", "die!", "fool", "kill him", "weakling", "insolent", "curse you", "useless trash", "kneel"]):
            return rival_name if rival_name in active_chars else proto_name

        # Elder / Mentor / Authority
        if any(w in lower for w in ["young man", "young lady", "listen carefully", "remember this", "in my youth", "my disciple", "heed my words"]):
            return elder_name if elder_name in active_chars else narrator_name

        # Female speech indicators
        if any(w in lower for w in ["big brother", "onii-chan", "oppa", "darling", "he's so", "my prince", "lady", "sister"]):
            return heroine_name if heroine_name in active_chars else proto_name

        # Direct name vocative: "Hey [Name]!" means speaker is NOT [Name]
        for name in active_chars:
            if re.search(rf'\b{re.escape(name)}\b', text, re.IGNORECASE):
                if name == proto_name:
                    return heroine_name if prev_speaker != heroine_name else rival_name
                return proto_name

        # Conversational alternation
        if prev_speaker == proto_name and heroine_name in active_chars:
            return heroine_name
        elif prev_speaker == heroine_name:
            return proto_name
        elif prev_speaker == rival_name:
            return proto_name

        return prev_speaker or narrator_name

    def cluster_ocr_boxes_into_bubbles(self, ocr_results: List[Any], img_w: int, img_h: int, reading_direction: str = "rtl") -> List[Dict[str, Any]]:
        """
        Advanced Two-Tier Column-Aware Dialogue & Speech Bubble Engine:
        1. Token Pre-Cleaning: Fixes OCR confusions (NMY -> IN MY, ASI -> AS, etc.) & glyph artifacts.
        2. Phase 1 (Column Stacking): Formulates strict vertical columns based on high X-overlap (>=35%),
           vertical adjacency (<=45px), and width consistency (<=2.8x).
        3. Phase 2 (Scene Banner Isolation): Wide art logos/scene banners (>=35% page width) remain standalone
           and are never merged into dialogue bubbles.
        4. Phase 3 (Multi-Column Bubble Grouping): Merges side-by-side columns ONLY within the same compact
           speech bubble (gap <= 30px, vertical overlap >= 40%, combined width <= 45% page width).
        5. Phase 4 (Intra-Bubble Ordering): Sorts columns RTL or LTR, lines top-to-bottom.
        6. Phase 5 (Page Reading Order): Band-based Top-to-Bottom, Right-to-Left (Manga) or Left-to-Right (Manhua).
        """
        if not ocr_results:
            return []

        raw_items = []
        for item in ocr_results:
            box, text, score = item[0], item[1], item[2]
            clean_text = clean_manga_ocr_text(text.strip())
            if score < 0.40 or len(clean_text) < 1 or (len(clean_text) <= 3 and clean_text.isdigit()):
                continue
            if is_likely_sfx_or_noise(clean_text) or is_credits_or_metadata(clean_text):
                continue
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            xmin, xmax = min(xs), max(xs)
            ymin, ymax = min(ys), max(ys)
            w = max(1.0, xmax - xmin)
            h = max(1.0, ymax - ymin)
            orientation = detect_bubble_orientation(xmin, ymin, xmax, ymax, text=clean_text)
            is_banner = (w >= img_w * 0.35 and w / h >= 4.0) or (w / h >= 7.0 and w >= 150)

            raw_items.append({
                "xmin": xmin, "xmax": xmax,
                "ymin": ymin, "ymax": ymax,
                "w": w, "h": h,
                "cx": (xmin + xmax) / 2.0,
                "cy": (ymin + ymax) / 2.0,
                "text": clean_text,
                "score": float(score),
                "orientation": orientation,
                "is_banner": is_banner
            })

        if not raw_items:
            return []

        # Sort lines top-to-bottom first
        raw_items.sort(key=lambda it: (it["ymin"], it["xmin"]))

        # Phase 1: Group vertically adjacent lines into strict columns
        columns = []
        for item in raw_items:
            if item["is_banner"]:
                columns.append({
                    "xmin": item["xmin"], "xmax": item["xmax"],
                    "ymin": item["ymin"], "ymax": item["ymax"],
                    "items": [item],
                    "orientation": item["orientation"],
                    "is_banner": True
                })
                continue

            best_col = None
            best_dist = float("inf")
            for col in columns:
                if col.get("is_banner"):
                    continue
                col_w = col["xmax"] - col["xmin"]
                x_overlap = max(0, min(item["xmax"], col["xmax"]) - max(item["xmin"], col["xmin"]))
                x_overlap_ratio = x_overlap / min(item["w"], col_w)
                y_dist = min(abs(item["ymin"] - col["ymax"]), abs(col["ymin"] - item["ymax"]))
                width_ratio = max(item["w"], col_w) / max(1.0, min(item["w"], col_w))

                # Lines belong to same vertical column if x_overlap is high and vertical gap is small
                if x_overlap_ratio >= 0.35 and y_dist <= 45 and width_ratio <= 2.8:
                    if y_dist < best_dist:
                        best_dist = y_dist
                        best_col = col

            if best_col is not None:
                best_col["xmin"] = min(best_col["xmin"], item["xmin"])
                best_col["xmax"] = max(best_col["xmax"], item["xmax"])
                best_col["ymin"] = min(best_col["ymin"], item["ymin"])
                best_col["ymax"] = max(best_col["ymax"], item["ymax"])
                best_col["items"].append(item)
            else:
                columns.append({
                    "xmin": item["xmin"], "xmax": item["xmax"],
                    "ymin": item["ymin"], "ymax": item["ymax"],
                    "items": [item],
                    "orientation": item["orientation"],
                    "is_banner": False
                })

        # Phase 2: Group adjacent columns into multi-column speech bubbles
        max_bubble_w = img_w * 0.45
        bubbles = []
        merged_col_indices = set()

        for i in range(len(columns)):
            if i in merged_col_indices:
                continue
            c1 = columns[i]
            if c1.get("is_banner"):
                bubbles.append([c1])
                continue

            cluster_cols = [c1]
            for j in range(i + 1, len(columns)):
                if j in merged_col_indices:
                    continue
                c2 = columns[j]
                if c2.get("is_banner"):
                    continue

                x_dist = min(abs(c1["xmin"] - c2["xmax"]), abs(c2["xmin"] - c1["xmax"]))
                y_overlap = max(0, min(c1["ymax"], c2["ymax"]) - max(c1["ymin"], c2["ymin"]))
                min_h = min(c1["ymax"] - c1["ymin"], c2["ymax"] - c2["ymin"])
                comb_w = max(c1["xmax"], c2["xmax"]) - min(c1["xmin"], c2["xmin"])

                # Must be spatially adjacent side-by-side columns within same compact bubble
                if x_dist <= 30 and min_h > 0 and (y_overlap / min_h) >= 0.40 and comb_w <= max_bubble_w:
                    cluster_cols.append(c2)
                    merged_col_indices.add(j)

            bubbles.append(cluster_cols)

        # Phase 3: Intra-bubble line ordering & text reconstruction
        final_clusters = []
        for b in bubbles:
            all_items = []
            for col in b:
                all_items.extend(col["items"])

            # Sort columns inside multi-column bubble
            if reading_direction == "rtl":
                b.sort(key=lambda col: -col["xmin"])  # Rightmost column first
            else:
                b.sort(key=lambda col: col["xmin"])   # Leftmost column first

            lines = []
            for col in b:
                col["items"].sort(key=lambda it: it["ymin"])
                lines.extend([it["text"] for it in col["items"]])

            reconstructed_text = " ".join(lines)
            cleaned_text = ai_reviewer.review_dialogue_text(reconstructed_text)

            # Skip noise, empty text, or credits/metadata
            if is_likely_sfx_or_noise(cleaned_text) or is_credits_or_metadata(cleaned_text) or len(cleaned_text.strip()) < 2:
                continue

            c_xmin = min(it["xmin"] for it in all_items)
            c_xmax = max(it["xmax"] for it in all_items)
            c_ymin = min(it["ymin"] for it in all_items)
            c_ymax = max(it["ymax"] for it in all_items)
            avg_score = sum(it["score"] for it in all_items) / len(all_items) if all_items else 0.9
            conf_level, conf_color = compute_ocr_confidence_level(avg_score)
            text_type = "scene_text" if b[0].get("is_banner") else classify_text_type(cleaned_text)

            final_clusters.append({
                "xmin": c_xmin, "xmax": c_xmax,
                "ymin": c_ymin, "ymax": c_ymax,
                "cx": (c_xmin + c_xmax) / 2.0,
                "cy": (c_ymin + c_ymax) / 2.0,
                "text": cleaned_text,
                "confidence": round(avg_score, 3),
                "confidence_level": conf_level,
                "confidence_color": conf_color,
                "text_type": text_type,
                "orientation": "vertical" if (c_ymax - c_ymin) >= (c_xmax - c_xmin) * 1.25 else "horizontal"
            })

        # Phase 4: Reading Order Reconstruction based on Manga (RTL) vs Manhua (LTR):
        row_height = img_h * 0.20
        if reading_direction == "ltr":
            final_clusters.sort(key=lambda c: (math.floor(c["cy"] / row_height), c["cx"]))
        else:
            final_clusters.sort(key=lambda c: (math.floor(c["cy"] / row_height), -c["cx"]))

        # Phase 5: Merge dangling connector words into adjacent bubbles
        merged_clusters = []
        idx = 0
        while idx < len(final_clusters):
            curr = final_clusters[idx]
            words = curr["text"].strip().split()
            if len(words) == 1 and words[0].upper() in {"BUT", "AND", "SO", "YET", "HOWEVER", "THEN", "OR"}:
                if idx + 1 < len(final_clusters):
                    nxt = final_clusters[idx + 1]
                    nxt["text"] = f"{words[0]} {nxt['text']}"
                    nxt["xmin"] = min(curr["xmin"], nxt["xmin"])
                    nxt["ymin"] = min(curr["ymin"], nxt["ymin"])
                    nxt["xmax"] = max(curr["xmax"], nxt["xmax"])
                    nxt["ymax"] = max(curr["ymax"], nxt["ymax"])
                    idx += 1
                    continue
            merged_clusters.append(curr)
            idx += 1

        # Phase 6: Format normalized coordinates (0.0 to 1.0) for frontend stage
        formatted_bubbles = []
        for c in merged_clusters:
            nx = round(c["xmin"] / img_w, 4)
            ny = round(c["ymin"] / img_h, 4)
            nw = round((c["xmax"] - c["xmin"]) / img_w, 4)
            nh = round((c["ymax"] - c["ymin"]) / img_h, 4)
            pw = min(1.0, max(0.40, nw * 2.2))
            ph = min(1.0, max(0.35, nh * 2.2))
            px = max(0.0, min(1.0 - pw, nx - (pw - nw) / 2.0))
            py = max(0.0, min(1.0 - ph, ny - (ph - nh) / 2.0))
            formatted_bubbles.append({
                "bbox": [nx, ny, nw, nh],
                "panel_bbox": [round(px, 4), round(py, 4), round(pw, 4), round(ph, 4)],
                "text": c["text"],
                "confidence": c["confidence"],
                "confidence_level": c["confidence_level"],
                "confidence_color": c["confidence_color"],
                "text_type": c["text_type"],
                "orientation": c["orientation"]
            })

        return formatted_bubbles

    async def generate_timeline_for_chapter(self, slug: str, force_rebuild: bool = False, force_audio: bool = False, progress_callback = None) -> Dict[str, Any]:
        """
        Scans pages, runs RapidOCR or canonical dialogue extraction,
        applies AI OCR Review & reading order reconstruction,
        assigns persistent voices, detects emotion, and synthesizes audio timeline.
        """
        chapter_dir = find_chapter_dir(slug)
        if not chapter_dir or not chapter_dir.exists():
            raise FileNotFoundError(f"Chapter directory not found for {slug}")

        timeline_path = chapter_dir / "timeline.json"

        if not force_rebuild and timeline_path.exists():
            try:
                with open(timeline_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        chapter_meta_file = chapter_dir / "chapter.json"
        if not chapter_meta_file.exists():
            raise FileNotFoundError(f"Chapter meta not found for {slug}")

        with open(chapter_meta_file, "r", encoding="utf-8") as f:
            meta = json.load(f)

        pages = meta.get("pages", [])
        print(f"[SpeechEngine] Processing chapter {slug} ({len(pages)} pages)...")

        # Resolve series slug to store generated audio inside the series folder
        series_slug = None
        if chapter_dir.parent.name == "chapters":
            series_slug = chapter_dir.parent.parent.name
        if not series_slug:
            for s in get_series_collection():
                s_slug = s.get("slug", "")
                if s_slug and (s_slug in slug or slug.startswith(s_slug)):
                    series_slug = s_slug
                    break
        if not series_slug:
            active = get_active_series()
            series_slug = active.get("slug") if active else None

        # Determine series reading direction (manga -> rtl, manhua/manhwa -> ltr)
        reading_dir = "rtl"
        for s in get_series_collection():
            s_slug = s.get("slug", "")
            if s_slug and (s_slug in slug or slug.startswith(s_slug)):
                if s.get("reading_direction"):
                    reading_dir = s.get("reading_direction")
                elif s.get("type") in ["manhua", "manhwa", "webtoon"]:
                    reading_dir = "ltr"
                break

        dialogue_queue = []
        current_speaker = "Narrator"

        # Full on-device RapidOCR extraction with AI Review Layer
        ocr = get_ocr_engine()
        for p in pages:
            page_idx = p["index"]
            page_path = chapter_dir / "pages" / p["filename"]
            pw = p.get("width", 800)
            ph = p.get("height", 1200)

            if ocr and page_path.exists():
                try:
                    results, _ = ocr(str(page_path))
                    if results:
                        bubbles = self.cluster_ocr_boxes_into_bubbles(results, pw, ph, reading_direction=reading_dir)
                        page_items = []
                        for b in bubbles:
                            if is_credits_or_metadata(b["text"]) or b.get("text_type") == "credits":
                                continue
                            current_speaker = self.attribute_speaker(
                                b["text"],
                                current_speaker,
                                series_slug=slug,
                                text_type=b.get("text_type", "dialogue")
                            )
                            page_items.append({
                                "page": page_idx,
                                "panel_bbox": b["panel_bbox"],
                                "bbox": b["bbox"],
                                "speaker": current_speaker,
                                "text": b["text"],
                                "confidence": b.get("confidence", 0.95),
                                "confidence_level": b.get("confidence_level", "high"),
                                "confidence_color": b.get("confidence_color", "#10b981"),
                                "text_type": b.get("text_type", "dialogue"),
                                "orientation": b.get("orientation", "horizontal")
                            })

                        # Apply AI Review split speech bubble merger
                        merged_page_items = ai_reviewer.merge_split_bubbles(page_items)
                        dialogue_queue.extend(merged_page_items)
                except Exception as e:
                    print(f"[SpeechEngine] OCR issue on page {page_idx}: {e}")

        # Fallback pacing if no text detected
        if not dialogue_queue:
            for p in pages:
                dialogue_queue.append({
                    "page": p["index"],
                    "panel_bbox": [0.05, 0.05, 0.9, 0.9],
                    "bbox": [0.15, 0.75, 0.7, 0.18],
                    "speaker": "Narrator",
                    "text": f"Chapter page {p['index']}.",
                    "confidence": 0.99,
                    "confidence_level": "high",
                    "confidence_color": "#10b981",
                    "text_type": "narration"
                })

        # Synthesize voices in parallel batches with emotion SSML
        print(f"[SpeechEngine] Synthesizing {len(dialogue_queue)} dialogue lines for {slug}...")
        timeline_items = []

        async def process_item(idx, item):
            bubble_id = f"{slug}_p{item['page']:02d}_b{idx+1:02d}"
            speaker = item["speaker"]
            text = item["text"]

            # Emotion & Azure style detection
            emo_data = voice_registry.detect_emotion(text, speaker)

            try:
                audio_file = await voice_registry.synthesize_text(text, speaker, humanize=True, series_slug=series_slug, force=force_audio)
                words = len(text.split())
                duration = max(1.2, words * 0.42 + 0.6)
                if SERIES_DIR in audio_file.parents:
                    rel_path = audio_file.relative_to(SERIES_DIR).as_posix()
                    audio_url = f"/api/static/series/{rel_path}"
                else:
                    audio_url = f"/api/static/audio/{audio_file.name}"
            except Exception as e:
                print(f"[SpeechEngine] Audio generation warning for line {idx+1}: {e}")
                audio_url = ""
                duration = 2.0

            return {
                "id": bubble_id,
                "page_index": item["page"],
                "panel_index": idx + 1,
                "reading_order": idx + 1,
                "text": text,
                "speaker": speaker,
                "voice": voice_registry.get_character_voice(speaker),
                "emotion": emo_data["emotion"],
                "style": emo_data["style"] or "neutral",
                "text_type": item.get("text_type", "dialogue"),
                "confidence": item.get("confidence", 0.95),
                "confidence_level": item.get("confidence_level", "high"),
                "confidence_color": item.get("confidence_color", "#10b981"),
                "orientation": item.get("orientation", "horizontal"),
                "bbox": item["bbox"],
                "panel_bbox": item["panel_bbox"],
                "audio_url": audio_url,
                "audio_duration": round(duration, 2)
            }

        # Process in batches of 5 to respect concurrency
        batch_size = 5
        for i in range(0, len(dialogue_queue), batch_size):
            batch = dialogue_queue[i:i + batch_size]
            results = await asyncio.gather(*[process_item(i + j, it) for j, it in enumerate(batch)])
            timeline_items.extend(results)
            if progress_callback:
                last_spk = batch[-1]["speaker"] if batch else "Narrator"
                last_txt = batch[-1]["text"][:40] if batch else ""
                try:
                    progress_callback({
                        "phase": "synthesizing_tts",
                        "current": len(timeline_items),
                        "total": len(dialogue_queue),
                        "percent": int((len(timeline_items) / len(dialogue_queue)) * 100) if dialogue_queue else 100,
                        "speaker": last_spk,
                        "text": last_txt
                    })
                except Exception:
                    pass

        full_timeline = {
            "slug": slug,
            "reading_direction": reading_dir,
            "total_dialogues": len(timeline_items),
            "timeline": timeline_items
        }

        with open(timeline_path, "w", encoding="utf-8") as f:
            json.dump(full_timeline, f, indent=2)

        print(f"[SpeechEngine] Completed timeline for {slug} with {len(timeline_items)} dialogues.")
        return full_timeline

# Maintain canonical Chapter 1a dataset for reference
CHAPTER_1A_CANONICAL_TIMELINE = [
    {
        "page": 1,
        "panel_bbox": [0.05, 0.05, 0.9, 0.45],
        "bbox": [0.12, 0.10, 0.76, 0.22],
        "speaker": "Narrator",
        "text": "The Exiled Reincarnated Heavy Knight is Unrivaled in Game Knowledge. Chapter 1: The Divine Blessing Ceremony."
    },
    {
        "page": 1,
        "panel_bbox": [0.05, 0.50, 0.9, 0.45],
        "bbox": [0.15, 0.55, 0.70, 0.30],
        "speaker": "Narrator",
        "text": "In this world, at the age of fifteen, every youth stands before the altar to receive the gods' blessing: their Class and initial skills."
    },
    {
        "page": 2,
        "panel_bbox": [0.05, 0.05, 0.9, 0.48],
        "bbox": [0.55, 0.12, 0.38, 0.25],
        "speaker": "Priest",
        "text": "Elma Edvan! Step forward to the sacred pedestal to receive the decree of the gods!"
    },
    {
        "page": 2,
        "panel_bbox": [0.05, 0.52, 0.9, 0.44],
        "bbox": [0.15, 0.60, 0.40, 0.25],
        "speaker": "Elma",
        "text": "Finally... the day has arrived. In my past life, I mastered the VRMMO 'Magic World' inside and out."
    },
    {
        "page": 3,
        "panel_bbox": [0.05, 0.05, 0.45, 0.45],
        "bbox": [0.10, 0.10, 0.35, 0.25],
        "speaker": "Lord Edvan",
        "text": "Elma. You carry the bloodline of the Sword Saint. Nothing short of an exalted offensive class will be tolerated."
    },
    {
        "page": 3,
        "panel_bbox": [0.50, 0.05, 0.45, 0.45],
        "bbox": [0.55, 0.10, 0.38, 0.25],
        "speaker": "Elma",
        "text": "Yes, Father. (Whatever class it is, with my game knowledge, I will turn it into an invincible build.)"
    },
    {
        "page": 3,
        "panel_bbox": [0.05, 0.52, 0.9, 0.45],
        "bbox": [0.25, 0.62, 0.50, 0.25],
        "speaker": "Priest",
        "text": "O Divine Light, reveal unto us this child's destined path!"
    },
    {
        "page": 4,
        "panel_bbox": [0.05, 0.05, 0.9, 0.50],
        "bbox": [0.30, 0.15, 0.45, 0.25],
        "speaker": "Priest",
        "text": "W-What?! The crest... it's appearing! Class: Heavy Knight!"
    },
    {
        "page": 4,
        "panel_bbox": [0.05, 0.55, 0.9, 0.40],
        "bbox": [0.10, 0.60, 0.45, 0.25],
        "speaker": "Lord Edvan",
        "text": "A Heavy Knight?! Impossible! The disgraced, useless defensive trash class?!"
    },
    {
        "page": 5,
        "panel_bbox": [0.05, 0.05, 0.9, 0.45],
        "bbox": [0.50, 0.12, 0.42, 0.28],
        "speaker": "Lord Edvan",
        "text": "You weakling with no purpose! You are the firstborn son of the Edvan Sword Saint house, yet you pull such a flawed, cowardly class?!"
    },
    {
        "page": 5,
        "panel_bbox": [0.05, 0.52, 0.9, 0.45],
        "bbox": [0.12, 0.60, 0.45, 0.28],
        "speaker": "Elma",
        "text": "(Heavy Knight?! They call it useless... but in Magic World, Heavy Knight with the right skill tree is the most overpowered, unkillable monster in the game!)"
    },
    {
        "page": 6,
        "panel_bbox": [0.05, 0.05, 0.9, 0.45],
        "bbox": [0.15, 0.10, 0.70, 0.25],
        "speaker": "Lord Edvan",
        "text": "I hereby strip you of your status as the heir to the Edvan house! You are banished into exile! Leave this estate at once!"
    },
    {
        "page": 6,
        "panel_bbox": [0.05, 0.52, 0.9, 0.45],
        "bbox": [0.20, 0.62, 0.60, 0.25],
        "speaker": "Elma",
        "text": "Very well, Father. If that is your decision, I accept my exile."
    },
    {
        "page": 7,
        "panel_bbox": [0.05, 0.05, 0.9, 0.90],
        "bbox": [0.20, 0.35, 0.60, 0.30],
        "speaker": "Elma",
        "text": "They have no idea. The Heavy Knight has massive defensive scaling and hidden synergy skills. Just watch me. I will reach the pinnacle of this world!"
    }
]

speech_engine = SpeechEngine()
