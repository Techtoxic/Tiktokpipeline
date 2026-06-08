
"""
STEP 3: Upload downloaded Facebook Reels to TikTok
====================================================
FIRST TIME ONLY:  python up.py --setup
  → Opens TikTok, you log in manually, press ENTER, session saved to ./tiktok_profile/

EVERY RUN AFTER:  python up.py
  → Goes straight to upload, no login needed.
  → Uploads 3 videos per run, 12 min apart (safe limits)
  → Tracks what's already uploaded in uploaded.json
"""

import sys
import time
import json
import random
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium_stealth import stealth
from webdriver_manager.chrome import ChromeDriverManager

# ── Config ─────────────────────────────────────────────────────────────────────
MANIFEST_FILE   = "download_manifest.json"
UPLOADED_LOG    = "uploaded.json"
CHROME_PROFILE  = str(Path(__file__).parent / "tiktok_profile")
DELAY_BETWEEN   = 12 * 60        # 12 minutes between uploads
UPLOADS_PER_RUN = 3              # max per session
DEFAULT_CAPTION = "✈️ #travel #wanderlust #explore"
# ───────────────────────────────────────────────────────────────────────────────


def build_driver() -> webdriver.Chrome:
    opts = Options()
    opts.add_argument(f"--user-data-dir={CHROME_PROFILE}")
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
    print("\n[SETUP] Opening TikTok — log in manually in the browser window.")
    print("[SETUP] Once logged in and you can see your feed, come back here and press ENTER.\n")
    driver = build_driver()
    driver.get("https://www.tiktok.com")
    input(">>> Press ENTER after you have logged in: ")
    driver.quit()
    print(f"\n[✓] Session saved to: {CHROME_PROFILE}")
    print("[✓] From now on just run:  python up.py\n")


def get_caption(video_path: str) -> str:
    info_path = Path(video_path).with_suffix(".info.json")
    if info_path.exists():
        try:
            info = json.loads(info_path.read_text())
            text = (info.get("title") or info.get("description") or "").strip()
            if text:
                return text[:2150] + " #travel #wanderlust #explore"
        except Exception:
            pass
    return DEFAULT_CAPTION


def load_uploaded() -> set:
    if Path(UPLOADED_LOG).exists():
        return set(json.loads(Path(UPLOADED_LOG).read_text()))
    return set()


def save_uploaded(uploaded: set) -> None:
    Path(UPLOADED_LOG).write_text(json.dumps(sorted(uploaded), indent=2))


def upload_video(driver, video_path: str, caption: str) -> bool:
    wait = WebDriverWait(driver, 60)
    abs_path = str(Path(video_path).resolve())

    print(f"  → Going to upload page...")
    driver.get("https://www.tiktok.com/upload")
    time.sleep(5)

    # If redirected to login, session expired
    if "login" in driver.current_url:
        print("\n[!] TikTok session expired — run:  python up.py --setup\n")
        sys.exit(1)

    # Select file
    try:
        file_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']")))
        file_input.send_keys(abs_path)
        print(f"  → File sent: {Path(abs_path).name}")
    except Exception as e:
        print(f"  ✗ Could not attach file: {e}")
        return False

    # Wait for video to fully process
    print("  → Waiting for video to process (up to 60s)...")
    time.sleep(8)
    try:
        wait.until(EC.invisibility_of_element_located(
            (By.CSS_SELECTOR, "[class*='upload-progress'],[class*='loading'],[class*='Processing']")
        ))
    except Exception:
        pass
    time.sleep(4)

    # Set caption
    try:
        caption_box = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "[data-e2e='caption-textarea'], div[contenteditable='true']")
        ))
        caption_box.click()
        time.sleep(0.5)
        caption_box.send_keys("\ue009a")   # Ctrl+A to clear
        time.sleep(0.3)
        for ch in caption:
            caption_box.send_keys(ch)
            time.sleep(random.uniform(0.03, 0.08))
        print(f"  → Caption set")
    except Exception as e:
        print(f"  ⚠ Could not set caption: {e}")

    time.sleep(2)

    # Click Post
    try:
        post_btn = wait.until(EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "button[data-e2e='post-button'], button.btn-post")
        ))
        post_btn.click()
        print("  → Post button clicked, waiting for confirmation...")
    except Exception as e:
        print(f"  ✗ Could not click post: {e}")
        return False

    # Wait for success
    time.sleep(8)
    try:
        wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "[class*='success'],[data-e2e='upload-success']")
        ))
        print("  ✓ Upload confirmed!")
    except Exception:
        print("  ⚠ Could not confirm — check TikTok manually (it may still have worked)")

    return True


def main():
    if "--setup" in sys.argv:
        setup_mode()
        return

    if not Path(MANIFEST_FILE).exists():
        print(f"[!] {MANIFEST_FILE} not found — run down.py first")
        sys.exit(1)

    manifest = json.loads(Path(MANIFEST_FILE).read_text())
    uploaded = load_uploaded()
    pending  = [
        (url, path) for url, path in manifest.items()
        if url not in uploaded and path and Path(path).exists()
    ]

    if not pending:
        print("[✓] All videos already uploaded!")
        return

    print(f"[+] {len(pending)} videos pending | uploading {UPLOADS_PER_RUN} this run")
    driver = build_driver()

    try:
        count = 0
        for url, video_path in pending:
            if count >= UPLOADS_PER_RUN:
                print(f"\n[+] Hit limit of {UPLOADS_PER_RUN} for this run — run again tomorrow for the next batch.")
                break

            caption = get_caption(video_path)
            print(f"\n[{count+1}/{UPLOADS_PER_RUN}] {Path(video_path).name}")

            success = upload_video(driver, video_path, caption)
            if success:
                uploaded.add(url)
                save_uploaded(uploaded)
                count += 1
                if count < UPLOADS_PER_RUN and count < len(pending):
                    mins = DELAY_BETWEEN // 60
                    print(f"  ⏳ Waiting {mins} min before next upload...")
                    time.sleep(DELAY_BETWEEN)
            else:
                print("  ✗ Skipping — will retry next run")
    finally:
        driver.quit()

    print(f"\n[✓] Done. Total uploaded so far: {len(uploaded)}")


if __name__ == "__main__":
    main()

