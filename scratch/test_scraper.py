import asyncio
from backend.scraper import scraper

async def test():
    from backend.config import set_active_series
    set_active_series("https://ww3.mangafreak.me/Manga/Naruto")
    res = await scraper.download_chapter("Naruto_1", manga_url="https://ww3.mangafreak.me/Manga/Naruto", force_download=True)
    print("Download Result:", res)

if __name__ == "__main__":
    asyncio.run(test())
