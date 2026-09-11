import asyncio
import json
import urllib.request
import shutil
from pathlib import Path
from backend.config import SERIES_DIR, get_series_dir, get_series_audio_dir
from backend.voice_registry import voice_registry
from backend.kokoro_engine import kokoro_engine

async def test_series_audio():
    test_slug = "test_series_manga"
    series_dir = get_series_dir(test_slug)
    audio_dir = get_series_audio_dir(test_slug)

    print(f"Testing series audio directory: {audio_dir}")
    assert audio_dir.exists(), "Series audio directory must exist"

    # 1. Synthesize dialogue line
    sample_text = "This is a test dialogue line for series audio verification."
    print("Synthesizing test dialogue...")
    audio_file = await voice_registry.synthesize_text(
        text=sample_text,
        character_name="Narrator",
        series_slug=test_slug
    )
    print(f"Generated audio file: {audio_file}")
    assert audio_file.exists(), "Generated audio file must exist"
    assert audio_file.parent == audio_dir, f"Audio file parent must be {audio_dir}, got {audio_file.parent}"
    assert SERIES_DIR in audio_file.parents, "Audio file must be inside SERIES_DIR"

    rel = audio_file.relative_to(SERIES_DIR).as_posix()
    series_audio_url = f"/api/static/series/{rel}"
    print(f"Computed audio_url: {series_audio_url}")
    assert series_audio_url == f"/api/static/series/{test_slug}/audio/{audio_file.name}"

    # 2. Audition clip
    print("Testing audition in series folder...")
    audition_file = await voice_registry.generate_audition(
        voice_id="af_heart",
        series_slug=test_slug
    )
    print(f"Audition file: {audition_file}")
    assert audition_file.exists(), "Audition file must exist"
    assert audition_file.parent == audio_dir, f"Audition file parent must be {audio_dir}, got {audition_file.parent}"

    # 3. HTTP Server Verification
    base_url = "http://127.0.0.1:8000"
    print(f"Checking HTTP GET {base_url}{series_audio_url}...")
    req = urllib.request.urlopen(f"{base_url}{series_audio_url}", timeout=10)
    assert req.status == 200, f"Expected HTTP 200, got {req.status}"
    content = req.read()
    assert len(content) > 1000, "Audio response must contain audio data"
    print(f"Successfully retrieved audio over HTTP ({len(content)} bytes)")

    # 4. Fallback route verification /api/static/audio/<filename>
    fallback_url = f"/api/static/audio/{audio_file.name}"
    print(f"Checking HTTP GET fallback {base_url}{fallback_url}...")
    req_fb = urllib.request.urlopen(f"{base_url}{fallback_url}", timeout=10)
    assert req_fb.status == 200, f"Expected HTTP 200 from fallback, got {req_fb.status}"
    content_fb = req_fb.read()
    assert len(content_fb) == len(content), "Fallback content must match exact audio file"
    print("Fallback route /api/static/audio/<filename> verified successfully!")

    # 5. Clean up test series
    shutil.rmtree(series_dir)
    print(f"Cleaned up {series_dir}")
    print("\nALL SERIES AUDIO TESTS PASSED!")

if __name__ == "__main__":
    asyncio.run(test_series_audio())
