import urllib.request
import json
import time

def test_api():
    base_url = "http://127.0.0.1:8000"
    
    # 1. Health / Settings check
    print("Checking /api/settings...")
    req = urllib.request.urlopen(f"{base_url}/api/settings", timeout=10)
    data = json.loads(req.read().decode())
    print("Settings:", json.dumps(data, indent=2))
    assert data["settings"]["tts_engine"] == "kokoro", "tts_engine must default to kokoro"
    assert data["kokoro"]["ready"] == True, "Kokoro model must be ready"
    
    # 2. Voices check
    print("\nChecking /api/voices...")
    req = urllib.request.urlopen(f"{base_url}/api/voices", timeout=10)
    voices = json.loads(req.read().decode())
    print(f"Loaded {len(voices)} voices:")
    voice_ids = [v["id"] for v in voices]
    print("Voice IDs:", voice_ids)
    assert len(voice_ids) == len(set(voice_ids)), "Voices must NOT have duplicates!"
    assert all(v.get("engine") == "kokoro" for v in voices), "All voices must be Kokoro engine!"

    # 3. Download Progress check
    print("\nChecking /api/download/progress...")
    req = urllib.request.urlopen(f"{base_url}/api/download/progress", timeout=10)
    prog = json.loads(req.read().decode())
    print("Progress data:", json.dumps(prog, indent=2))
    assert "pages_current" in prog and "tts_current" in prog, "Progress must have both pages and tts counters!"

    # 4. Series check
    print("\nChecking /api/series...")
    req = urllib.request.urlopen(f"{base_url}/api/series", timeout=10)
    series_list = json.loads(req.read().decode())
    print(f"Loaded {len(series_list)} series.")
    series_slugs = [s.get("slug") for s in series_list]
    print("Series slugs:", series_slugs)
    assert len(series_slugs) == len(set(series_slugs)), "Series list must NOT have duplicate slugs!"

    # 5. Chapters check for active series
    print("\nChecking /api/chapters...")
    req = urllib.request.urlopen(f"{base_url}/api/chapters", timeout=10)
    chapters_data = json.loads(req.read().decode())
    chapters = chapters_data.get("chapters", [])
    print(f"Loaded {len(chapters)} chapters for {chapters_data.get('manga_title')}.")
    ch_slugs = [c.get("slug") for c in chapters]
    assert len(ch_slugs) == len(set(ch_slugs)), "Chapters list must NOT have duplicate slugs!"

    # 6. Audition check (Kokoro synthesis)
    print("\nTesting Kokoro audition generation for af_heart...")
    post_data = json.dumps({"voice_id": "af_heart"}).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/characters/audition",
        data=post_data,
        headers={"Content-Type": "application/json"}
    )
    resp = urllib.request.urlopen(req, timeout=30)
    aud_res = json.loads(resp.read().decode())
    print("Audition response:", aud_res)
    assert "audio_url" in aud_res and aud_res["audio_url"].endswith(".wav"), "Audition must return WAV audio URL"

    print("\nALL VERIFICATION CHECKS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    time.sleep(1.0)
    test_api()
