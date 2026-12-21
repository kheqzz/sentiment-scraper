#!/usr/bin/env python3
"""
Main CLI for Sentiment Scraper Bot
"""

import argparse
import sys
import os
import json
import glob as _glob
from pathlib import Path

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scrapers.x_scraper import XScraper
from scrapers.tiktok_scraper import TikTokScraper
from utils.exporter import Exporter
from utils.helpers import generate_filename, item_key

def main():
    parser = argparse.ArgumentParser(
        description='Sentiment Scraper Bot - Scrape X (Twitter) & TikTok for research',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Scrape X only
  python main.py --keyword "prabowo dicuekin" --platform x --max 50
  
  # Scrape both platforms
  python main.py --keyword "prabowo dicuekin" --platform both --max 100
  
  # Scrape TikTok only with comments
  python main.py --keyword "prabowo dicuekin" --platform tiktok --max 30 --include-comments

  # Komentar saja: cari post dari keyword, kumpulkan komentarnya sampai 2000
  python main.py --keyword "prabowo dicuekin" --platform x --comments-only --max 2000 --max-posts 15 --file-name komentar_x_prabowo
        '''
    )
    
    parser.add_argument('--keyword', '-k', help='Keyword or theme to search for')
    parser.add_argument('--platform', '-p', choices=['x', 'tiktok', 'both'], default='both', help='Platform to scrape (default: both)')
    parser.add_argument('--max', '-m', type=int, default=100, help='Maximum number of posts per platform (default: 100)')
    parser.add_argument('--include-comments', action='store_true', help='Include comments (experimental)')
    parser.add_argument('--headless', action='store_true', default=True, help='Run in headless mode (default: True)')
    parser.add_argument('--no-headless', dest='headless', action='store_false', help='Run with browser visible')
    parser.add_argument('--storage-state', help='Path to Playwright storage_state JSON (logged-in session cookies)')
    parser.add_argument('--save-session', choices=['x', 'tiktok'], help='Open a browser to log in manually and save storage_state to --storage-state path')
    parser.add_argument('--output', '-o', help='Custom output filename')
    parser.add_argument('--convert-cookies', help='Convert a Cookie-Editor JSON export into a Playwright storage_state file (use with --storage-state output path)')
    parser.add_argument('--url', help='Direct video/tweet URL to scrape comments only (skips keyword search)')
    parser.add_argument('--comments-only', action='store_true', help='Ambil KOMENTAR saja: cari post dari keyword lalu kumpulkan komentarnya sampai --max (default: post)')
    parser.add_argument('--max-posts', type=int, default=200, help='Jumlah post/video sumber pada --comments-only (default: 20)')
    parser.add_argument('--min-year', type=int, help='Hanya simpan post/komentar dari tahun ini ke atas, mis. --min-year 2024 (waktu tidak diketahui tetap lolos)')
    parser.add_argument('--file-name', help='Nama file output tanpa ekstensi (mis. --file-name komentar_prabowo)')
    parser.add_argument('--resume', action='store_true', help='Continue previous scrape: skip duplicates and append to latest file')
    parser.add_argument('--extension-dir', help='Path to unpacked browser extension dir (e.g. NopeCHA automation build)')
    
    args = parser.parse_args()

    if not args.save_session and not args.convert_cookies and not args.keyword and not args.url:
        parser.error("--keyword/-k is required unless --save-session, --convert-cookies, or --url is used")

    if args.convert_cookies:
        import json
        src = json.load(open(args.convert_cookies))
        # Accept either a list of cookies or a dict with 'cookies'
        cookies_in = src.get('cookies', src) if isinstance(src, dict) else src
        out_cookies = []
        for c in cookies_in:
            out_cookies.append({
                'name': c.get('name'),
                'value': c.get('value'),
                'domain': c.get('domain'),
                'path': c.get('path', '/'),
                'expires': c.get('expirationDate', c.get('expires', -1)),
                'httpOnly': c.get('httpOnly', False),
                'secure': c.get('secure', False),
                'sameSite': {'no_restriction': 'None', 'lax': 'Lax', 'strict': 'Strict'}.get(str(c.get('sameSite', 'lax')).lower(), 'Lax'),
            })
        target = args.storage_state or f"{os.path.splitext(os.path.basename(args.convert_cookies))[0]}_session.json"
        json.dump({'cookies': out_cookies, 'origins': []}, open(target, 'w'))
        print(f"[CONVERT] Saved {len(out_cookies)} cookies to {target}")
        return
    if args.save_session:
        from playwright.sync_api import sync_playwright
        import time
        target = args.storage_state or f"session_{args.save_session}.json"
        url = "https://x.com/login" if args.save_session == 'x' else "https://www.tiktok.com/login"
        print(f"[SESSION] Opening browser for {args.save_session} login. Log in, then press Enter here to save.")
        with sync_playwright() as p:
            launch_args = ['--no-sandbox', '--disable-dev-shm-usage']
            if args.extension_dir and os.path.isdir(args.extension_dir):
                launch_args += [f"--disable-extensions-except={args.extension_dir}", f"--load-extension={args.extension_dir}"]
            try:
                browser = p.chromium.launch(channel='chrome', headless=False, args=launch_args)
            except Exception:
                browser = p.chromium.launch(headless=False, args=launch_args)
            context = browser.new_context()
            page = context.new_page()
            page.goto(url, timeout=60000)
            input("Press Enter after you have logged in...")
            context.storage_state(path=target)
            print(f"[SESSION] Saved to {target}")
            browser.close()
        return
    
    if args.url:
        all_data = []
        exporter = Exporter()
        if args.platform in ['tiktok', 'both']:
            print("[STARTING] TikTok comments scraper...")
            try:
                start_cursor = 0
                sidecar = None
                if args.resume:
                    start_cursor = 0
                    sc_path = os.path.join("data", "tiktok_comments.cursor")
                    if os.path.exists(sc_path):
                        try:
                            start_cursor = int(open(sc_path).read().strip())
                        except Exception:
                            start_cursor = 0
                ts = TikTokScraper(headless=args.headless, storage_state=args.storage_state, extension_dir=args.extension_dir, min_year=args.min_year)
                all_data.extend(ts.scrape_comments(args.url, args.max, start_cursor=start_cursor))
                # write sidecar cursor (always, to support future resume)
                if all_data and hasattr(ts, 'last_cursor'):
                    candidates = _glob.glob(os.path.join("data", "tiktok_*.json"))
                    latest = max(candidates, key=os.path.getmtime) if candidates else None
                    sc_path = os.path.join("data", "tiktok_comments.cursor")
                    try:
                        with open(sc_path, 'w') as f:
                            f.write(str(ts.last_cursor))
                    except Exception:
                        pass
            except Exception as e:
                print(f"[ERROR] {str(e)}")
        if args.platform == 'x':
            print("[STARTING] X comments scraper...")
            try:
                xs = XScraper(headless=args.headless, storage_state=args.storage_state, extension_dir=args.extension_dir, min_year=args.min_year)
                all_data.extend(xs.scrape_comments(args.url, args.max))
            except Exception as e:
                print(f"[ERROR] {str(e)}")
        if all_data:
            if args.resume:
                import json
                target_name = args.file_name or args.output
                if target_name:
                    # --file-name eksplisit: merge/timpa ke file yang sama
                    filename = target_name
                    path = os.path.join("data", f"{target_name}.json")
                    if os.path.exists(path):
                        try:
                            with open(path, encoding='utf-8') as f:
                                prev = json.load(f)
                            if isinstance(prev, list):
                                existing = {item_key(p) for p in prev}
                                all_data = prev + [d for d in all_data if item_key(d) not in existing]
                        except Exception:
                            pass
                else:
                    candidates = _glob.glob(os.path.join("data", f"{args.platform}_*.json"))
                    if candidates:
                        latest = max(candidates, key=os.path.getmtime)
                        try:
                            with open(latest, encoding='utf-8') as f:
                                prev = json.load(f)
                            if isinstance(prev, list):
                                existing = {item_key(p) for p in prev}
                                all_data = prev + [d for d in all_data if item_key(d) not in existing]
                        except Exception:
                            pass
                        filename = os.path.splitext(os.path.basename(latest))[0]
                    else:
                        filename = generate_filename("comments", args.platform)
            else:
                filename = args.file_name or args.output or generate_filename("comments", args.platform)
            exporter.export_csv(all_data, filename=f"{filename}.csv", platform=args.platform)
            exporter.export_json(all_data, filename=f"{filename}.json", platform=args.platform)
            print(f"[SUCCESS] Collected {len(all_data)} comments")
        else:
            print("[WARNING] No comments collected.")
        return

    print("=" * 60)
    print("SENTIMENT SCRAPER BOT")
    print("=" * 60)
    print(f"Keyword: {args.keyword}")
    print(f"Platform: {args.platform}")
    print(f"Max posts per platform: {args.max}")
    print(f"Include comments: {args.include_comments}")
    print(f"Headless: {args.headless}")
    if args.min_year:
        print(f"Min year: {args.min_year}")
    print("=" * 60)
    print()
    
    all_data = []
    exporter = Exporter()
    
    if args.platform in ['x', 'both']:
        print("[STARTING] X (Twitter) scraper...")
        try:
            x_scraper = XScraper(headless=args.headless, storage_state=args.storage_state, extension_dir=args.extension_dir, min_year=args.min_year)
            if args.comments_only:
                x_data = x_scraper.search_comments(args.keyword, args.max, args.max_posts)
            else:
                x_data = x_scraper.search_posts(args.keyword, args.max, args.include_comments)
            all_data.extend(x_data)
            print()
        except Exception as e:
            print(f"[ERROR] X scraper failed: {str(e)}")
            print()
    
    if args.platform in ['tiktok', 'both']:
        print("[STARTING] TikTok scraper...")
        try:
            tiktok_scraper = TikTokScraper(headless=args.headless, storage_state=args.storage_state, extension_dir=args.extension_dir, min_year=args.min_year)
            if args.comments_only:
                tiktok_data = tiktok_scraper.search_comments(args.keyword, args.max, args.max_posts)
            else:
                tiktok_data = tiktok_scraper.search_posts(args.keyword, args.max, args.include_comments)
            all_data.extend(tiktok_data)
            print()
        except Exception as e:
            print(f"[ERROR] TikTok scraper failed: {str(e)}")
            print()
    
    # Export results
    if all_data:
        print("=" * 60)
        print(f"[EXPORTING] Total {len(all_data)} posts collected")
        print("=" * 60)
        
        if args.resume:
            import json
            target_name = args.file_name or args.output
            if target_name:
                # --file-name eksplisit: continue ke file yang sama
                filename = target_name
                path = os.path.join("data", f"{target_name}.json")
                if os.path.exists(path):
                    try:
                        with open(path, encoding='utf-8') as f:
                            prev = json.load(f)
                        if isinstance(prev, list):
                            existing = {item_key(p) for p in prev}
                            all_data = prev + [d for d in all_data if item_key(d) not in existing]
                    except Exception:
                        pass
            else:
                candidates = _glob.glob(os.path.join("data", f"{args.platform}_*.json"))
                if candidates:
                    latest = max(candidates, key=os.path.getmtime)
                    try:
                        with open(latest, encoding='utf-8') as f:
                            prev = json.load(f)
                        if isinstance(prev, list):
                            existing = {item_key(p) for p in prev}
                            all_data = prev + [d for d in all_data if item_key(d) not in existing]
                    except Exception:
                        pass
                    filename = os.path.splitext(os.path.basename(latest))[0]
                else:
                    base_kw = f"{args.keyword}_comments" if args.comments_only else args.keyword
                    filename = generate_filename(base_kw, args.platform)
        else:
            base_kw = f"{args.keyword}_comments" if args.comments_only else args.keyword
            filename = args.file_name or args.output or generate_filename(base_kw, args.platform)
        exporter.export_csv(all_data, filename=f"{filename}.csv", platform=args.platform)
        exporter.export_json(all_data, filename=f"{filename}.json", platform=args.platform)
        
        print()
        print("=" * 60)
        print("SCRAPING COMPLETED!")
        print(f"Files saved in: data/ directory")
        print("=" * 60)
    else:
        print("[WARNING] No data collected. Try different keyword or check internet connection.")
    
if __name__ == "__main__":
    main()
