import os
import shutil
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SERIES_DIR = DATA_DIR / "series"
CHAPTERS_DIR = DATA_DIR / "chapters"
CACHE_DIR = DATA_DIR / "cache"

EXILED_SLUG = "The_Exiled_Reincarnated_Heavy_Knight_Is_Unrivaled_In_Game_Knowledge"
SOLO_SLUG = "Solo_Leveling"

def migrate():
    print("[Migration] Starting data directory restructure...")
    SERIES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Setup series directories
    for slug in [EXILED_SLUG, SOLO_SLUG]:
        s_dir = SERIES_DIR / slug
        (s_dir / "chapters").mkdir(parents=True, exist_ok=True)

    # 2. Migrate Characters
    exiled_chars = DATA_DIR / "characters.json"
    if exiled_chars.exists():
        dest = SERIES_DIR / EXILED_SLUG / "characters.json"
        print(f"Moving {exiled_chars.name} -> {dest}")
        shutil.copy2(exiled_chars, dest)
        exiled_chars.unlink()

    solo_chars = DATA_DIR / "characters_Solo_Leveling.json"
    if solo_chars.exists():
        dest = SERIES_DIR / SOLO_SLUG / "characters.json"
        print(f"Moving {solo_chars.name} -> {dest}")
        shutil.copy2(solo_chars, dest)
        solo_chars.unlink()

    # Clean up any stray characters file
    stray_chars = DATA_DIR / "characters_Solo_Leveling_1.json"
    if stray_chars.exists():
        stray_chars.unlink()

    # 3. Migrate Scraped Cache Indexes
    exiled_cache = CACHE_DIR / "chapters_index.json"
    if exiled_cache.exists():
        dest = SERIES_DIR / EXILED_SLUG / "chapters_cache.json"
        print(f"Moving {exiled_cache.name} -> {dest}")
        shutil.copy2(exiled_cache, dest)
        exiled_cache.unlink()

    solo_cache = CACHE_DIR / "Solo_Leveling_chapters.json"
    if solo_cache.exists():
        dest = SERIES_DIR / SOLO_SLUG / "chapters_cache.json"
        print(f"Moving {solo_cache.name} -> {dest}")
        shutil.copy2(solo_cache, dest)
        solo_cache.unlink()

    # 4. Migrate Chapters
    if CHAPTERS_DIR.exists():
        for ch_folder in CHAPTERS_DIR.iterdir():
            if not ch_folder.is_dir():
                continue
            name = ch_folder.name
            if "exiled" in name.lower() or "heavy_knight" in name.lower():
                target = SERIES_DIR / EXILED_SLUG / "chapters" / name
                print(f"Moving chapter {name} -> {target}")
                if target.exists():
                    shutil.rmtree(target)
                shutil.move(str(ch_folder), str(target))
            elif "solo_leveling" in name.lower():
                target = SERIES_DIR / SOLO_SLUG / "chapters" / name
                print(f"Moving chapter {name} -> {target}")
                if target.exists():
                    shutil.rmtree(target)
                shutil.move(str(ch_folder), str(target))
            else:
                # Default to active or exiled
                target = SERIES_DIR / EXILED_SLUG / "chapters" / name
                print(f"Moving chapter {name} -> {target}")
                if target.exists():
                    shutil.rmtree(target)
                shutil.move(str(ch_folder), str(target))

        # If CHAPTERS_DIR is now empty, remove it or leave as legacy fallback
        try:
            if not any(CHAPTERS_DIR.iterdir()):
                CHAPTERS_DIR.rmdir()
        except Exception:
            pass

    # Clean cache dir if empty
    try:
        if CACHE_DIR.exists() and not any(CACHE_DIR.iterdir()):
            CACHE_DIR.rmdir()
    except Exception:
        pass

    print("[Migration] Data directory successfully restructured!")

if __name__ == "__main__":
    migrate()
