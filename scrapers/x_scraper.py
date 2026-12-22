#!/usr/bin/env python3
"""
X (Twitter) Scraper for Sentiment Analysis Research
Focuses on public posts only
"""

import time
import random
import re
from urllib.parse import quote
from datetime import datetime
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.helpers import random_delay, clean_text, print_progress, meets_min_year
from utils.exporter import Exporter

class XScraper:
    # dipakai mode --comments-only (atribut class, init lama tidak diubah)
    stall_limit = 12

    # UA desktop asli: Chromium bawaan Playwright mengirim "HeadlessChrome",
    # dan X menolak request UA tersebut (halaman kosong / HTTP error).
    user_agent = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')

    def __init__(self, headless=True, storage_state=None, extension_dir=None, min_year=None):
        self.headless = headless
        self.storage_state = storage_state
        self.extension_dir = extension_dir
        self.min_year = min_year
        self.data = []

    def _launch_stealthy(self, p, launch_args=None):
        """Launch Chromium dengan opsi yang tidak langsung diblokir X.

        - Coba channel 'chrome' (Chrome asli), lalu 'chromium' (build full
          Playwright). Channel None memakai headless shell yang UA-nya
          "HeadlessChrome" dan ditolak X (halaman kosong / HTTP error),
          jadi hanya dipakai sebagai fallback terakhir.
        - Matikan flag AutomationControlled supaya client hints / feature
          detection tidak menandai browser sebagai headless.
        """
        args = list(launch_args or ['--no-sandbox', '--disable-dev-shm-usage'])
        if '--disable-blink-features=AutomationControlled' not in args:
            args.append('--disable-blink-features=AutomationControlled')
        for channel in ('chrome', 'chromium', None):
            try:
                if channel:
                    return p.chromium.launch(channel=channel, headless=self.headless, args=args)
                return p.chromium.launch(headless=self.headless, args=args)
            except Exception:
                continue
        raise RuntimeError("Tidak bisa launch Chromium/Chrome untuk X")

        
    def search_posts(self, keyword, max_posts=100, include_comments=False):
        """Search for posts on X based on keyword"""
        print(f"[X] Searching for: '{keyword}' (max {max_posts} posts)")        
        try:
            with sync_playwright() as p:
                launch_args = ['--no-sandbox', '--disable-dev-shm-usage']
                if (not self.headless) and self.extension_dir and os.path.isdir(self.extension_dir):
                    launch_args += [f"--disable-extensions-except={self.extension_dir}", f"--load-extension={self.extension_dir}"]
                    self.headless = False
                browser = self._launch_stealthy(p, launch_args)
                context_kwargs = dict(
                    viewport={'width': 1280, 'height': 720},
                    user_agent=self.user_agent,
                )
                if self.storage_state and os.path.exists(self.storage_state):
                    import json
                    with open(self.storage_state, 'r', encoding='utf-8') as f:
                        context_kwargs['storage_state'] = json.load(f)
                context = browser.new_context(**context_kwargs)
                context.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                )
                page = context.new_page()
                
                # Search URL
                search_url = f"https://x.com/search?q={keyword}&f=live"
                page.goto(search_url, timeout=60000)
                time.sleep(5)
                
                # Handle captcha / verification if present
                soup_check = BeautifulSoup(page.content(), 'html.parser')
                captcha_iframe = soup_check.find('iframe', src=lambda s: isinstance(s, str) and any(k in s for k in ['recaptcha', 'hcaptcha', 'turnstile', 'challenges.cloudflare', 'arkoselabs']))
                captcha_div = soup_check.find(attrs={'id': lambda x: isinstance(x, str) and 'captcha' in x.lower()})
                if captcha_iframe or captcha_div:
                    if self.headless:
                        print("[X] Captcha/verification detected in headless mode. Re-run with --no-headless to solve it manually.")
                    else:
                        print("[X] Captcha/verification detected. Solve it in the browser, then press Enter here...")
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
                    
                    # Find tweet articles
                    tweets = soup.find_all('article')
                    
                    for tweet in tweets:
                        if posts_collected >= max_posts:
                            break
                            
                        try:
                            # Extract tweet text
                            text_elem = tweet.find('div', {'data-testid': 'tweetText'}) or tweet.find('div', attrs={'lang': True})
                            tweet_text = clean_text(text_elem.get_text()) if text_elem else ""
                            
                            if not tweet_text or len(tweet_text) < 10:
                                continue
                            
                            # Extract username
                            user_elem = tweet.find('div', {'data-testid': 'User-Name'})
                            username = clean_text(user_elem.get_text()) if user_elem else ""
                            if not username:
                                for a_tag in tweet.find_all('a', href=True):
                                    h = a_tag['href']
                                    if h.startswith('/') and '/status/' not in h and h.count('/') == 1:
                                        label = clean_text(a_tag.get_text())
                                        if label.startswith('@'):
                                            username = label
                                            break
                            
                            # Extract tweet permalink
                            link_elem = None
                            for a_tag in tweet.find_all('a', href=True):
                                h = a_tag['href']
                                if '/status/' in h and not re.search(r'/(analytics|photo|video)', h):
                                    link_elem = a_tag
                                    break
                            tweet_url = ('https://x.com' + link_elem['href']) if link_elem and link_elem['href'].startswith('/') else (link_elem['href'] if link_elem else f"https://x.com/search?q={keyword}")
                            
                            # Extract time
                            time_elem = tweet.find('time')
                            if time_elem:
                                post_time = time_elem.get('datetime') or ""
                            elif link_elem:
                                post_time = clean_text(link_elem.get_text())
                            else:
                                post_time = ""
                            
                            post_data = {
                                'platform': 'x',
                                'username': username,
                                'text': tweet_text,
                                'post_time': post_time,
                                'url': tweet_url,
                                'keyword': keyword,
                                'scraped_at': datetime.now().isoformat(),
                                'has_comments': include_comments,
                                'comments': []
                            }
                            
                            # Filter: minimal tahun post (None = waktu tidak diketahui, lolos)
                            if self.min_year and not meets_min_year(post_data.get('post_time', ''), self.min_year):
                                continue

                            # Check if already collected
                            if tweet_text not in [p['text'] for p in self.data]:
                                self.data.append(post_data)
                                posts_collected += 1
                                print_progress(posts_collected, max_posts, 'x')
                            
                        except Exception as e:
                            continue
                    
                    # Check if new content loaded
                    new_height = page.evaluate("document.body.scrollHeight")
                    if new_height == last_height:
                        print("[X] No more content to load")
                        break
                    last_height = new_height
                    
                    if posts_collected >= max_posts:
                        break
                
                # Fetch comments if requested
                if include_comments:
                    print("[X] Fetching comments...")
                    for post in self.data:
                        try:
                            if not post['url'] or '/status/' not in post['url']:
                                continue
                            page.goto(post['url'], timeout=60000)
                            time.sleep(5)
                            for _ in range(3):
                                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                                time.sleep(2)
                            soup = BeautifulSoup(page.content(), 'html.parser')
                            comments = []
                            text_divs = soup.find_all('div', {'data-testid': 'tweetText'}) or soup.find_all('div', attrs={'lang': True})
                            for te in text_divs:
                                txt = clean_text(te.get_text())
                                if txt and txt != post['text'] and txt not in comments:
                                    comments.append(txt)
                            post['comments'] = comments[:30]
                            print_progress(self.data.index(post) + 1, len(self.data), 'x_comments')
                        except Exception:
                            post['comments'] = post.get('comments', [])
                
                browser.close()
                
        except Exception as e:
            print(f"[X] Error: {str(e)}")
            print("[X] Note: X may require login for some searches. This scraper tries public search.")
        
        print(f"[X] Collected {len(self.data)} posts")
        return self.data

    def scrape_comments(self, tweet_url, max_comments=100):
        """Scrape replies/comments of a single X tweet URL"""
        print(f"[X] Scraping comments for: {tweet_url} (max {max_comments})")
        self.data = []
        try:
            with sync_playwright() as p:
                launch_args = ['--no-sandbox', '--disable-dev-shm-usage']
                if (not self.headless) and self.extension_dir and os.path.isdir(self.extension_dir):
                    launch_args += [f"--disable-extensions-except={self.extension_dir}", f"--load-extension={self.extension_dir}"]
                    self.headless = False
                browser = self._launch_stealthy(p, launch_args)
                context_kwargs = dict(
                    viewport={'width': 1280, 'height': 720},
                    user_agent=self.user_agent,
                )
                if self.storage_state and os.path.exists(self.storage_state):
                    import json
                    with open(self.storage_state, 'r', encoding='utf-8') as f:
                        context_kwargs['storage_state'] = json.load(f)
                context = browser.new_context(**context_kwargs)
                context.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                )
                page = context.new_page()

                page.goto(tweet_url, timeout=60000)
                time.sleep(6)

                # capture original tweet text to skip it
                html0 = page.content()
                soup0 = BeautifulSoup(html0, 'html.parser')
                orig_text = ''
                first_art = soup0.find('article', {'data-testid': 'tweet'}) or soup0.find('article')
                if first_art:
                    te = first_art.find('div', {'data-testid': 'tweetText'}) or first_art.find('div', attrs={'lang': True})
                    orig_text = clean_text(te.get_text()) if te else ''

                seen = set()
                last_count = 0
                stall = 0
                while len(self.data) < max_comments and stall < 6:
                    html = page.content()
                    soup = BeautifulSoup(html, 'html.parser')
                    articles = soup.find_all('article')
                    for art in articles:
                        if len(self.data) >= max_comments:
                            break
                        te = art.find('div', {'data-testid': 'tweetText'}) or art.find('div', attrs={'lang': True})
                        text = clean_text(te.get_text()) if te else ''
                        if not text or text == orig_text:
                            continue
                        link_tag = None
                        for a_tag in art.find_all('a', href=True):
                            h = a_tag['href']
                            if '/status/' in h and not re.search(r'/(analytics|photo|video)', h):
                                link_tag = a_tag
                                break
                        m_id = re.search(r'/status/(\d+)', link_tag['href']) if link_tag else None
                        key = m_id.group(1) if m_id else ('text:' + text)
                        if key in seen:
                            continue
                        seen.add(key)
                        time_elem = art.find('time')
                        art_time = (time_elem.get('datetime') or
                                    (clean_text(link_tag.get_text()) if link_tag else '')) if time_elem or link_tag else ''
                        # Filter: minimal tahun komentar (None = tidak diketahui, lolos)
                        if self.min_year and not meets_min_year(art_time, self.min_year):
                            continue
                        user_elem = art.find('div', {'data-testid': 'User-Name'})
                        username = clean_text(user_elem.get_text()) if user_elem else ''
                        if not username and link_tag:
                            m_u = re.search(r'/([^/]+)/status/', link_tag['href'])
                            if m_u:
                                username = m_u.group(1)
                        self.data.append({
                            'platform': 'x',
                            'post_url': tweet_url,
                            'username': username,
                            'text': text,
                            'post_time': art_time,
                            'scraped_at': datetime.now().isoformat(),
                        })
                        print_progress(len(self.data), max_comments, 'x_comments')
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(2)
                    if len(self.data) == last_count:
                        stall += 1
                    else:
                        stall = 0
                    last_count = len(self.data)

                browser.close()
        except Exception as e:
            print(f"[X] Error: {str(e)}")
        print(f"[X] Collected {len(self.data)} comments")
        return self.data

    # ==================================================================
    # Mode komentar saja (--comments-only). Tambahan, tidak mengubah
    # method search_posts/scrape_comments di atas.
    # ==================================================================

    def _cc_launch(self, p):
        """Buka browser untuk mode comments-only."""
        launch_args = ['--no-sandbox', '--disable-dev-shm-usage']
        if (not self.headless) and self.extension_dir and os.path.isdir(self.extension_dir):
            launch_args += [f"--disable-extensions-except={self.extension_dir}",
                            f"--load-extension={self.extension_dir}"]
            self.headless = False
        browser = self._launch_stealthy(p, launch_args)
        kwargs = dict(viewport={'width': 1280, 'height': 720}, user_agent=self.user_agent)
        if self.storage_state and os.path.exists(self.storage_state):
            import json
            with open(self.storage_state, 'r', encoding='utf-8') as f:
                kwargs['storage_state'] = json.load(f)
        context = browser.new_context(**kwargs)
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        page = context.new_page()
        return browser, page

    def _cc_goto(self, page, url, retries=3):
        for attempt in range(retries):
            try:
                page.goto(url, timeout=60000, wait_until='domcontentloaded')
                return True
            except Exception:
                if attempt == retries - 1:
                    return False
                time.sleep(3)
        return False

    def _cc_load(self, page, url, tries=3):
        """Goto + tunggu render. X kadang mengembalikan halaman kosong,
        jadi coba ulang dengan jeda sebelum menyerah."""
        for attempt in range(tries):
            if self._cc_goto(page, url):
                time.sleep(random.uniform(4.5, 6.5))
                try:
                    arts = len(page.query_selector_all('article'))
                    body_len = len(page.inner_text('body', timeout=3000))
                except Exception:
                    arts, body_len = 0, 0
                if arts or body_len > 200:
                    return True
                print(f"[X] Halaman kosong, coba ulang ({attempt + 1}/{tries})...")
            time.sleep(random.uniform(5, 9))
        return False

    def _cc_captcha(self, page):
        """Deteksi captcha di mode comments-only."""
        try:
            soup_check = BeautifulSoup(page.content(), 'html.parser')
        except Exception:
            return
        hit_iframe = soup_check.find('iframe', src=lambda s: isinstance(s, str) and any(
            k in s for k in ['recaptcha', 'hcaptcha', 'turnstile', 'challenges.cloudflare', 'arkoselabs']))
        hit_div = soup_check.find(attrs={'id': lambda x: isinstance(x, str) and 'captcha' in x.lower()})
        if not (hit_iframe or hit_div):
            return
        if self.headless:
            print("[X] Captcha/verification detected in headless mode. Re-run with --no-headless to solve it manually.")
        else:
            print("[X] Captcha/verification detected. Solve it in the browser, then press Enter here...")
            input()
            time.sleep(3)

    @staticmethod
    def _cc_parse_count(raw):
        """'1.2K' / '12 rb' / '' -> int"""
        if not raw:
            return 0
        s = clean_text(str(raw)).lower().replace(',', '.')
        m = re.search(r'(\d+(?:\.\d+)?)\s*(rb|jt|k|m|b)?\b', s)
        if not m:
            return 0
        num = float(m.group(1))
        mult = {'k': 1_000, 'rb': 1_000, 'm': 1_000_000, 'jt': 1_000_000,
                'b': 1_000_000_000, 't': 1_000_000_000}.get(m.group(2) or '', 1)
        return int(num * mult)

    def _cc_extract(self, art):
        """Ambil satu tweet/reply dari <article> (Playwright element).

        X punya 2 varian DOM: dengan data-testid dan tanpa data-testid.
        Varian tanpa testid memakai div[lang] + anchor /status/ + aria-label.
        """
        try:
            text_elem = (art.query_selector('div[data-testid="tweetText"]')
                         or art.query_selector('div[lang]'))
            text = clean_text(text_elem.inner_text()) if text_elem else ''
            if not text:
                return None

            display_name, handle = '', ''
            name_elem = art.query_selector('div[data-testid="User-Name"]')
            if name_elem:
                raw = name_elem.inner_text()
                # handle dari anchor profil (paling akurat, tidak ikut angka waktu)
                for a in name_elem.query_selector_all('a[href^="/"]'):
                    href = a.get_attribute('href') or ''
                    if '/status/' in href:
                        continue
                    label = clean_text(a.inner_text() or '')
                    if label.startswith('@'):
                        handle = label[1:].strip()
                        break
                if not handle:
                    m = re.search(r'@(\w+)', raw)
                    handle = m.group(1) if m else ''
                display_name = clean_text(raw.split('\n')[0]) if raw else ''
            if not handle or not display_name:
                for a in art.query_selector_all('a[href^="/"]'):
                    href = a.get_attribute('href') or ''
                    if '/status/' in href or href.count('/') != 1:
                        continue
                    label = clean_text(a.inner_text() or '')
                    if label.startswith('@'):
                        if not handle:
                            handle = label[1:].strip()
                    elif label and not display_name:
                        display_name = label

            status_url, status_id, date_text = '', '', ''
            for a in art.query_selector_all('a[href*="/status/"]'):
                href = a.get_attribute('href') or ''
                if re.search(r'/(analytics|photo|video)', href):
                    continue
                m = re.search(r'/status/(\d+)', href)
                if not m:
                    continue
                status_id = m.group(1)
                status_url = href if href.startswith('http') else 'https://x.com' + href
                label = clean_text(a.inner_text() or '')
                if label:
                    date_text = label
                if a.query_selector('time'):
                    break
            if not handle and status_url:
                m = re.search(r'x\.com/([^/]+)/status/', status_url)
                if m:
                    handle = m.group(1)

            time_elem = art.query_selector('time')
            post_time = time_elem.get_attribute('datetime') if time_elem else date_text

            likes = 0
            labels = []
            like_btn = art.query_selector('[data-testid="like"]')
            if like_btn:
                labels.append(like_btn.get_attribute('aria-label') or like_btn.inner_text() or '')
            for el in art.query_selector_all('[aria-label]'):
                labels.append(el.get_attribute('aria-label') or '')
            for lb in labels:
                low = (lb or '').lower()
                m_like = re.search(r'([\d.,]+\s*(?:rb|jt|k|m|b)?)\s*(?:suka|menyukai|likes?|like)', low)
                if m_like:
                    val = self._cc_parse_count(m_like.group(1))
                    if val:
                        likes = val
                        break

            return {
                'id': status_id,
                'url': status_url,
                'handle': handle,
                'display_name': display_name,
                'text': text,
                'post_time': post_time or '',
                'likes': likes,
            }
        except Exception:
            return None

    @staticmethod
    def _cc_reply_count(art):
        """Jumlah reply; dukung DOM dengan dan tanpa data-testid."""
        try:
            btn = art.query_selector('[data-testid="reply"]')
            if btn:
                raw = btn.inner_text() or btn.get_attribute('aria-label') or ''
                val = XScraper._cc_parse_count(raw)
                if val:
                    return val
            for el in art.query_selector_all('[aria-label]'):
                label = el.get_attribute('aria-label') or ''
                low = label.lower()
                if 'balasan' in low or 'repl' in low:
                    m_r = re.search(r'([\d.,]+\s*(?:rb|jt|k|m|b)?)\s*(?:balasan|replies|reply)', low)
                    val = XScraper._cc_parse_count(m_r.group(1) if m_r else label)
                    if val:
                        return val
            group = art.query_selector('div[role="group"]')
            if group:
                raw = clean_text(group.inner_text() or '')
                first = raw.split('\n')[0] if raw else ''
                return XScraper._cc_parse_count(first)
        except Exception:
            pass
        return 0

    @staticmethod
    def _cc_show_more(page, max_clicks=2):
        """Klik tombol 'Show more replies' / 'Show additional replies'."""
        clicks = 0
        try:
            buttons = page.query_selector_all('div[role="button"], button')
        except Exception:
            return 0
        for b in buttons:
            if clicks >= max_clicks:
                break
            try:
                label = clean_text(b.inner_text() or '').lower()
            except Exception:
                continue
            if not label or len(label) > 90:
                continue
            if not any(h in label for h in ('repl', 'spam', 'offensive')):
                continue
            if not any(w in label for w in ('show', 'more', 'tampilkan', 'lihat')):
                continue
            try:
                b.scroll_into_view_if_needed(timeout=2000)
                b.click(timeout=2000)
                clicks += 1
                time.sleep(0.8)
            except Exception:
                pass
        return clicks

    @staticmethod
    def _cc_login_wall(page):
        try:
            body = page.inner_text('body', timeout=3000).lower()
        except Exception:
            return False
        return ('log in to' in body) or ('sign up' in body) or ('join x today' in body)

    def _cc_harvest(self, page, seed, seen, target, quiet=False):
        """Kumpulkan reply di halaman detail tweet sampai target global."""
        last_total = len(self.data)
        stall = 0
        scan_from = 0
        tail = 40  # rescan artikel terakhir tiap pass (jaga-jaga ada sisipan)
        while len(self.data) < target and stall < self.stall_limit:
            clicks = self._cc_show_more(page)
            arts = page.query_selector_all('article')
            total = len(arts)
            start = max(0, min(scan_from, total) - tail)
            for art in arts[start:]:
                if len(self.data) >= target:
                    break
                item = self._cc_extract(art)
                if not item:
                    continue
                if item['id'] and item['id'] == seed.get('id'):
                    continue
                if item['text'] == seed.get('text'):
                    continue
                # Filter: minimal tahun reply/komentar
                if self.min_year and not meets_min_year(item.get('post_time', ''), self.min_year):
                    continue
                key = item['id'] or ('text:' + item['text'])
                if key in seen:
                    continue
                seen.add(key)
                self.data.append({
                    'platform': 'x',
                    'keyword': seed.get('keyword', ''),
                    'post_url': seed.get('url', ''),
                    'post_username': seed.get('handle', ''),
                    'post_text': (seed.get('text') or '')[:280],
                    'reply_id': item['id'],
                    'reply_url': item['url'],
                    'username': item['handle'],
                    'display_name': item['display_name'],
                    'text': item['text'],
                    'reply_time': item['post_time'],
                    'likes': item['likes'],
                    'scraped_at': datetime.now().isoformat(),
                })
                if not quiet and len(self.data) % 10 == 0:
                    print_progress(len(self.data), target, 'x_comments')
            scan_from = total

            page.evaluate("window.scrollBy(0, window.innerHeight * 1.2)")
            time.sleep(random.uniform(1.2, 2.2))
            if len(self.data) == last_total and not clicks:
                stall += 1
            else:
                stall = 0
            last_total = len(self.data)

    def _cc_search_seeds(self, page, keyword, limit, tab='top'):
        """Cari post sumber dari keyword, sekaligus baca jumlah reply-nya."""
        seeds = {}
        # tab 'top' = hasil populer (reply banyak), 'live' = postingan terbaru
        search_url = f"https://x.com/search?q={quote(keyword)}&f={tab}"
        if not self._cc_load(page, search_url):
            print("[X] Gagal membuka halaman search (halaman kosong / diblokir)")
            return []
        self._cc_captcha(page)

        last = 0
        stall = 0
        while len(seeds) < limit and stall < 8:
            for art in page.query_selector_all('article'):
                if len(seeds) >= limit:
                    break
                item = self._cc_extract(art)
                if not item or not item['id'] or item['id'] in seeds:
                    continue
                # Filter: minimal tahun post sumber
                if self.min_year and not meets_min_year(item.get('post_time', ''), self.min_year):
                    continue
                item['reply_count'] = self._cc_reply_count(art)
                seeds[item['id']] = item
            page.evaluate("window.scrollBy(0, window.innerHeight * 1.2)")
            time.sleep(random.uniform(1.5, 2.5))
            if len(seeds) == last:
                stall += 1
            else:
                stall = 0
            last = len(seeds)
        return list(seeds.values())

    def search_comments(self, keyword, max_comments=1000, max_posts=20, sort_by_replies=True):
        """Mode komentar saja: cari post dari keyword, lalu panen reply-nya.

        Target `max_comments` adalah jumlah KOMENTAR (bukan jumlah post).
        Satu thread viral bisa menghasilkan ratusan komentar, jadi target
        1000-3000 tetap realistis walau post sumbernya sedikit.
        """
        print(f"[X] Comments-only: '{keyword}' (target {max_comments} komentar, max {max_posts} post sumber)")
        self.data = []
        try:
            with sync_playwright() as p:
                browser, page = self._cc_launch(p)

                seeds = self._cc_search_seeds(page, keyword, max_posts, 'top')
                if not seeds:
                    print("[X] Tab Populer kosong, coba Tab Terbaru...")
                    seeds = self._cc_search_seeds(page, keyword, max_posts, 'live')
                if not seeds:
                    print("[X] Tidak ada post sumber yang ditemukan.")
                    print("[X] Kemungkinan X sedang membatasi (rate limit) atau session kadaluarsa.")
                    print("[X] Tunggu 10-15 menit, lalu coba lagi dengan --storage-state x_session.json")
                    browser.close()
                    return self.data

                for s in seeds:
                    s['keyword'] = keyword
                if sort_by_replies and any(s['reply_count'] > 0 for s in seeds):
                    seeds.sort(key=lambda s: s['reply_count'], reverse=True)

                est = sum(s['reply_count'] for s in seeds)
                print(f"[X] {len(seeds)} post sumber, estimasi reply: {est}")

                seen = set()
                for idx, seed in enumerate(seeds, 1):
                    if len(self.data) >= max_comments:
                        break
                    print(f"[X] Post {idx}/{len(seeds)}: {seed['url']} (reply~{seed['reply_count']})")
                    if not self._cc_load(page, seed['url']):
                        print("[X]   Gagal memuat halaman tweet, lanjut post berikutnya")
                        continue
                    self._cc_captcha(page)
                    before = len(self.data)
                    self._cc_harvest(page, seed, seen, max_comments)
                    gained = len(self.data) - before
                    print(f"[X]   +{gained} komentar (total {len(self.data)}/{max_comments})")
                    if gained == 0 and self._cc_login_wall(page):
                        print("[X] Butuh login untuk memuat reply. Jalankan dengan --storage-state x_session.json")

                browser.close()
        except Exception as e:
            print(f"[X] Error: {str(e)}")
        print(f"[X] Collected {len(self.data)} comments")
        return self.data


if __name__ == "__main__":
    scraper = XScraper(headless=False)
    data = scraper.search_posts("prabowo dicuekin", max_posts=20)
    exporter = Exporter()
    exporter.export_csv(data, platform="x")
