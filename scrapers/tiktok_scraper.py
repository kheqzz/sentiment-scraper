#!/usr/bin/env python3
"""
TikTok Scraper for Sentiment Analysis Research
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

class TikTokScraper:
    def __init__(self, headless=True):
        self.headless = headless
        self.data = []
        
    def search_posts(self, keyword, max_posts=100, include_comments=False):
        """Search for posts on TikTok based on keyword"""
        print(f"[TIKTOK] Searching for: '{keyword}' (max {max_posts} posts)")
        
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=self.headless,
                    args=['--no-sandbox', '--disable-dev-shm-usage']
                )
                context = browser.new_context(
                    viewport={'width': 1280, 'height': 720},
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                )
                page = context.new_page()
                
                # Search URL
                search_url = f"https://www.tiktok.com/search?q={keyword}&type=video"
                page.goto(search_url, timeout=60000)
                time.sleep(5)
                
                posts_collected = 0
                last_height = 0
                
                while posts_collected < max_posts:
                    # Scroll down
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(random.uniform(3, 5))
                    
                    # Extract posts
                    html = page.content()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Find video cards
                    videos = soup.find_all('div', {'data-e2e': 'search-card-video'})
                    
                    for video in videos:
                        if posts_collected >= max_posts:
                            break
                            
                        try:
                            # Extract caption/description
                            caption_elem = video.find('div', {'data-e2e': 'search-card-video-caption'})
                            caption_text = clean_text(caption_elem.get_text()) if caption_elem else ""
                            
                            if not caption_text or len(caption_text) < 5:
                                continue
                            
                            # Extract username
                            user_elem = video.find('span', {'data-e2e': 'search-card-video-username'})
                            username = clean_text(user_elem.get_text()) if user_elem else ""
                            
                            post_data = {
                                'platform': 'tiktok',
                                'username': username,
                                'text': caption_text,
                                'post_time': '',
                                'url': search_url,
                                'keyword': keyword,
                                'scraped_at': datetime.now().isoformat(),
                                'has_comments': include_comments
                            }
                            
                            # Check if already collected
                            if caption_text not in [p['text'] for p in self.data]:
                                self.data.append(post_data)
                                posts_collected += 1
                                print_progress(posts_collected, max_posts, 'tiktok')
                            
                        except Exception as e:
                            continue
                    
                    # Check if new content loaded
                    new_height = page.evaluate("document.body.scrollHeight")
                    if new_height == last_height:
                        print("[TIKTOK] No more content to load")
                        break
                    last_height = new_height
                    
                    if posts_collected >= max_posts:
                        break
                
                browser.close()
                
        except Exception as e:
            print(f"[TIKTOK] Error: {str(e)}")
            print("[TIKTOK] Note: TikTok may require login or have anti-scraping measures.")
        
        print(f"[TIKTOK] Collected {len(self.data)} posts")
        return self.data

if __name__ == "__main__":
    scraper = TikTokScraper(headless=False)
    data = scraper.search_posts("prabowo dicuekin", max_posts=20)
    exporter = Exporter()
    exporter.export_csv(data, platform="tiktok")
