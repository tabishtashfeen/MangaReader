import os
from pathlib import Path
from typing import Optional, List, Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SERIES_DIR = DATA_DIR / "series"
CHAPTERS_DIR = DATA_DIR / "chapters"  # legacy fallback
AUDIO_DIR = DATA_DIR / "audio"
CHARACTERS_FILE = DATA_DIR / "characters.json"  # legacy fallback
CACHE_DIR = DATA_DIR / "cache"  # legacy fallback

for directory in [DATA_DIR, SERIES_DIR, AUDIO_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

SERIES_COLLECTION_FILE = DATA_DIR / "series_collection.json"
ACTIVE_SERIES_FILE = DATA_DIR / "active_series.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULT_MANGA_URL = ""
DEFAULT_MANGA_NAME = ""

# Legacy fallback references
MANGA_URL = DEFAULT_MANGA_URL
MANGA_NAME = DEFAULT_MANGA_NAME

def get_series_slug(url: str) -> str:
    """Extracts a clean filesystem/ident slug from a manga series URL."""
    if not url:
        return "default_series"
    clean = url.rstrip("/")
    slug = clean.split("/")[-1]
    return slug or "default_series"

def get_series_title_from_slug(slug: str) -> str:
    """Derives a human-readable title from a series slug."""
    return slug.replace("_", " ").title()

def get_series_collection() -> list:
    """Loads all series registered in the system."""
    import json
    if SERIES_COLLECTION_FILE.exists():
        try:
            with open(SERIES_COLLECTION_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_series_collection(collection: list):
    """Persists the series collection."""
    import json
    with open(SERIES_COLLECTION_FILE, "w", encoding="utf-8") as f:
        json.dump(collection, f, indent=2, ensure_ascii=False)

def get_active_series() -> dict:
    """Returns the currently active series record, falling back to first or default."""
    collection = get_series_collection()
    for item in collection:
        if item.get("is_active"):
            return item
    if collection:
        collection[0]["is_active"] = True
        save_series_collection(collection)
        return collection[0]
    return {
        "url": DEFAULT_MANGA_URL,
        "title": DEFAULT_MANGA_NAME,
        "slug": get_series_slug(DEFAULT_MANGA_URL),
        "type": "manga",
        "is_active": True,
        "last_read_chapter": "1a",
        "downloaded_chapters": ["1a", "1b"]
    }

def set_active_series(url_or_slug: str | dict) -> dict:
    """Switches the active series to the one matching url or slug."""
    if isinstance(url_or_slug, dict):
        url_or_slug = url_or_slug.get("url") or url_or_slug.get("slug", "")

    collection = get_series_collection()
    matched = None
    for item in collection:
        if item.get("url") == url_or_slug or item.get("slug") == url_or_slug or get_series_slug(item.get("url", "")) == url_or_slug:
            item["is_active"] = True
            matched = item
        else:
            item["is_active"] = False
    
    if not matched:
        slug = get_series_slug(url_or_slug)
        title = get_series_title_from_slug(slug)
        matched = {
            "url": url_or_slug if url_or_slug.startswith("http") else f"https://ww3.mangafreak.me/Manga/{url_or_slug}",
            "title": title,
            "slug": slug,
            "type": "manga",
            "is_active": True,
            "last_read_chapter": None,
            "downloaded_chapters": []
        }
        collection.append(matched)

    save_series_collection(collection)
    return matched

def get_series_dir(series_slug: str) -> Path:
    """Returns the dedicated root directory for a given series."""
    s_dir = SERIES_DIR / series_slug
    s_dir.mkdir(parents=True, exist_ok=True)
    return s_dir

def get_series_chapters_dir(series_slug: str) -> Path:
    """Returns the chapters directory for a series."""
    ch_dir = get_series_dir(series_slug) / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    return ch_dir

def get_series_cache_file(series_slug: str) -> Path:
    """Returns the chapters catalog cache path for a series inside its folder."""
    return get_series_dir(series_slug) / "chapters_cache.json"

def get_series_characters_file(series_slug: str) -> Path:
    """Returns the voice cast file for a series inside its folder."""
    return get_series_dir(series_slug) / "characters.json"

def get_series_audio_dir(series_slug: str) -> Path:
    """Returns the audio directory for a series inside its folder."""
    a_dir = get_series_dir(series_slug) / "audio"
    a_dir.mkdir(parents=True, exist_ok=True)
    return a_dir

def find_chapter_dir(slug: str) -> Optional[Path]:
    """Locates the directory for a chapter slug across any series."""
    if not slug:
        return None
    if SERIES_DIR.exists():
        for s_dir in SERIES_DIR.iterdir():
            if s_dir.is_dir():
                candidate = s_dir / "chapters" / slug
                if candidate.exists():
                    return candidate
    if CHAPTERS_DIR.exists():
        legacy = CHAPTERS_DIR / slug
        if legacy.exists():
            return legacy
    return None

