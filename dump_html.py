import asyncio
from playwright.async_api import async_playwright
from playwright_stealth import Stealth

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        await Stealth().apply_stealth_async(page)
        
        print("Navigating to https://sosovalue.com/research ...")
        await page.goto("https://sosovalue.com/research", wait_until="networkidle")
        
        # Wait for some time to allow SPA to render
        await asyncio.sleep(10)
        
        # Get the rendered HTML
        html = await page.content()
        with open('sosovalue_rendered.html', 'w', encoding='utf-8') as f:
            f.write(html)
        print(f"Saved rendered HTML ({len(html)} bytes)")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
