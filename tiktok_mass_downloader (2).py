"""
TikTok Mass Downloader by Username
Downloads all videos/images from a list of TikTok usernames.
Opens Chrome browser to scrape profiles, then downloads via TikTok API.

Requirements:
    pip install requests playwright
    playwright install chromium

Usage:
    python tiktok_mass_downloader.py
"""

import asyncio
import json
import os
import re
import sys
import time
import requests
from pathlib import Path
from datetime import datetime
from typing import Optional, List

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("ERROR: Playwright not installed!")
    print("Run these commands:")
    print("  pip install playwright")
    print("  playwright install chromium")
    sys.exit(1)

# ============================================================
# CONFIGURATION
# ============================================================

USERNAMES = [
    "evericdarkman",
    "albertgrisman",
    "xaviermorrejeau",
    "thomaslaurens23",
    "sophiaadams545",
    "tabitha_reaginn",
    "kailywright_",
    "kenziedavide_",
    "ivonnebayerie",
    "camarariia_",
    "xosameerah_",
    "alexapalmbeach_",
    "desymaus",
    "notelowynallen",
    "unblock_mejustice",
    "muler_julia",
    "tabith.reagin",
    "riomii_amor",
    "geminiru55",
    "itssi_nakaij",
    "schwarzwaldmarry",
    "muller.juliaa",
    "yseelia_",
    "becki_kofi",
    "imsarah_bearah",
    "margo_tordjman",
    "sereenahdzz_",
    "ayden_harrison_",
    "reneesmaldone_",
    "closingwithchelse_",
    "annanorthlaine_",
    "jimimikes_",
    "lisaaxbecker_",
    "debbieagain_",
]

# Download folder
DOWNLOAD_FOLDER = Path.home() / "Desktop" / "TikTokDownloads"

# Delay between API calls (seconds) - increase if rate limited
API_DELAY = 5

# Delay between downloading each media (seconds)
DOWNLOAD_DELAY = 2

# ============================================================
# CODE
# ============================================================

TIKTOK_API_URL = "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/feed/"

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
}

USERNAMES = list(dict.fromkeys(USERNAMES))

last_api_call = 0


def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


async def scrape_user_profile(page, username: str) -> List[dict]:
    """Open a TikTok profile in Chrome and scrape all video/photo links."""
    url = f"https://www.tiktok.com/@{username}"
    log(f"  Opening {url} in Chrome...")

    try:
        await page.goto(url, timeout=30000, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)
    except Exception as e:
        log(f"  Could not load profile: {e}")
        return []

    # ============================================================
    # CAPTCHA VERIFICATION - Wait for user to solve it
    # ============================================================
    print("\n" + "*" * 60)
    print(f"*  PROFIL: @{username}")
    print(f"*  Resolvez le CAPTCHA dans Chrome si necessaire.")
    print(f"*  Quand c'est fait, appuyez sur [ENTREE] pour continuer.")
    print("*" * 60)
    await asyncio.get_event_loop().run_in_executor(None, input, ">>> Appuyez sur ENTREE quand le CAPTCHA est OK: ")
    print("  OK! Extraction des liens en cours...\n")

    # Wait a moment after user confirms
    await page.wait_for_timeout(2000)

    # Check if profile exists
    page_text = await page.evaluate("document.body.innerText")
    if "Couldn't find this account" in page_text or "This account is private" in page_text:
        log(f"  Profile not found or private: @{username}")
        return []

    # Check if there's a video grid
    has_videos = await page.evaluate("""() => {
        return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length > 0;
    }""")

    if not has_videos:
        # Wait a bit more and retry
        await page.wait_for_timeout(3000)
        has_videos = await page.evaluate("""() => {
            return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length > 0;
        }""")

    if not has_videos:
        log(f"  No videos visible on profile @{username}")
        return []

    # Scroll down to load all videos
    log(f"  Scrolling to load all videos...")
    prev_count = 0
    no_change_count = 0
    max_scrolls = 100

    for scroll in range(max_scrolls):
        current_count = await page.evaluate("""() => {
            return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length;
        }""")

        if current_count == prev_count:
            no_change_count += 1
            if no_change_count >= 3:
                break
        else:
            no_change_count = 0
            prev_count = current_count

        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(1500)

    # Extract all video/photo URLs with captions
    results = await page.evaluate("""() => {
        const results = [];
        const links = document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]');
        links.forEach(link => {
            const url = link.href;
            let caption = '';

            // Try to get caption from parent container
            const container = link.closest('[class*="DivItemContainer"]') ||
                              link.closest('[data-e2e="user-post-item"]') ||
                              link.parentElement;
            if (container) {
                const descEl = container.querySelector('[data-e2e="video-desc"]') ||
                               container.querySelector('span[class*="SpanText"]') ||
                               container.querySelector('img[alt]');
                if (descEl) {
                    caption = descEl.innerText || descEl.alt || '';
                }
            }

            // Extract media ID from URL
            const match = url.match(/\/(video|photo)\/(\d+)/);
            const mediaId = match ? match[2] : '';

            if (mediaId && !results.find(r => r.id === mediaId)) {
                results.push({
                    id: mediaId,
                    url: url,
                    caption: caption.trim(),
                    type: match ? match[1] : 'video'
                });
            }
        });
        return results;
    }""")

    log(f"  Found {len(results)} videos/photos on profile")
    return results


