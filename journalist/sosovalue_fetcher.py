import asyncio
import logging
import re
from datetime import datetime, timezone
from bs4 import BeautifulSoup

from config import config
from journalist.base_fetcher import BaseFetcher, Article

logger = logging.getLogger(__name__)

class SosoValueFetcher(BaseFetcher):
    """
    Fetches latest crypto research and news from SoSoValue using Playwright
    to bypass Cloudflare and client-side rendering.
    """
    
    def __init__(self):
        super().__init__()
        self.url = "https://sosovalue.com/research"
        self.source = "SoSoValue Research"

    async def _fetch_html(self) -> str:
        """Fetches the rendered HTML using Playwright."""
        if not config.enable_sosovalue:
            logger.debug("SoSoValue fetcher is disabled in config")
            return ""

        try:
            from playwright.async_api import async_playwright
            from playwright_stealth import Stealth
        except ImportError:
            logger.warning("playwright or playwright-stealth not installed. Skipping SoSoValue.")
            return ""

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=config.sosovalue_headless)
                context = await browser.new_context()
                page = await context.new_page()
                
                # Apply stealth evasions
                await Stealth().apply_stealth_async(page)
                
                try:
                    logger.info("Navigating to %s (headless=%s)...", self.url, config.sosovalue_headless)
                    await page.goto(self.url, wait_until="networkidle", timeout=45000)
                    
                    # Scroll a bit to trigger any lazy loaded content
                    await page.evaluate("window.scrollBy(0, 1000)")
                    await asyncio.sleep(3)
                    
                    html = await page.content()
                    return html
                except Exception as e:
                    logger.error("Error fetching SoSoValue page: %s", e)
                    return ""
                finally:
                    await browser.close()
        except Exception as e:
            logger.error("Error launching browser for SoSoValue: %s", e)
            return ""

    async def fetch(self, keywords: list[str] = None, max_age_hours: int = 24) -> list[Article]:
        if not config.enable_sosovalue:
            return []
        html = await self._fetch_html()
        if not html:
            return []

        soup = BeautifulSoup(html, 'html.parser')
        
        articles_data = {}
        
        # We need to find the a tags that link to /research/ID
        for a_tag in soup.find_all('a', href=re.compile(r'^/research/\d+')):
            href = a_tag.get('href')
            full_url = f"https://sosovalue.com{href}"
            
            if full_url not in articles_data:
                articles_data[full_url] = {
                    'url': full_url,
                    'title': '',
                    'summary': '',
                    'author': ''
                }
                
            # If this link has the title and summary (the main card body)
            title_div = a_tag.find('div', class_=re.compile(r'font-bold'))
            if title_div:
                articles_data[full_url]['title'] = title_div.get_text(strip=True)
                
                # Summary is usually the sibling or nearby div
                summary_div = a_tag.find('div', class_=re.compile(r'text-sm'))
                if summary_div:
                    articles_data[full_url]['summary'] = summary_div.get_text(strip=True)
                    
            # If this link has the author name
            author_span = a_tag.find('span', class_=re.compile(r'text-neutral-fg-3-rest'))
            if author_span:
                articles_data[full_url]['author'] = author_span.get_text(strip=True)

        results = []
        for url, data in articles_data.items():
            if data['title']:
                title = data['title']
                if data['author']:
                    title = f"[{data['author']}] {title}"
                
                article = Article(
                    title=title,
                    url=data['url'],
                    source=self.source,
                    content=data['summary'], # Use summary as the article content
                    published_at=datetime.now(timezone.utc)
                )
                if self.keyword_match(article.title + " " + article.content, keywords):
                    results.append(article)

        logger.info(f"Fetched {len(results)} articles from {self.source}")
        return results

# Optional test execution
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    async def test():
        fetcher = SosoValueFetcher()
        articles = await fetcher.fetch()
        for a in articles[:5]:
            print(f"- {a.title}\n  {a.url}\n  {a.content[:100]}...\n")
            
    asyncio.run(test())
