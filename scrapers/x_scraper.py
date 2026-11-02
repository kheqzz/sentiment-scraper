#!/usr/bin/env python3
"""
X (Twitter) Scraper for Sentiment Analysis Research
Focuses on public posts only
"""

import time
import random
from datetime import datetime
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.helpers import random_delay, clean_text, print_progress
from utils.exporter import Exporter

class XScraper:
    def __init__(self, headless=True, storage_state=None, extension_dir=None):
        self.headless = headless
        self.storage_state = storage_state
        self.extension_dir = extension_dir
        self.data = []
        
    def search_posts(self, keyword, max_posts=100, include_comments=False):
        """Search for posts on X based on keyword"""
        print(f"[X] Searching for: '{keyword}' (max {max_posts} posts)")
        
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
                    context_kwargs['storage_state'] = self.storage_state
                context = browser.new_context(**context_kwargs)
                page = context.new_page()
                page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                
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
                    tweets = soup.find_all('article', {'data-testid': 'tweet'})
                    
                    for tweet in tweets:
                        if posts_collected >= max_posts:
                            break
                            
                        try:
                            # Extract tweet text
                            text_elem = tweet.find('div', {'data-testid': 'tweetText'})
                            tweet_text = clean_text(text_elem.get_text()) if text_elem else ""
                            
                            if not tweet_text or len(tweet_text) < 10:
                                continue
                            
                            # Extract username
                            user_elem = tweet.find('div', {'data-testid': 'User-Name'})
                            username = clean_text(user_elem.get_text()) if user_elem else ""
                            
                            # Extract tweet permalink
                            link_elem = tweet.find('a', href=lambda h: isinstance(h, str) and '/status/' in h)
                            tweet_url = ('https://x.com' + link_elem['href']) if link_elem and link_elem['href'].startswith('/') else (link_elem['href'] if link_elem else f"https://x.com/search?q={keyword}")
                            
                            # Extract time
                            time_elem = tweet.find('time')
                            post_time = time_elem.get('datetime') if time_elem else ""
                            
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
                            for te in soup.find_all('div', {'data-testid': 'tweetText'}):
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
                try:
                    browser = p.chromium.launch(channel='chrome', headless=self.headless, args=launch_args)
                except Exception:
                    browser = p.chromium.launch(headless=self.headless, args=launch_args)
                context_kwargs = dict(
                    viewport={'width': 1280, 'height': 720},
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                )
                if self.storage_state and os.path.exists(self.storage_state):
                    context_kwargs['storage_state'] = self.storage_state
                context = browser.new_context(**context_kwargs)
                page = context.new_page()
                page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

                page.goto(tweet_url, timeout=60000)
                time.sleep(6)

                # capture original tweet text to skip it
                html0 = page.content()
                soup0 = BeautifulSoup(html0, 'html.parser')
                orig_text = ''
                first_art = soup0.find('article', {'data-testid': 'tweet'})
                if first_art:
                    te = first_art.find('div', {'data-testid': 'tweetText'})
                    orig_text = clean_text(te.get_text()) if te else ''

                seen = set()
                last_count = 0
                stall = 0
                while len(self.data) < max_comments and stall < 6:
                    html = page.content()
                    soup = BeautifulSoup(html, 'html.parser')
                    articles = soup.find_all('article', {'data-testid': 'tweet'})
                    for art in articles:
                        if len(self.data) >= max_comments:
                            break
                        te = art.find('div', {'data-testid': 'tweetText'})
                        text = clean_text(te.get_text()) if te else ''
                        if not text or text == orig_text or text in seen:
                            continue
                        seen.add(text)
                        user_elem = art.find('div', {'data-testid': 'User-Name'})
                        username = clean_text(user_elem.get_text()) if user_elem else ''
                        self.data.append({
                            'platform': 'x',
                            'post_url': tweet_url,
                            'username': username,
                            'text': text,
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

if __name__ == "__main__":
    scraper = XScraper(headless=False)
    data = scraper.search_posts("prabowo dicuekin", max_posts=20)
    exporter = Exporter()
    exporter.export_csv(data, platform="x")
