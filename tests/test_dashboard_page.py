import urllib.request
import json

def run_tests():
    print("Testing index page...")
    res = urllib.request.urlopen("http://127.0.0.1:8000/")
    html = res.read().decode("utf-8")
    assert 'id="page-dashboard" class="app-page active-page"' in html, "Dashboard must be default active page"
    assert 'id="page-reader" class="app-page"' in html, "Reader page must exist"
    assert 'id="btn-back-to-library"' in html, "Back to library button must exist"
    print("  [OK] Index HTML layout verified: starts on Dashboard page")

    print("Testing /api/series endpoint...")
    s_res = urllib.request.urlopen("http://127.0.0.1:8000/api/series")
    series_list = json.loads(s_res.read().decode("utf-8"))
    assert len(series_list) >= 1, "Expected at least 1 series"
    print(f"  [OK] Found {len(series_list)} series")

    for s in series_list:
        print(f"  Checking series: {s.get('title')} ({s.get('slug')})")
        assert s.get("cover_image"), f"Series {s.get('slug')} missing cover_image"
        assert s.get("total_chapters", 0) > 0, f"Series {s.get('slug')} missing total_chapters"
        assert s.get("downloaded_count", 0) > 0, f"Series {s.get('slug')} missing downloaded_count"
        
        # Test cover image URL
        cover_url = f"http://127.0.0.1:8000{s['cover_image']}"
        c_res = urllib.request.urlopen(cover_url)
        c_data = c_res.read()
        assert c_res.status == 200, f"Cover image failed for {s.get('slug')}"
        assert len(c_data) > 1000, f"Cover image too small: {len(c_data)} bytes"
        print(f"    [OK] Cover image HTTP 200 OK ({len(c_data):,} bytes): {s['cover_image']}")

    print("\nALL VERIFICATIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
