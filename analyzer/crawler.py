import time
from urllib.parse import urljoin, urlparse, urldefrag

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

# ==================================================
# ULTRA-OPTIMIZED JS CRAWLER
# ==================================================

def crawl_site(start_url, max_pages=8, max_depth=1):
    visited = set()
    pages = []

    root = urlparse(start_url)
    domain = root.netloc.replace("www.", "")

    def normalize(url):
        url, _ = urldefrag(url)
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")

    def is_internal(url):
        return urlparse(url).netloc.replace("www.", "") == domain

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ]
        )

        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0 Safari/537.36"
            )
        )

        # 🚀 BLOCK HEAVY ASSETS
        context.route("**/*", lambda route: (
            route.abort()
            if route.request.resource_type in {"image", "media", "font"}
            else route.continue_()
        ))

        page = context.new_page()

        def crawl(url, depth):
            if depth > max_depth:
                return

            url = normalize(url)
            if url in visited or len(visited) >= max_pages:
                return

            if not is_internal(url):
                return

            visited.add(url)

            try:
                start = time.time()
                page.goto(url, wait_until="domcontentloaded", timeout=15000)
                load_time = round(time.time() - start, 3)
            except Exception:
                return

            html = page.content()
            soup = BeautifulSoup(html, "lxml")

            pages.append({
                "url": url,
                "final_url": page.url,
                "status_code": 200,
                "redirects": 0,
                "html": html,
                "soup": soup,
                "load_time": load_time,
                "page_size": len(html.encode()),
                "headers": {},
                "content_type": "text/html",
                "depth": depth,
            })

            # 🔒 STRICT LINK FILTER
            for tag in soup.select("a[href]"):
                href = tag.get("href", "").strip()

                if not href or href.startswith(("javascript:", "#", "mailto:", "tel:")):
                    continue

                if "?" in href:      # 🚫 ignore tracking URLs
                    continue

                next_url = normalize(urljoin(url, href))
                crawl(next_url, depth + 1)

        crawl(start_url, 0)
        browser.close()

    return pages
