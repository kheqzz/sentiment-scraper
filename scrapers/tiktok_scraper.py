#!/usr/bin/env python3
"""
TikTok Scraper for Sentiment Analysis Research
Focuses on public posts only
"""

import time
import random
import re
from datetime import datetime
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.helpers import random_delay, clean_text, print_progress, meets_min_year
from utils.exporter import Exporter

class TikTokScraper:
    def __init__(self, headless=True, storage_state=None, extension_dir=None, min_year=None):
        self.headless = headless
        self.storage_state = storage_state
        self.extension_dir = extension_dir
        self.min_year = min_year
        self.data = []
        
    def search_posts(self, keyword, max_posts=100, include_comments=False):
        """Search for posts on TikTok based on keyword"""
        print(f"[TIKTOK] Searching for: '{keyword}' (max {max_posts} posts)")
        
        try:
            with sync_playwright() as p:
                launch_args = ['--no-sandbox', '--disable-dev-shm-usage']
                if (not self.headless) and self.extension_dir and os.path.isdir(self.extension_dir):
                    launch_args += [f"--disable-extensions-except={self.extension_dir}", f"--load-extension={self.extension_dir}"]
                    self.headless = False
                try:
                    browser = p.chromium.launch(channel='chrome', headless=self.headless, args=launch_args)
                except Exception:
                    browser = p.chromium.launch(headless=self.headless, args=launch_args)
                context_kwargs = dict(
                    viewport={'width': 1280, 'height': 720},
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                )
                if self.storage_state and os.path.exists(self.storage_state):
                    import json
                    with open(self.storage_state, 'r', encoding='utf-8') as f:
                        context_kwargs['storage_state'] = json.load(f)
                context = browser.new_context(**context_kwargs)
                page = context.new_page()
                page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                
                # Search URL
                search_url = f"https://www.tiktok.com/search?q={keyword}&type=video"
                page.goto(search_url, timeout=60000)
                time.sleep(5)
                
                # Handle captcha / verification if present
                soup_check = BeautifulSoup(page.content(), 'html.parser')
                captcha_iframe = soup_check.find('iframe', src=lambda s: isinstance(s, str) and any(k in s for k in ['recaptcha', 'hcaptcha', 'turnstile', 'challenges.cloudflare', 'arkoselabs']))
                captcha_div = soup_check.find(attrs={'id': lambda x: isinstance(x, str) and 'captcha' in x.lower()})
                if captcha_iframe or captcha_div:
                    if self.headless:
                        print("[TIKTOK] Captcha/verification detected in headless mode. Re-run with --no-headless to solve it manually.")
                    else:
                        print("[TIKTOK] Captcha/verification detected. Solve it in the browser, then press Enter here...")
                        input()
                        time.sleep(3)
                
                posts_collected = 0
                last_height = 0
                
                while posts_collected < max_posts:
                    # Scroll down
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(random.uniform(3, 5))
                    
                    # Extract posts
                    html = page.content()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Find video links
                    links = soup.find_all('a', href=re.compile(r'/video/\d+'))
                    seen_urls = {p['url'] for p in self.data}
                    
                    for a in links:
                        if posts_collected >= max_posts:
                            break
                        href = a['href']
                        if not href.startswith('http'):
                            href = 'https://www.tiktok.com' + href
                        if href in seen_urls:
                            continue
                        
                        try:
                            # username from url
                            m = re.search(r'tiktok.com/@([^/]+)/video', href)
                            username = m.group(1) if m else ""
                            
                            # caption from img alt
                            img = a.find('img')
                            caption_text = clean_text(img.get('alt', '')) if img else ""
                            # strip trailing "created by ..." noise
                            if ' created by ' in caption_text:
                                caption_text = caption_text.split(' created by ')[0].strip()
                            
                            if not caption_text or len(caption_text) < 5:
                                continue
                            
                            post_data = {
                                'platform': 'tiktok',
                                'username': username,
                                'text': caption_text,
                                'post_time': '',
                                'url': href,
                                'keyword': keyword,
                                'scraped_at': datetime.now().isoformat(),
                                'has_comments': include_comments,
                                'comments': []
                            }
                            
                            self.data.append(post_data)
                            seen_urls.add(href)
                            posts_collected += 1
                            print_progress(posts_collected, max_posts, 'tiktok')
                            
                        except Exception:
                            continue
                    
                    # Check if new content loaded
                    new_height = page.evaluate("document.body.scrollHeight")
                    if new_height == last_height:
                        print("[TIKTOK] No more content to load")
                        break
                    last_height = new_height
                    
                    if posts_collected >= max_posts:
                        break
                
                # Fetch comments if requested (via API)
                if include_comments:
                    print("[TIKTOK] Fetching comments...")
                    import requests
                    for post in self.data:
                        try:
                            m = re.search(r'/video/(\d+)', post.get('url', ''))
                            if not m:
                                post['comments'] = []
                                continue
                            aweme_id = m.group(1)
                            comments = []
                            cursor = 0
                            seen = set()
                            while len(comments) < 20:
                                r = requests.get(f"https://www.tiktok.com/api/comment/list/?aid=1988&aweme_id={aweme_id}&count=20&cursor={cursor}", headers={'User-Agent':'Mozilla/5.0','Referer':'https://www.tiktok.com/'}, timeout=20)
                                d = r.json()
                                for c in (d.get('comments') or []):
                                    t = clean_text(c.get('text', ''))
                                    if t and t not in seen:
                                        seen.add(t)
                                        comments.append(t)
                                cursor = d.get('cursor', cursor)
                                if not d.get('has_more'):
                                    break
                            post['comments'] = comments
                        except Exception:
                            post['comments'] = post.get('comments', [])
                
                browser.close()
                
        except Exception as e:
            print(f"[TIKTOK] Error: {str(e)}")
            print("[TIKTOK] Note: TikTok may require login or have anti-scraping measures.")
        
        print(f"[TIKTOK] Collected {len(self.data)} posts")
        return self.data

    def scrape_comments(self, video_url, max_comments=100, start_cursor=0):
        """Scrape comments of a single TikTok video URL via TikTok API"""
        print(f"[TIKTOK] Scraping comments for: {video_url} (max {max_comments})")
        self.data = []
        self.last_cursor = start_cursor
        self.has_more = True
        import re, requests
        m = re.search(r'/video/(\d+)', video_url)
        if not m:
            print("[TIKTOK] Could not extract video id from URL")
            return self.data
        aweme_id = m.group(1)
        cursor = start_cursor
        seen = set()
        try:
            while len(self.data) < max_comments and self.has_more:
                url = f"https://www.tiktok.com/api/comment/list/?aid=1988&aweme_id={aweme_id}&count=30&cursor={cursor}"
                r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.tiktok.com/'}, timeout=30)
                d = r.json()
                comments = d.get('comments') or []
                if not comments:
                    break
                for c in comments:
                    if len(self.data) >= max_comments:
                        break
                    text = clean_text(c.get('text', ''))
                    if not text or text in seen:
                        continue
                    # Filter: minimal tahun komentar (epoch dari API TikTok)
                    if self.min_year and not meets_min_year(c.get('create_time'), self.min_year):
                        continue
                    seen.add(text)
                    user = c.get('user') or {}
                    username = user.get('unique_id') or user.get('nickname') or ''
                    self.data.append({
                        'platform': 'tiktok',
                        'video_url': video_url,
                        'username': username,
                        'text': text,
                        'likes': c.get('digg_count', 0),
                        'scraped_at': datetime.now().isoformat(),
                    })
                    print_progress(len(self.data), max_comments, 'tiktok_comments')
                cursor = d.get('cursor', cursor)
                self.last_cursor = cursor
                self.has_more = bool(d.get('has_more'))
                if not d.get('has_more'):
                    break
                if not comments:
                    break
        except Exception as e:
            print(f"[TIKTOK] Error: {str(e)}")
        print(f"[TIKTOK] Collected {len(self.data)} comments")
        return self.data

    # ==================================================================
    # Mode komentar saja (--comments-only). Tambahan, tidak mengubah
    # method search_posts/scrape_comments di atas.
    # ==================================================================

    def _cc_fetch_video_comments(self, video_url, max_comments, seen, keyword=''):
        """Ambil komentar satu video lewat API, dedupe berdasarkan cid."""
        import requests
        m = re.search(r'/video/(\d+)', video_url)
        if not m:
            return 0
        aweme_id = m.group(1)
        cursor = 0
        added = 0
        has_more = True
        while len(self.data) < max_comments and has_more:
            url = (f"https://www.tiktok.com/api/comment/list/?aid=1988&aweme_id={aweme_id}"
                   f"&count=30&cursor={cursor}")
            try:
                r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0',
                                               'Referer': 'https://www.tiktok.com/'}, timeout=30)
                d = r.json()
            except Exception as e:
                print(f"[TIKTOK] Error: {str(e)}")
                break
            comments = d.get('comments') or []
            if not comments:
                break
            for c in comments:
                if len(self.data) >= max_comments:
                    break
                text = clean_text(c.get('text', ''))
                if not text:
                    continue
                cid = str(c.get('cid') or '')
                key = cid or ('text:' + text)
                if key in seen:
                    continue
                seen.add(key)
                user = c.get('user') or {}
                created = c.get('create_time')
                # Filter: minimal tahun komentar (epoch dari API TikTok)
                if self.min_year and not meets_min_year(created, self.min_year):
                    continue
                self.data.append({
                    'platform': 'tiktok',
                    'keyword': keyword,
                    'video_url': video_url,
                    'comment_id': cid,
                    'username': user.get('unique_id') or user.get('nickname') or '',
                    'nickname': user.get('nickname') or '',
                    'text': text,
                    'likes': c.get('digg_count', 0),
                    'reply_count': c.get('reply_comment_total', 0),
                    'comment_time': (datetime.fromtimestamp(created).isoformat() if created else ''),
                    'scraped_at': datetime.now().isoformat(),
                })
                added += 1
            cursor = d.get('cursor', cursor)
            has_more = bool(d.get('has_more'))
        return added

    def search_comments(self, keyword, max_comments=1000, max_posts=20):
        """Mode komentar saja: cari video dari keyword, lalu panen komentarnya.

        Target `max_comments` adalah jumlah KOMENTAR (bukan jumlah video).
        """
        print(f"[TIKTOK] Comments-only: '{keyword}' (target {max_comments} komentar, max {max_posts} video)")
        self.data = []

        seeds = self.search_posts(keyword, max_posts, include_comments=False)
        seed_list = [dict(s) for s in seeds]
        self.data = []
        if not seed_list:
            print("[TIKTOK] Tidak ada video sumber yang ditemukan.")
            return self.data

        seen = set()
        for idx, seed in enumerate(seed_list, 1):
            if len(self.data) >= max_comments:
                break
            print(f"[TIKTOK] Video {idx}/{len(seed_list)}: {seed.get('url', '')}")
            before = len(self.data)
            self._cc_fetch_video_comments(seed.get('url', ''), max_comments, seen, keyword)
            print(f"[TIKTOK]   +{len(self.data) - before} komentar (total {len(self.data)}/{max_comments})")

        print(f"[TIKTOK] Collected {len(self.data)} comments")
        return self.data


if __name__ == "__main__":
    scraper = TikTokScraper(headless=False)
    data = scraper.search_posts("prabowo dicuekin", max_posts=20)
    exporter = Exporter()
    exporter.export_csv(data, platform="tiktok")