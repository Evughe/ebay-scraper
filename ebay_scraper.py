"""
eBay Scraper — JS-render aware version
Install:
    pip install selenium webdriver-manager pandas
"""

import time
import random
import re
import pandas as pd
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager


class EbaySeleniumScraper:

    def __init__(self, headless=False):
        self.driver = self._setup_driver(headless)

    def _setup_driver(self, headless):
        options = Options()

        if headless:
            options.add_argument("--headless=new")

        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--lang=en-US")

        ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
        options.add_argument(f"user-agent={ua}")
        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_experimental_option("useAutomationExtension", False)

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {
                "source": """
                    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                    Object.defineProperty(navigator, 'plugins',   {get: () => [1,2,3]});
                    Object.defineProperty(navigator, 'languages', {get: () => ['en-US','en']});
                """
            },
        )
        return driver

    # ── utilities ────────────────────────────────────────────────────────────

    def clean_price(self, text):
        if not text:
            return None
        cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
        try:
            return float(cleaned)
        except Exception:
            return None

    def wait_for_network_idle(self, timeout=15):
        """Wait until document.readyState == complete."""
        start = time.time()
        while time.time() - start < timeout:
            ready = self.driver.execute_script("return document.readyState")
            if ready == "complete":
                return True
            time.sleep(0.5)
        return False

    def smart_wait_for_listings(self):
        """
        Poll the live DOM via JS every second.
        Succeed as soon as 5+ <li> elements contain both a link
        pointing to an eBay item URL and a price string.
        This is completely independent of CSS class names.
        """
        print("  ⏳ Waiting for listings to render …")
        start = time.time()
        while time.time() - start < 30:
            try:
                count = self.driver.execute_script("""
                    var items = document.querySelectorAll('li');
                    var count = 0;
                    for (var i = 0; i < items.length; i++) {
                        var li = items[i];
                        var hasLink  = li.querySelector('a[href*="itm/"]') !== null;
                        var hasPrice = li.innerText && li.innerText.match(/\\$[\\d,]+/);
                        if (hasLink && hasPrice) count++;
                    }
                    return count;
                """)
                if count >= 5:
                    print(f"  ✓ {count} product-like <li> elements detected")
                    return True
            except Exception:
                pass
            time.sleep(1)

        print("  ❌ Timed out waiting for listings")
        return False

    def handle_cookie_popup(self):
        for xpath in [
            "//button[contains(text(),'Accept')]",
            "//button[contains(text(),'accept')]",
            "//button[@id='gdpr-banner-accept']",
        ]:
            try:
                btn = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                )
                btn.click()
                print("  ✓ Dismissed cookie banner")
                time.sleep(1)
                return
            except Exception:
                pass

    def slow_scroll(self):
        """Human-like scroll to trigger lazy loading."""
        total_height = self.driver.execute_script("return document.body.scrollHeight")
        step = max(total_height // 5, 300)
        for i in range(1, 6):
            self.driver.execute_script(f"window.scrollTo(0, {step * i});")
            time.sleep(random.uniform(0.6, 1.1))
        self.driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(0.5)

    def save_debug_html(self, label="debug"):
        filename = f"ebay_debug_{label}.html"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(self.driver.page_source)
        print(f"  📄 Saved debug HTML → {filename}")

    # ── JS-based extraction (no CSS class dependency) ─────────────────────────

    def extract_listings_via_js(self):
        """
        Walk every <li> that has an eBay item link and a price.
        Returns raw dicts; Python side cleans the values.
        """
        return self.driver.execute_script("""
            var results = [];
            var lis = document.querySelectorAll('li');

            for (var i = 0; i < lis.length; i++) {
                var li = lis[i];

                var linkEl  = li.querySelector('a[href*="itm/"]');
                var priceEl = li.querySelector('[class*="price" i], [class*="Price"]');

                if (!linkEl || !priceEl) continue;

                // Prefer a heading for the title, fall back to link text
                var titleEl = li.querySelector('h3, h2, [class*="title" i]') || linkEl;
                var title   = titleEl ? titleEl.innerText.trim() : '';

                if (!title || title.toLowerCase() === 'shop on ebay') continue;

                var condEl  = li.querySelector('[class*="SECONDARY" i], [class*="condition" i]');
                var shipEl  = li.querySelector('[class*="shipping" i], [class*="logisticsCost" i]');

                results.push({
                    title:    title,
                    price:    priceEl.innerText.trim(),
                    link:     linkEl.href,
                    cond:     condEl  ? condEl.innerText.trim()  : 'N/A',
                    shipping: shipEl  ? shipEl.innerText.trim()  : ''
                });
            }
            return results;
        """)

    # ── page / search orchestration ──────────────────────────────────────────

    def scrape_page(self, label="page"):
        print(f"  Page title: {self.driver.title}")

        self.wait_for_network_idle()
        self.handle_cookie_popup()
        self.slow_scroll()

        if not self.smart_wait_for_listings():
            self.save_debug_html(label)
            return []

        time.sleep(2)   # trailing render buffer

        raw = self.extract_listings_via_js()
        print(f"  JS extraction returned {len(raw)} raw records")

        if not raw:
            self.save_debug_html(label)
            return []

        products = []
        for r in raw:
            price_val = self.clean_price(r.get("price", ""))
            ship_text = (r.get("shipping") or "").lower()
            ship_val = 0.0 if "free" in ship_text else self.clean_price(ship_text)

            products.append({
                "Title":        r.get("title", "")[:200],
                "Price ($)":    price_val,
                "Shipping ($)": ship_val,
                "Condition":    r.get("cond", "N/A"),
                "Product URL":  r.get("link", ""),
                "Scraped At":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })

        return products

    def scrape_search(self, search_term, pages=2):
        all_products = []
        encoded = search_term.replace(" ", "+")

        print("\n" + "=" * 55)
        print(f"  Searching eBay for: {search_term}")
        print("=" * 55)

        for page in range(1, pages + 1):
            url = (
                f"https://www.ebay.com/sch/i.html"
                f"?_nkw={encoded}&_pgn={page}&_ipg=60"
            )
            print(f"\n[Page {page}] {url}")
            self.driver.get(url)
            time.sleep(random.uniform(3, 5))

            data = self.scrape_page(label=f"p{page}")

            if data:
                all_products.extend(data)
                print(f"  ✓ {len(data)} items (running total: {len(all_products)})")
            else:
                print("  ✗ No items extracted from this page")

            if page < pages:
                delay = random.uniform(5, 8)
                print(f"  Sleeping {delay:.1f}s …")
                time.sleep(delay)

        return all_products

    def save_to_csv(self, data, search_term):
        if not data:
            print("No data to save.")
            return
        filename = f"ebay_{search_term.replace(' ', '_')}.csv"
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False, encoding="utf-8-sig")
        print(f"\n✅ Saved {len(data)} products → {filename}")

    def close(self):
        self.driver.quit()


# ── entry point ──────────────────────────────────────────────────────────────

def main():
    print("=" * 55)
    print("  EBAY SCRAPER — JS-RENDER AWARE")
    print("=" * 55)

    search = input("Search term: ").strip()
    if not search:
        print("Empty search — exiting.")
        return

    try:
        pages = int(input("Pages to scrape (1-5) [default 2]: ") or "2")
        pages = max(1, min(5, pages))
    except ValueError:
        pages = 2

    scraper = EbaySeleniumScraper(headless=False)

    try:
        data = scraper.scrape_search(search, pages)

        if data:
            scraper.save_to_csv(data, search)
            print("\nSample results:")
            for i, item in enumerate(data[:5], 1):
                price = f"${item['Price ($)']:.2f}" if item["Price ($)"] else "N/A"
                print(f"  {i}. [{price}] {item['Title'][:65]}")
        else:
            print(
                "\n❌ No results found.\n"
                "   Open ebay_debug_p1.html in your browser, press F12,\n"
                "   right-click a product title → Inspect, and share the\n"
                "   class name with me so I can fix the extractor."
            )
    finally:
        scraper.close()
        print("\nDone.")


if __name__ == "__main__":
    main()

