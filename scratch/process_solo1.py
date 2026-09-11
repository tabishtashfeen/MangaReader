import asyncio
import sys

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from backend.speech_engine import speech_engine

async def main():
    print("[Solo_Leveling_1] Generating OCR timeline and SSML voiced dialogue...")
    res = await speech_engine.generate_timeline_for_chapter("Solo_Leveling_1", force_rebuild=True)
    print(f"[Solo_Leveling_1] Done! Total voiced lines: {len(res.get('timeline', []))}")
    for d in res.get("timeline", [])[:4]:
        print(f"  [{d['speaker']}]: {d['text']}")

if __name__ == "__main__":
    asyncio.run(main())
