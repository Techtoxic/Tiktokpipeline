"""
STEP 2: Download all Facebook Reels using yt-dlp
Reads reel_urls.json produced by step 1.

Requirements:
    pip install yt-dlp
    Browser cookies exported to facebook_cookies.txt
    (Use extension: "Get cookies.txt LOCALLY" for Chrome/Firefox)
"""

import json
import time
import yt_dlp
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────
INPUT_FILE   = "reel_urls.json"
OUTPUT_DIR   = "downloads"
COOKIES_FILE = "facebook_cookies.txt"   # export from your browser
DELAY_SECS   = 2                         # polite delay between downloads
# ─────────────────────────────────────────────────────────────────────────────

YDL_OPTS = {
    "cookiefile": COOKIES_FILE,
    "outtmpl": f"{OUTPUT_DIR}/%(id)s_%(title).60s.%(ext)s",
    "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
    "merge_output_format": "mp4",
    "quiet": False,
    "no_warnings": False,
    "retries": 3,
    "fragment_retries": 3,
    "postprocessors": [{
        "key": "FFmpegVideoConvertor",
        "preferedformat": "mp4",       # TikTok prefers mp4
    }],
    # Write metadata so we can reuse title/description later
    "writeinfojson": True,
    "writethumbnail": False,
}


def download_all(urls: list[str]) -> dict[str, str]:
    """
    Returns a dict: { reel_url -> local_file_path }
    """
    Path(OUTPUT_DIR).mkdir(exist_ok=True)
    url_to_file: dict[str, str] = {}

    for i, url in enumerate(urls, 1):
        print(f"\n[{i}/{len(urls)}] Downloading: {url}")
        try:
            with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info).replace(".webm", ".mp4").replace(".mkv", ".mp4")
                url_to_file[url] = filename
                print(f"    ✓ Saved: {filename}")
        except Exception as e:
            print(f"    ✗ Failed: {e}")
            url_to_file[url] = None

        time.sleep(DELAY_SECS)

    return url_to_file


def main() -> None:
    urls = json.loads(Path(INPUT_FILE).read_text())
    print(f"[+] {len(urls)} reels to download")

    mapping = download_all(urls)

    # Save mapping for step 3
    success = {k: v for k, v in mapping.items() if v}
    failed  = [k for k, v in mapping.items() if not v]

    Path("download_manifest.json").write_text(json.dumps(success, indent=2))
    print(f"\n[✓] Downloaded: {len(success)}  |  Failed: {len(failed)}")
    if failed:
        print("Failed URLs:")
        for u in failed:
            print(f"  {u}")


if __name__ == "__main__":
    main()