def get_media_from_api(media_id: str, retries: int = 3) -> Optional[dict]:
    """Get media download URLs from TikTok mobile API."""
    global last_api_call

    elapsed = time.time() - last_api_call
    if elapsed < API_DELAY:
        time.sleep(API_DELAY - elapsed)

    try:
        api_url = (
            f"{TIKTOK_API_URL}?aweme_id={media_id}"
            f"&iid=7238789370386695942"
            f"&device_id=7238787983025079814"
            f"&resolution=1080*2400"
            f"&channel=googleplay"
            f"&app_name=musical_ly"
            f"&version_code=350103"
            f"&device_platform=android"
            f"&device_type=Pixel+7"
            f"&os_version=13"
        )

        last_api_call = time.time()
        response = requests.get(api_url, headers=HEADERS, timeout=30)

        if response.status_code == 429:
            if retries > 0:
                wait_time = 30 + (3 - retries) * 30
                log(f"    Rate limited, waiting {wait_time}s...")
                time.sleep(wait_time)
                return get_media_from_api(media_id, retries - 1)
            log("    Rate limit exceeded, skipping.")
            return None

        response.raise_for_status()
        json_data = response.json()

        if not json_data.get('aweme_list'):
            return None

        aweme = json_data['aweme_list'][0]

        # Video URL (no watermark)
        play_urls = aweme.get('video', {}).get('play_addr', {}).get('url_list', [])
        video_url = play_urls[0] if play_urls else ""

        # Images (carousel/photo posts)
        images = []
        if 'image_post_info' in aweme:
            for img in aweme['image_post_info'].get('images', []):
                img_urls = img.get('display_image', {}).get('url_list', [])
                if img_urls:
                    images.append(img_urls[0])

        desc = aweme.get('desc', '')

        if not video_url and not images:
            return None

        return {
            "video_url": video_url,
            "images": images,
            "desc": desc,
        }
    except requests.exceptions.JSONDecodeError:
        return None
    except Exception as e:
        log(f"    API error: {e}")
        return None


def download_file(url: str, file_path: Path) -> bool:
    """Download a file from URL."""
    try:
        response = requests.get(url, headers=HEADERS, stream=True, timeout=120)
        response.raise_for_status()
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        return True
    except Exception as e:
        log(f"    Download error: {e}")
        if file_path.exists():
            file_path.unlink()
        return False


