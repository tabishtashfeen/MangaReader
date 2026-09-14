import os
import re
import json
import time
import asyncio
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
import httpx
from bs4 import BeautifulSoup
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from backend.config import (
    SERIES_DIR, CHAPTERS_DIR,
    get_active_series, get_series_slug, get_series_cache_file, get_series_title_from_slug,
    get_series_chapters_dir, find_chapter_dir
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Referer": "https://ww3.mangafreak.me/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
}

class MangaScraper:
    def __init__(self):
        self.active_downloads: Dict[str, Dict[str, Any]] = {}

    def _get_local_chapters_fallback(self, series_slug: str) -> List[Dict[str, Any]]:
        """Scans local chapters folder if network is unavailable or series is local-only."""
        from backend.config import get_series_chapters_dir, CHAPTERS_DIR
        chapters = []
        seen_slugs = set()
        candidates = []
        if series_slug:
            ch_dir = get_series_chapters_dir(series_slug)
            if ch_dir.exists():
                candidates.extend([d for d in ch_dir.iterdir() if d.is_dir()])
        if CHAPTERS_DIR.exists():
            candidates.extend([d for d in CHAPTERS_DIR.iterdir() if d.is_dir()])

        for c_dir in sorted(candidates, key=lambda x: x.name):
            slug = c_dir.name
            if slug in seen_slugs:
                continue
            meta_file = c_dir / "chapter.json"
            title = slug.replace("_", " ").title()
            page_count = 0
            if meta_file.exists():
                try:
                    with open(meta_file, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                        title = meta.get("title", title)
                        page_count = meta.get("total_pages", len(meta.get("pages", [])))
                except Exception:
                    pass
            seen_slugs.add(slug)
            chapters.append({
                "title": title,
                "slug": slug,
                "read_url": "",
                "download_url": "",
                "date": "",
                "is_downloaded": True,
                "page_count": page_count
            })
        return chapters

    def fetch_chapter_list(self, manga_url: Optional[str] = None, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Scrapes all chapters from the given manga series page (or currently active series).
        Caches index per series slug.
        """
        if not manga_url:
            active = get_active_series()
            manga_url = active.get("url", "")
        
        series_slug = get_series_slug(manga_url)
        cache_file = get_series_cache_file(series_slug)

        if not force_refresh and cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                    unique_cached = []
                    seen = set()
                    for ch in cached:
                        s = ch.get("slug")
                        if s and s not in seen:
                            seen.add(s)
                            unique_cached.append(ch)
                    return unique_cached
            except Exception as e:
                print(f"[Scraper] Failed to load cached index for {series_slug}: {e}")

        # Non-HTTP URL check (e.g. local imported series or empty URL)
        if not manga_url or not manga_url.startswith(("http://", "https://")):
            print(f"[Scraper] Non-HTTP manga URL '{manga_url}' for series '{series_slug}'. Reading local chapters.")
            return self._get_local_chapters_fallback(series_slug)

        try:
            print(f"[Scraper] Fetching manga catalog from {manga_url}...")
            resp = httpx.get(manga_url, headers=HEADERS, timeout=30.0, follow_redirects=True)
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "html.parser")
            chapters: List[Dict[str, Any]] = []
            seen_slugs = set()

            # Find the manga series table
            table = soup.find("div", class_="manga_series_list")
            if table:
                rows = table.find_all("tr")
                for row in rows:
                    cols = row.find_all("td")
                    if len(cols) >= 2:
                        link_el = cols[0].find("a")
                        if link_el and link_el.get("href"):
                            href = link_el["href"]
                            title = link_el.text.strip()
                            date_str = cols[1].text.strip() if len(cols) > 1 else ""

                            slug = href.replace("/Read1_", "").strip()
                            if not slug or slug in seen_slugs:
                                continue
                            seen_slugs.add(slug)
                            
                            dl_link_el = row.find("a", class_="download-link")
                            download_url = dl_link_el["href"] if dl_link_el and dl_link_el.get("href") else ""

                            # Check if downloaded locally across any series directory
                            ch_dir = find_chapter_dir(slug)
                            is_downloaded = bool(ch_dir and (ch_dir / "chapter.json").exists())

                            chapters.append({
                                "title": title,
                                "slug": slug,
                                "read_url": f"https://ww3.mangafreak.me{href}" if href.startswith("/") else href,
                                "download_url": download_url,
                                "date": date_str,
                                "is_downloaded": is_downloaded,
                                "page_count": 0
                            })

            # Save the indexed list for this series
            if chapters:
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(chapters, f, indent=2)
                print(f"[Scraper] Discovered {len(chapters)} chapters for {series_slug}!")
                return chapters
            else:
                return self._get_local_chapters_fallback(series_slug)
        except Exception as e:
            print(f"[Scraper] Network error fetching {manga_url}: {e}. Falling back to cached/local chapters.")
            if cache_file.exists():
                try:
                    with open(cache_file, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
            return self._get_local_chapters_fallback(series_slug)

    def get_chapter_page_urls(self, read_url: str) -> List[str]:
        """
        Scrapes all image URLs for a specific chapter reader page.
        """
        print(f"[Scraper] Loading chapter reader: {read_url}")
        resp = httpx.get(read_url, headers=HEADERS, timeout=30.0, follow_redirects=True)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, "html.parser")
        images = []

        slideshow = soup.find("div", class_="slideshow-container")
        if slideshow:
            imgs = slideshow.find_all("img")
            for img in imgs:
                src = img.get("src")
                if src and ("mangafreak" in src or src.startswith("http")):
                    images.append(src)
        else:
            # Fallback regex for image tags
            for img in soup.find_all("img"):
                src = img.get("src", "")
                if "/mangas/" in src:
                    images.append(src)

        return images

    async def download_page(self, client: httpx.AsyncClient, img_url: str, dest_path: Path, force_download: bool = False) -> Optional[Dict[str, Any]]:
        """
        Downloads a single image page and inspects dimensions.
        """
        if not force_download and dest_path.exists() and dest_path.stat().st_size > 1000:
            try:
                with Image.open(dest_path) as im:
                    return {"width": im.width, "height": im.height, "size": dest_path.stat().st_size}
            except Exception:
                pass

        try:
            resp = await client.get(img_url, headers=HEADERS, timeout=30.0)
            if resp.status_code == 200:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                with open(dest_path, "wb") as f:
                    f.write(resp.content)
                
                with Image.open(dest_path) as im:
                    return {"width": im.width, "height": im.height, "size": len(resp.content)}
        except Exception as e:
            print(f"[Scraper] Failed to download {img_url}: {e}")
        return None

    async def download_chapter(self, slug: str, manga_url: Optional[str] = None, force_download: bool = False, progress_callback=None) -> Dict[str, Any]:
        """
        Downloads all pages for a given chapter slug and saves metadata.
        """
        chapters = self.fetch_chapter_list(manga_url)
        chapter_info = next((c for c in chapters if c["slug"].lower() == slug.lower()), None)
        active_series = get_active_series()
        series_slug = get_series_slug(manga_url or active_series.get("url", ""))

        if not chapter_info and SERIES_DIR.exists():
            for s_dir in SERIES_DIR.iterdir():
                if not s_dir.is_dir():
                    continue
                cf = s_dir / "chapters_cache.json"
                if cf.exists():
                    try:
                        with open(cf, "r", encoding="utf-8") as f:
                            c_list = json.load(f)
                            match = next((c for c in c_list if c["slug"].lower() == slug.lower()), None)
                            if match:
                                chapter_info = match
                                chapters = c_list
                                series_slug = s_dir.name
                                break
                    except Exception:
                        pass

        if not chapter_info:
            raise ValueError(f"Chapter slug '{slug}' not found in catalog")

        slug = chapter_info["slug"]
        chapter_dir = get_series_chapters_dir(series_slug) / slug
        pages_dir = chapter_dir / "pages"
        pages_dir.mkdir(parents=True, exist_ok=True)

        self.active_downloads[slug] = {
            "slug": slug,
            "title": chapter_info["title"],
            "status": "fetching_urls",
            "current_page": 0,
            "total_pages": 0,
            "percent": 0
        }

        # 1. Get image URLs
        image_urls = self.get_chapter_page_urls(chapter_info["read_url"])
        total_pages = len(image_urls)
        self.active_downloads[slug]["total_pages"] = total_pages
        self.active_downloads[slug]["status"] = "downloading"

        print(f"[Scraper] Downloading {total_pages} pages for {chapter_info['title']} (force={force_download})...")

        page_records = [None] * total_pages
        semaphore = asyncio.Semaphore(3)

        async def fetch_page(idx, img_url, client_session):
            async with semaphore:
                ext = img_url.split(".")[-1].split("?")[0]
                if ext not in ["jpg", "jpeg", "png", "webp"]:
                    ext = "jpg"
                page_filename = f"page_{idx:03d}.{ext}"
                dest_path = pages_dir / page_filename

                meta = await self.download_page(client_session, img_url, dest_path, force_download=force_download)
                
                page_records[idx - 1] = {
                    "index": idx,
                    "filename": page_filename,
                    "rel_path": f"/api/static/series/{series_slug}/chapters/{slug}/pages/{page_filename}",
                    "url": img_url,
                    "width": meta["width"] if meta else 800,
                    "height": meta["height"] if meta else 1200
                }

                self.active_downloads[slug]["current_page"] += 1
                self.active_downloads[slug]["percent"] = int((self.active_downloads[slug]["current_page"] / total_pages) * 100)
                if progress_callback:
                    progress_callback(self.active_downloads[slug])
                
                await asyncio.sleep(0.1) # polite throttling

        async with httpx.AsyncClient(follow_redirects=True) as client:
            tasks = [fetch_page(idx, url, client) for idx, url in enumerate(image_urls, start=1)]
            await asyncio.gather(*tasks)

        # Save chapter metadata
        meta_data = {
            "slug": slug,
            "title": chapter_info["title"],
            "read_url": chapter_info["read_url"],
            "downloaded_at": time.time(),
            "total_pages": total_pages,
            "pages": page_records
        }
        with open(chapter_dir / "chapter.json", "w", encoding="utf-8") as f:
            json.dump(meta_data, f, indent=2)

        self.active_downloads[slug]["status"] = "completed"
        self.active_downloads[slug]["percent"] = 100

        # Update cached index
        for c in chapters:
            if c["slug"] == slug:
                c["is_downloaded"] = True
                c["page_count"] = total_pages
                break
        
        cache_file = get_series_cache_file(series_slug)
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(chapters, f, indent=2)

        print(f"[Scraper] Successfully downloaded {chapter_info['title']} ({total_pages} pages).")
        return meta_data

scraper = MangaScraper()
