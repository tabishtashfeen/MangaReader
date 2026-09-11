import json
from pathlib import Path
from backend.layout_engine import layout_engine
from backend.reading_order_engine import reading_order_engine
from backend.ocr_engine import composite_ocr_engine
from backend.speech_engine import SpeechEngine

def test_chainsaw_man_page(page_num=3):
    speech_engine = SpeechEngine()
    p_path = f"data/series/Chainsaw_Man/chapters/Chainsaw_Man_1/pages/page_{page_num:03d}.jpg"
    print(f"=== Testing Chainsaw Man Page {page_num} ({p_path}) ===")
    
    # 1. Layout Detection
    layout = layout_engine.detect_layout(p_path)
    print(f"Image dimensions: {layout['width']}x{layout['height']}")
    print(f"Detected panels: {len(layout['panels'])}")
    print(f"Detected speech bubbles: {len(layout['speech_bubbles'])}")
    print(f"Detected narration boxes: {len(layout['narration_boxes'])}")
    print(f"Detected SFX elements: {len(layout['sfx'])}")

    # 2. Reading Order Calculation
    order_info = reading_order_engine.determine_reading_order(
        layout['panels'],
        layout['speech_bubbles'],
        narration_boxes=layout['narration_boxes'],
        sfx=layout['sfx'],
        reading_direction='rtl',
        img_w=layout['width'],
        img_h=layout['height']
    )
    print(f"Calculated panel reading order: {order_info['panel_order']}")
    print(f"Calculated bubble reading order: {order_info['bubble_order']}")

    # 3. Composite OCR Extraction
    results = composite_ocr_engine.extract_text(p_path)
    print(f"Raw OCR text bounding boxes detected: {len(results)}")

    # 4. Bubble Clustering & Speaker Attribution
    bubbles = speech_engine.cluster_ocr_boxes_into_bubbles(
        results, layout['width'], layout['height'], reading_direction='rtl', panels=layout['panels']
    )
    print(f"Clustered dialogue bubbles: {len(bubbles)}")
    
    current_speaker = "Narrator"
    for idx, b in enumerate(bubbles):
        speaker = speech_engine.attribute_speaker(
            b["text"], current_speaker, series_slug="Chainsaw_Man", text_type=b.get("text_type", "dialogue")
        )
        current_speaker = speaker
        print(f"  [{idx+1}] Panel {b.get('panel_id', 0)} | Speaker: {speaker:12s} | ({b['orientation']}) {b['text']}")

if __name__ == "__main__":
    test_chainsaw_man_page(3)
    print()
    test_chainsaw_man_page(4)