async def process_username(page, username: str) -> dict:
    """Scrape profile and download all media for one username."""
    log(f"\n{'='*60}")
    log(f"Processing: @{username}")
    log(f"{'='*60}")

    # Step 1: Scrape profile to get video/photo links
    media_items = await scrape_user_profile(page, username)

    if not media_items:
        log(f"  No media found for @{username}")
        return {"total": 0, "downloaded": 0, "failed": 0}

    # Create user folder
    user_folder = DOWNLOAD_FOLDER / username
    user_folder.mkdir(parents=True, exist_ok=True)

    # Save all links
    links_file = user_folder / f"{username}_combined_links.txt"
    with open(links_file, 'w', encoding='utf-8') as f:
        for item in media_items:
            f.write(f"{item['url']}\n")

    # Step 2: Download each media
    downloaded = 0
    failed = 0

    for index, item in enumerate(media_items, 1):
        media_id = item['id']
        caption = item.get('caption', '')

        log(f"  [{index}/{len(media_items)}] ID: {media_id}")

        # Check if already downloaded (resume support)
        video_path = user_folder / f"{index}.mp4"
        img_path = user_folder / f"{index}_0.jpeg"
        if video_path.exists() or img_path.exists():
            log(f"    Already downloaded, skipping")
            downloaded += 1
            continue

        # Get download URL from TikTok API
        media = get_media_from_api(media_id)

        if not media:
            log(f"    Could not get download URL, skipping")
            failed += 1
            time.sleep(1)
            continue

        # Save caption
        final_caption = media.get('desc', '') or caption or "No Title"
        caption_file = user_folder / f"{index}.txt"
        with open(caption_file, 'w', encoding='utf-8') as f:
            f.write(final_caption)

        # Download video
        if media['video_url']:
            log(f"    Downloading video: {index}.mp4")
            if download_file(media['video_url'], video_path):
                size_mb = video_path.stat().st_size / (1024 * 1024)
                log(f"    OK ({size_mb:.1f} MB)")
                downloaded += 1
            else:
                log(f"    FAILED")
                failed += 1

        # Download images
        if media['images']:
            for i, img_url in enumerate(media['images']):
                img_filename = f"{index}_{i}.jpeg"
                img_path_i = user_folder / img_filename
                log(f"    Downloading image: {img_filename}")
                if download_file(img_url, img_path_i):
                    log(f"    OK")
                else:
                    log(f"    FAILED")
            if not media['video_url']:
                downloaded += 1

        time.sleep(DOWNLOAD_DELAY)

    log(f"  Done @{username}: {downloaded} downloaded, {failed} failed out of {len(media_items)}")
    return {"total": len(media_items), "downloaded": downloaded, "failed": failed}


async def main():
    log("=" * 60)
    log("TikTok Mass Downloader by Username")
    log("=" * 60)
    log(f"Usernames to process: {len(USERNAMES)}")
    log(f"Download folder: {DOWNLOAD_FOLDER}")
    log("")

    DOWNLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

    results = {}

    async with async_playwright() as p:
        log("Launching Chrome browser...")
        browser = await p.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ]
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )

        # Remove webdriver detection
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
        """)

        page = await context.new_page()
        log("Chrome browser ready!\n")

        for i, username in enumerate(USERNAMES, 1):
            log(f">>> Progress: {i}/{len(USERNAMES)} users <<<")
            try:
                result = await process_username(page, username)
                results[username] = result
            except KeyboardInterrupt:
                log("\nInterrupted! Saving progress...")
                results[username] = {"total": 0, "downloaded": 0, "failed": 0}
                break
            except Exception as e:
                log(f"Unexpected error with @{username}: {e}")
                results[username] = {"total": 0, "downloaded": 0, "failed": -1}

        await browser.close()

    # Summary
    log(f"\n{'='*60}")
    log("DOWNLOAD SUMMARY")
    log(f"{'='*60}")
    total_dl = 0
    total_fail = 0
    total_found = 0
    for username, r in results.items():
        dl = r.get('downloaded', 0)
        fl = r.get('failed', 0)
        tt = r.get('total', 0)
        total_dl += dl
        total_fail += fl
        total_found += tt
        if tt == 0:
            log(f"  @{username}: no videos found")
        else:
            log(f"  @{username}: {dl}/{tt} downloaded, {fl} failed")

    log(f"\n  TOTAL: {total_dl} downloaded, {total_fail} failed, {total_found} found")
    log(f"  Files saved in: {DOWNLOAD_FOLDER}")

    # Save summary
    summary_file = DOWNLOAD_FOLDER / "download_summary.txt"
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write(f"TikTok Mass Download Summary\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"{'='*60}\n\n")
        for username, r in results.items():
            dl = r.get('downloaded', 0)
            fl = r.get('failed', 0)
            tt = r.get('total', 0)
            if tt == 0:
                f.write(f"@{username}: no videos found\n")
            else:
                f.write(f"@{username}: {dl}/{tt} downloaded, {fl} failed\n")
        f.write(f"\nTotal: {total_dl} downloaded, {total_fail} failed, {total_found} found\n")

    log(f"  Summary saved to: {summary_file}")
    log("\nDone!")


if __name__ == "__main__":
    asyncio.run(main())
