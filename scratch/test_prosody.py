import asyncio
import edge_tts
from pathlib import Path

async def main():
    text = '<prosody pitch="+2Hz" rate="+5%">Hello world! <break time="200ms"/> How are you?</prosody>'
    c = edge_tts.Communicate(text=text, voice='en-US-GuyNeural')
    out = Path('scratch/test_prosody.mp3')
    await c.save(str(out))
    print(f"Success! Saved to {out} (size: {out.stat().st_size} bytes)")

if __name__ == "__main__":
    asyncio.run(main())
