import asyncio
from playwright.async_api import async_playwright
import json

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        endpoints_found = []

        # Intercept network requests
        page.on("request", lambda request: check_request(request, endpoints_found))
        
        print("Navigating to https://sosovalue.com/research ...")
        await page.goto("https://sosovalue.com/research", wait_until="networkidle")
        
        # Scroll a bit to trigger lazy loads
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(5)
        
        await browser.close()
        
        print("Requests found:")
        for ep in endpoints_found:
            print(ep)

def check_request(request, endpoints_found):
    # Only collect Fetch/XHR requests to api or gw
    if request.resource_type in ["fetch", "xhr"]:
        endpoints_found.append(f"{request.method} {request.url}")

if __name__ == "__main__":
    asyncio.run(main())
