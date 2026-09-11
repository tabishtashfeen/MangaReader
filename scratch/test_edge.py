import asyncio
import edge_tts
from pathlib import Path

async def main():
    text = 'Hello world! <break time="200ms"/> How are you?'
    c = edge_tts.Communicate(text=text, voice='en-US-GuyNeural', pitch='+0Hz', rate='+0%')
    out = Path('scratch/test_edge.mp3')
    await c.save(str(out))
    print(f"Success! Saved to {out} (size: {out.stat().st_size} bytes)")

if __name__ == "__main__":
    asyncio.run(main())
