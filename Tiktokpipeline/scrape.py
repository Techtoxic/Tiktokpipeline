"""
Facebook Reels Scraper
======================
FIRST TIME ONLY:  python scrape.py --setup
  → Opens Chrome, you log in manually, then close the browser.
  → Session is saved to ./fb_profile/

EVERY RUN AFTER:  python scrape.py
  → Goes straight to your reels page, no login needed.
"""

import sys
import time
import json
import re
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium_stealth import stealth
from webdriver_manager.chrome import ChromeDriverManager

# ── Config ─────────────────────────────────────────────────────────────────────
PROFILE_ID      = "61567284998185"
REELS_URL       = f"https://www.facebook.com/profile.php?id={PROFILE_ID}&sk=reels_tab"
OUTPUT_FILE     = "reel_urls.json"
CHROME_PROFILE  = str(Path(__file__).parent / "fb_profile")   # saved session lives here
SCROLL_PAUSE    = 3.0
MAX_SCROLLS     = 200
# ───────────────────────────────────────────────────────────────────────────────


def build_driver() -> webdriver.Chrome:
    opts = Options()
    opts.add_argument(f"--user-data-dir={CHROME_PROFILE}")   # ← saves session
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1280,900")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=opts,
    )
    stealth(driver,
        languages=["en-US", "en"],
        vendor="Google Inc.",
        platform="Win32",
        webgl_vendor="Intel Inc.",
        renderer="Intel Iris OpenGL Engine",
        fix_hairline=True,
    )
    return driver


def setup_mode():
    """Open Facebook so you can log in manually. Session is saved automatically."""
    print("\n[SETUP] Opening Facebook — log in manually in the browser window.")
    print("[SETUP] Once logged in and you can see your feed, come back here and press ENTER.\n")
    driver = build_driver()
    driver.get("https://www.facebook.com")
    input(">>> Press ENTER after you have logged in: ")
    driver.quit()
    print(f"\n[✓] Session saved to: {CHROME_PROFILE}")
    print("[✓] From now on just run:  python scrape.py\n")


def harvest_links(driver, found_urls: set) -> None:
    """Collect all reel URLs visible in the current page."""
    reel_pattern = re.compile(r"facebook\.com/reel/(\d+)")

    # From <a> tags
    try:
        for a in driver.find_elements(By.TAG_NAME, "a"):
            try:
                href = a.get_attribute("href") or ""
                m = reel_pattern.search(href)
                if m:
                    found_urls.add(f"https://www.facebook.com/reel/{m.group(1)}")
            except Exception:
                pass
    except Exception:
        pass

    # From raw page source (catches data attributes / JSON blobs)
    try:
        for m in reel_pattern.finditer(driver.page_source):
            found_urls.add(f"https://www.facebook.com/reel/{m.group(1)}")
    except Exception:
        pass


def scrape_reels() -> None:
    driver = build_driver()

    print(f"[+] Opening: {REELS_URL}")
    driver.get(REELS_URL)
    time.sleep(5)

    # If Facebook redirected us to login, session is missing
    if "login" in driver.current_url or "checkpoint" in driver.current_url:
        driver.quit()
        print("\n[!] Not logged in — run this first:  python scrape.py --setup\n")
        sys.exit(1)

    print("[✓] Logged in, session active — starting scrape...\n")

    found_urls: set[str] = set()
    last_count    = 0
    stale_scrolls = 0

    for scroll_num in range(MAX_SCROLLS):
        harvest_links(driver, found_urls)
        print(f"[scroll {scroll_num+1:>3}]  {len(found_urls)} reels found so far")

        # Scroll in small steps so FB lazy-loads each row
        for _ in range(5):
            driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(0.5)

        # Also nudge any inner scrollable container
        try:
            driver.execute_script("""
                document.querySelectorAll('[role="main"]').forEach(el => el.scrollTop += 1000);
            """)
        except Exception:
            pass

        time.sleep(SCROLL_PAUSE)

        if len(found_urls) == last_count:
            stale_scrolls += 1
            print(f"           (no new reels — stale {stale_scrolls}/6)")
            if stale_scrolls == 5:
                # Reset: scroll back to top then sweep down again
                print("[+] Resetting scroll to top for one last sweep...")
                driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(2)
            if stale_scrolls >= 6:
                harvest_links(driver, found_urls)
                print("\n[+] No more reels found — stopping.")
                break
        else:
            stale_scrolls = 0

        last_count = len(found_urls)

    driver.quit()

    # Save results
    urls = sorted(found_urls)
    Path(OUTPUT_FILE).write_text(json.dumps(urls, indent=2))
    print(f"\n[✓] Total reels found: {len(urls)}")
    print(f"[✓] Saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    if "--setup" in sys.argv:
        setup_mode()
    else:
        scrape_reels()