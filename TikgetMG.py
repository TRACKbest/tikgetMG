"""
TikTok Mass Downloader - GUI Version
Downloads all videos/images from a list of TikTok usernames.
Opens Chrome browser, solves CAPTCHA once, then downloads everything.

NO API used = NO rate limiting!

Requirements:
    pip install playwright
    playwright install chromium

Usage:
    python tiktok_mass_downloader.py
"""

import asyncio
import os
import re
import sys
import time
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
from pathlib import Path
from datetime import datetime
from typing import Optional, List

try:
    from playwright.async_api import async_playwright
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Playwright manquant",
        "Playwright n'est pas installe!\n\n"
        "Ouvrez un terminal et tapez:\n"
        "  pip install playwright\n"
        "  playwright install chromium\n\n"
        "Puis relancez ce programme."
    )
    sys.exit(1)


# ============================================================
# DEFAULT CONFIGURATION
# ============================================================

DEFAULT_USERNAMES = [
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


# ============================================================
# DOWNLOADER ENGINE (runs in a background thread)
# ============================================================

class TikTokDownloader:
    def __init__(self, app):
        self.app = app
        self.running = False
        self.captcha_event = threading.Event()

    def log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.app.log(f"[{ts}] {msg}")

    def folder_already_has_media(self, folder: Path) -> int:
        """Count existing media files in a folder (mp4, jpeg, webp, png)."""
        count = 0
        if folder.exists():
            for f in folder.iterdir():
                if f.suffix.lower() in ('.mp4', '.jpeg', '.jpg', '.webp', '.png'):
                    if f.stat().st_size > 1000:
                        count += 1
        return count

    async def scrape_user_profile(self, page, username: str) -> List[dict]:
        """Open a TikTok profile in Chrome and scrape all video/photo links."""
        url = f"https://www.tiktok.com/@{username}"
        self.log(f"  Ouverture de {url} ...")

        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(4000)
        except Exception as e:
            self.log(f"  Impossible de charger le profil: {e}")
            return []

        # Detect CAPTCHA and wait for user
        for attempt in range(3):
            page_text = await page.evaluate("document.body.innerText || ''")

            has_captcha = await page.evaluate("""() => {
                const body = document.body.innerHTML || '';
                return body.includes('captcha') || body.includes('Captcha') ||
                       body.includes('verify') || body.includes('Verify') ||
                       !!document.querySelector('[class*="captcha"]') ||
                       !!document.querySelector('#captcha_container');
            }""")

            if has_captcha:
                self.log(f"  ⚠ CAPTCHA detecte! Resolvez-le dans Chrome.")
                self.app.show_captcha_prompt(username)
                self.captcha_event.clear()
                self.captcha_event.wait()
                if not self.running:
                    return []
                await page.wait_for_timeout(2000)
                # Reload the profile
                await page.goto(url, timeout=30000, wait_until="domcontentloaded")
                await page.wait_for_timeout(4000)
                continue
            break

        # Check if profile exists
        page_text = await page.evaluate("document.body.innerText || ''")
        if "Couldn't find this account" in page_text or "This account is private" in page_text:
            self.log(f"  Profil introuvable ou prive")
            return []

        # Check for video/photo links
        has_content = await page.evaluate("""() => {
            return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length > 0;
        }""")

        if not has_content:
            # Wait longer and retry (might still be loading)
            await page.wait_for_timeout(5000)
            has_content = await page.evaluate("""() => {
                return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length > 0;
            }""")

        if not has_content:
            # One last try: reload and wait
            self.log(f"  Aucun contenu visible, nouvelle tentative...")
            await page.reload(timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(5000)
            has_content = await page.evaluate("""() => {
                return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length > 0;
            }""")

        if not has_content:
            self.log(f"  Aucun contenu sur ce profil")
            return []

        # Scroll to load all content
        self.log(f"  Chargement de tout le contenu...")
        prev_count = 0
        no_change = 0

        for _ in range(100):
            if not self.running:
                return []
            count = await page.evaluate("""() => {
                return document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]').length;
            }""")
            if count == prev_count:
                no_change += 1
                if no_change >= 3:
                    break
            else:
                no_change = 0
                prev_count = count
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(1500)

        # Extract all media links
        results = await page.evaluate("""() => {
            const results = [];
            const links = document.querySelectorAll('a[href*="/video/"], a[href*="/photo/"]');
            links.forEach(link => {
                const url = link.href;
                const match = url.match(/\\/(video|photo)\\/(\\d+)/);
                const mediaId = match ? match[2] : '';
                const mediaType = match ? match[1] : 'video';
                if (mediaId && !results.find(r => r.id === mediaId)) {
                    results.push({ id: mediaId, url: url, type: mediaType });
                }
            });
            return results;
        }""")

        self.log(f"  {len(results)} elements trouves")
        return results

    async def download_media_from_page(self, page, item: dict, save_folder: Path, index: int) -> dict:
        """Navigate to a video/photo page, capture media from network."""
        result = {"success": False, "desc": "", "type": "video", "files": []}
        video_responses = []
        image_responses = []

        async def on_response(response):
            url = response.url
            ct = response.headers.get('content-type', '')

            if 'video/mp4' in ct and 'webapp-desktop' not in url and 'tiktok' in url:
                try:
                    body = await response.body()
                    if len(body) > 50000:
                        video_responses.append((url, body, len(body)))
                except:
                    pass

            elif ('image/jpeg' in ct or 'image/webp' in ct or 'image/png' in ct):
                if 'tiktok' in url and 'cover' not in url and 'avatar' not in url and 'musically' not in url:
                    try:
                        body = await response.body()
                        if len(body) > 20000:
                            image_responses.append((url, body, len(body)))
                    except:
                        pass

        try:
            page.on("response", on_response)
            await page.goto(item['url'], timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)

            try:
                vid = page.locator("video")
                if await vid.count() > 0:
                    await vid.first.click()
            except:
                pass

            await page.wait_for_timeout(6000)
            page.remove_listener("response", on_response)

            # Get real caption
            desc = await page.evaluate("""() => {
                const sels = [
                    'h1[data-e2e="video-desc"]',
                    '[data-e2e="browse-video-desc"]',
                    '[data-e2e="video-desc"]',
                    'span[class*="SpanText"]',
                ];
                for (const s of sels) {
                    const el = document.querySelector(s);
                    if (el && el.innerText.trim()) return el.innerText.trim();
                }
                return '';
            }""")
            result["desc"] = desc

            # Detect photo post
            is_photo = await page.evaluate("""() => {
                const hasVideo = document.querySelector('video');
                const hasPhoto = document.querySelector('[class*="PhotoSwiper"]') ||
                                 document.querySelector('[class*="image-card"]') ||
                                 document.querySelector('[data-e2e="photo-detail"]') ||
                                 document.querySelector('[class*="DivPhotoContainer"]');
                return !hasVideo || !!hasPhoto;
            }""")

            if is_photo and image_responses:
                result["type"] = "photo"
                for i, (url, body, size) in enumerate(image_responses):
                    ext = "webp" if 'webp' in url else ("png" if 'png' in url else "jpeg")
                    fname = f"{index}_{i}.{ext}"
                    fpath = save_folder / fname
                    with open(fpath, "wb") as f:
                        f.write(body)
                    result["files"].append(fname)
                    self.log(f"    Photo sauvee: {fname} ({size/1024:.0f} KB)")
                result["success"] = True

            elif video_responses:
                largest = max(video_responses, key=lambda x: x[2])
                fname = f"{index}.mp4"
                fpath = save_folder / fname
                with open(fpath, "wb") as f:
                    f.write(largest[1])
                result["files"].append(fname)
                result["type"] = "video"
                result["success"] = True
                self.log(f"    Video sauvee: {fname} ({largest[2]/1024:.0f} KB)")

            elif image_responses:
                result["type"] = "photo"
                for i, (url, body, size) in enumerate(image_responses):
                    ext = "webp" if 'webp' in url else ("png" if 'png' in url else "jpeg")
                    fname = f"{index}_{i}.{ext}"
                    fpath = save_folder / fname
                    with open(fpath, "wb") as f:
                        f.write(body)
                    result["files"].append(fname)
                    self.log(f"    Photo sauvee: {fname} ({size/1024:.0f} KB)")
                result["success"] = True

        except Exception as e:
            self.log(f"    Erreur: {e}")

        return result

    async def process_username(self, page, username: str, download_folder: Path) -> dict:
        """Process all media for one username."""
        user_folder = download_folder / username

        # Resume check: if folder exists with media files, skip
        existing = self.folder_already_has_media(user_folder)
        if existing > 0:
            self.log(f"  Deja telecharge ({existing} fichiers), on passe!")
            return {"total": existing, "downloaded": existing, "failed": 0, "skipped": True}

        media_items = await self.scrape_user_profile(page, username)

        if not media_items:
            return {"total": 0, "downloaded": 0, "failed": 0}

        user_folder.mkdir(parents=True, exist_ok=True)

        links_file = user_folder / f"{username}_combined_links.txt"
        with open(links_file, 'w', encoding='utf-8') as f:
            for item in media_items:
                f.write(f"{item['url']}\n")

        downloaded = 0
        failed = 0

        for index, item in enumerate(media_items, 1):
            if not self.running:
                break

            self.log(f"  [{index}/{len(media_items)}] {item['type']} - ID: {item['id']}")

            # Per-file resume check
            video_path = user_folder / f"{index}.mp4"
            has_existing = video_path.exists() and video_path.stat().st_size > 1000
            if not has_existing:
                for ext in ('jpeg', 'webp', 'png'):
                    p = user_folder / f"{index}_0.{ext}"
                    if p.exists() and p.stat().st_size > 1000:
                        has_existing = True
                        break
            if has_existing:
                self.log(f"    Deja telecharge, on passe")
                downloaded += 1
                continue

            result = await self.download_media_from_page(page, item, user_folder, index)

            if result["success"]:
                caption = result["desc"] or "Pas de legende"
                caption_file = user_folder / f"{index}.txt"
                with open(caption_file, 'w', encoding='utf-8') as f:
                    f.write(caption)
                downloaded += 1
            else:
                self.log(f"    ECHEC - media non capture")
                failed += 1

            await asyncio.sleep(1)

        self.log(f"  Termine @{username}: {downloaded}/{len(media_items)} telecharges, {failed} echoues")
        return {"total": len(media_items), "downloaded": downloaded, "failed": failed}

    async def run_async(self, usernames: List[str], download_folder: Path):
        """Main async download loop."""
        self.running = True
        results = {}

        async with async_playwright() as p:
            self.log("Lancement de Chrome...")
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
            await context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', { get: () => false });
            """)

            page = await context.new_page()

            # Open TikTok for initial CAPTCHA
            self.log("Ouverture de TikTok...")
            await page.goto("https://www.tiktok.com/", timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)

            # Prompt for first CAPTCHA
            self.log("En attente de la resolution du CAPTCHA...")
            self.app.show_captcha_prompt("TikTok (premiere fois)")
            self.captcha_event.clear()
            self.captcha_event.wait()

            if not self.running:
                await browser.close()
                return

            self.log("CAPTCHA OK! Demarrage des telechargements...\n")

            for i, username in enumerate(usernames, 1):
                if not self.running:
                    break

                self.app.update_progress(i, len(usernames), username)
                self.log(f"\n{'='*50}")
                self.log(f"[{i}/{len(usernames)}] @{username}")
                self.log(f"{'='*50}")

                try:
                    result = await self.process_username(page, username, download_folder)
                    results[username] = result
                except Exception as e:
                    self.log(f"Erreur @{username}: {e}")
                    results[username] = {"total": 0, "downloaded": 0, "failed": -1}

            await browser.close()

        # Summary
        self.log(f"\n{'='*50}")
        self.log("RESUME FINAL")
        self.log(f"{'='*50}")
        total_dl = 0
        total_fail = 0
        total_found = 0
        for username, r in results.items():
            dl = r.get('downloaded', 0)
            fl = r.get('failed', 0)
            tt = r.get('total', 0)
            skipped = r.get('skipped', False)
            total_dl += dl
            total_fail += fl
            total_found += tt
            if skipped:
                self.log(f"  @{username}: deja telecharge ({dl} fichiers)")
            elif tt == 0:
                self.log(f"  @{username}: aucun contenu")
            else:
                self.log(f"  @{username}: {dl}/{tt} telecharges, {fl} echoues")

        self.log(f"\n  TOTAL: {total_dl} telecharges, {total_fail} echoues")
        self.log(f"  Dossier: {download_folder}")

        summary_file = download_folder / "download_summary.txt"
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write(f"TikTok Mass Download - Resume\n")
            f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"{'='*50}\n\n")
            for username, r in results.items():
                dl = r.get('downloaded', 0)
                fl = r.get('failed', 0)
                tt = r.get('total', 0)
                skipped = r.get('skipped', False)
                if skipped:
                    f.write(f"@{username}: deja telecharge ({dl} fichiers)\n")
                elif tt == 0:
                    f.write(f"@{username}: aucun contenu\n")
                else:
                    f.write(f"@{username}: {dl}/{tt} telecharges, {fl} echoues\n")
            f.write(f"\nTotal: {total_dl} telecharges, {total_fail} echoues\n")

        self.log(f"  Resume sauve: {summary_file}")
        self.log("\nTermine!")
        self.running = False
        self.app.on_download_finished()

    def start(self, usernames, download_folder):
        """Start the download in a background thread."""
        def _run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self.run_async(usernames, download_folder))
            loop.close()
        thread = threading.Thread(target=_run, daemon=True)
        thread.start()

    def stop(self):
        self.running = False
        self.captcha_event.set()

    def confirm_captcha(self):
        self.captcha_event.set()


# ============================================================
# TKINTER GUI
# ============================================================

class TikTokApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("TikTok Mass Downloader")
        self.root.geometry("900x700")
        self.root.configure(bg="#1a1a2e")
        self.root.minsize(750, 550)

        self.downloader = TikTokDownloader(self)
        self.download_folder = Path.home() / "Desktop" / "TikTokDownloads"

        self._build_ui()

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use('clam')

        # Colors
        BG = "#1a1a2e"
        BG2 = "#16213e"
        FG = "#e0e0e0"
        ACCENT = "#e94560"
        ACCENT2 = "#0f3460"
        GREEN = "#4ecca3"

        style.configure("Title.TLabel", background=BG, foreground=ACCENT,
                         font=("Segoe UI", 18, "bold"))
        style.configure("Sub.TLabel", background=BG, foreground=FG,
                         font=("Segoe UI", 10))
        style.configure("Info.TLabel", background=BG, foreground="#aaa",
                         font=("Segoe UI", 9))
        style.configure("Status.TLabel", background=BG, foreground=GREEN,
                         font=("Segoe UI", 10, "bold"))

        style.configure("Accent.TButton", background=ACCENT, foreground="white",
                         font=("Segoe UI", 11, "bold"), padding=(15, 8))
        style.map("Accent.TButton",
                  background=[("active", "#c73e54"), ("disabled", "#555")])

        style.configure("Green.TButton", background=GREEN, foreground="#1a1a2e",
                         font=("Segoe UI", 11, "bold"), padding=(15, 8))
        style.map("Green.TButton",
                  background=[("active", "#3db88a"), ("disabled", "#555")])

        style.configure("Stop.TButton", background="#ff6b6b", foreground="white",
                         font=("Segoe UI", 11, "bold"), padding=(15, 8))
        style.map("Stop.TButton",
                  background=[("active", "#e05555"), ("disabled", "#555")])

        style.configure("Folder.TButton", background=ACCENT2, foreground=FG,
                         font=("Segoe UI", 9), padding=(8, 4))
        style.map("Folder.TButton",
                  background=[("active", "#1a4a80")])

        style.configure("Captcha.TButton", background="#f7b731", foreground="#1a1a2e",
                         font=("Segoe UI", 12, "bold"), padding=(20, 10))
        style.map("Captcha.TButton",
                  background=[("active", "#e0a82b"), ("disabled", "#555")])

        style.configure("Custom.Horizontal.TProgressbar",
                         background=GREEN, troughcolor=BG2)

        # ---- Header ----
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=20, pady=(15, 5))

        ttk.Label(header, text="TikTok Mass Downloader", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="Videos & Photos - Sans rate limit", style="Sub.TLabel").pack(side="left", padx=(15, 0), pady=(5, 0))

        # ---- Folder selector ----
        folder_frame = tk.Frame(self.root, bg=BG)
        folder_frame.pack(fill="x", padx=20, pady=(5, 5))

        ttk.Label(folder_frame, text="Dossier:", style="Sub.TLabel").pack(side="left")
        self.folder_var = tk.StringVar(value=str(self.download_folder))
        folder_entry = tk.Entry(folder_frame, textvariable=self.folder_var,
                                font=("Consolas", 10), bg=BG2, fg=FG,
                                insertbackground=FG, relief="flat", bd=2)
        folder_entry.pack(side="left", fill="x", expand=True, padx=(8, 5))
        ttk.Button(folder_frame, text="Parcourir", style="Folder.TButton",
                   command=self._browse_folder).pack(side="right")

        # ---- Main content: Left (usernames) + Right (log) ----
        content = tk.Frame(self.root, bg=BG)
        content.pack(fill="both", expand=True, padx=20, pady=5)

        # Left panel: usernames
        left = tk.Frame(content, bg=BG)
        left.pack(side="left", fill="both", expand=False)

        ttk.Label(left, text="Usernames (un par ligne):", style="Sub.TLabel").pack(anchor="w")
        self.username_text = scrolledtext.ScrolledText(
            left, width=25, height=20,
            font=("Consolas", 10), bg=BG2, fg=FG,
            insertbackground=FG, relief="flat", bd=2,
            selectbackground=ACCENT, selectforeground="white"
        )
        self.username_text.pack(fill="both", expand=True, pady=(3, 0))
        self.username_text.insert("1.0", "\n".join(DEFAULT_USERNAMES))

        user_count_frame = tk.Frame(left, bg=BG)
        user_count_frame.pack(fill="x", pady=(3, 0))
        self.user_count_label = ttk.Label(user_count_frame,
                                          text=f"{len(DEFAULT_USERNAMES)} utilisateurs",
                                          style="Info.TLabel")
        self.user_count_label.pack(side="left")
        self.username_text.bind("<KeyRelease>", self._update_user_count)

        # Right panel: log
        right = tk.Frame(content, bg=BG)
        right.pack(side="right", fill="both", expand=True, padx=(10, 0))

        ttk.Label(right, text="Journal:", style="Sub.TLabel").pack(anchor="w")
        self.log_text = scrolledtext.ScrolledText(
            right, height=20,
            font=("Consolas", 9), bg="#0d1117", fg="#c9d1d9",
            insertbackground=FG, relief="flat", bd=2, state="disabled",
            selectbackground=ACCENT, selectforeground="white"
        )
        self.log_text.pack(fill="both", expand=True, pady=(3, 0))

        # ---- Progress section ----
        progress_frame = tk.Frame(self.root, bg=BG)
        progress_frame.pack(fill="x", padx=20, pady=(5, 5))

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame, variable=self.progress_var,
            maximum=100, style="Custom.Horizontal.TProgressbar"
        )
        self.progress_bar.pack(fill="x", pady=(0, 3))

        self.status_label = ttk.Label(progress_frame, text="Pret a demarrer",
                                      style="Status.TLabel")
        self.status_label.pack(anchor="w")

        # ---- CAPTCHA banner (hidden by default) ----
        self.captcha_frame = tk.Frame(self.root, bg="#f7b731")
        self.captcha_label = tk.Label(
            self.captcha_frame,
            text="",
            font=("Segoe UI", 11, "bold"), bg="#f7b731", fg="#1a1a2e"
        )
        self.captcha_label.pack(side="left", padx=15, pady=8)
        self.captcha_btn = ttk.Button(
            self.captcha_frame, text="CAPTCHA OK - Continuer",
            style="Captcha.TButton", command=self._on_captcha_ok
        )
        self.captcha_btn.pack(side="right", padx=15, pady=8)

        # ---- Buttons ----
        btn_frame = tk.Frame(self.root, bg=BG)
        btn_frame.pack(fill="x", padx=20, pady=(5, 15))

        self.start_btn = ttk.Button(btn_frame, text="Demarrer",
                                    style="Green.TButton", command=self._start)
        self.start_btn.pack(side="left", padx=(0, 10))

        self.stop_btn = ttk.Button(btn_frame, text="Arreter",
                                   style="Stop.TButton", command=self._stop,
                                   state="disabled")
        self.stop_btn.pack(side="left")

        ttk.Label(btn_frame,
                  text="pip install playwright && playwright install chromium",
                  style="Info.TLabel").pack(side="right")

    def _browse_folder(self):
        folder = filedialog.askdirectory(title="Choisir le dossier de telechargement")
        if folder:
            self.folder_var.set(folder)

    def _update_user_count(self, event=None):
        text = self.username_text.get("1.0", "end").strip()
        names = [n.strip() for n in text.split("\n") if n.strip()]
        self.user_count_label.config(text=f"{len(names)} utilisateurs")

    def _get_usernames(self):
        text = self.username_text.get("1.0", "end").strip()
        names = [n.strip().lstrip("@") for n in text.split("\n") if n.strip()]
        return list(dict.fromkeys(names))

    def _start(self):
        usernames = self._get_usernames()
        if not usernames:
            messagebox.showwarning("Attention", "Ajoutez au moins un nom d'utilisateur!")
            return

        folder = Path(self.folder_var.get())
        folder.mkdir(parents=True, exist_ok=True)
        self.download_folder = folder

        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.username_text.config(state="disabled")
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")
        self.progress_var.set(0)

        self.downloader = TikTokDownloader(self)
        self.downloader.start(usernames, folder)

    def _stop(self):
        self.downloader.stop()
        self.status_label.config(text="Arret en cours...")
        self.stop_btn.config(state="disabled")

    def _on_captcha_ok(self):
        self.captcha_frame.pack_forget()
        self.downloader.confirm_captcha()

    def log(self, msg: str):
        def _do():
            self.log_text.config(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.config(state="disabled")
        self.root.after(0, _do)

    def show_captcha_prompt(self, username: str):
        def _do():
            self.captcha_label.config(
                text=f"CAPTCHA detecte pour @{username} - Resolvez-le dans Chrome puis cliquez:"
            )
            self.captcha_frame.pack(fill="x", padx=20, pady=(0, 5),
                                     before=self.root.winfo_children()[-1])
            self.status_label.config(text=f"En attente du CAPTCHA...")
        self.root.after(0, _do)

    def update_progress(self, current: int, total: int, username: str):
        def _do():
            pct = (current / total) * 100 if total else 0
            self.progress_var.set(pct)
            self.status_label.config(text=f"[{current}/{total}] @{username}")
        self.root.after(0, _do)

    def on_download_finished(self):
        def _do():
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            self.username_text.config(state="normal")
            self.status_label.config(text="Termine!")
            self.progress_var.set(100)
        self.root.after(0, _do)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = TikTokApp()
    app.run()
