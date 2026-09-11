import asyncio
import sys

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from backend.speech_engine import SpeechEngine

async def main():
    engine = SpeechEngine()
    print("[Rebuild] Rebuilding Chapter 1b with enhanced OCR and word segmentation...")
    res = await engine.generate_timeline_for_chapter(
        "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge_1b",
        force_rebuild=True
    )
    print(f"[Rebuild] Complete! Total dialogues: {res.get('total_dialogues')}")
    print("\n--- First 6 Dialogue Lines ---")
    for item in res.get("timeline", [])[:6]:
        print(f"[{item['speaker']}] (p.{item['page_index']}): {item['text']}")

if __name__ == "__main__":
    asyncio.run(main())
