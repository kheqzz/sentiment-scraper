#!/usr/bin/env python3
"""
Main CLI for Sentiment Scraper Bot
"""

import argparse
import sys
import os
from pathlib import Path

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scrapers.x_scraper import XScraper
from scrapers.tiktok_scraper import TikTokScraper
from utils.exporter import Exporter
from utils.helpers import generate_filename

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
        '''
    )
    
    parser.add_argument('--keyword', '-k', required=True, help='Keyword or theme to search for')
    parser.add_argument('--platform', '-p', choices=['x', 'tiktok', 'both'], default='both', help='Platform to scrape (default: both)')
    parser.add_argument('--max', '-m', type=int, default=100, help='Maximum number of posts per platform (default: 100)')
    parser.add_argument('--include-comments', action='store_true', help='Include comments (experimental)')
    parser.add_argument('--headless', action='store_true', default=True, help='Run in headless mode (default: True)')
    parser.add_argument('--no-headless', dest='headless', action='store_false', help='Run with browser visible')
    parser.add_argument('--output', '-o', help='Custom output filename')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("SENTIMENT SCRAPER BOT")
    print("=" * 60)
    print(f"Keyword: {args.keyword}")
    print(f"Platform: {args.platform}")
    print(f"Max posts per platform: {args.max}")
    print(f"Include comments: {args.include_comments}")
    print(f"Headless: {args.headless}")
    print("=" * 60)
    print()
    
    all_data = []
    exporter = Exporter()
    
    if args.platform in ['x', 'both']:
        print("[STARTING] X (Twitter) scraper...")
        try:
            x_scraper = XScraper(headless=args.headless)
            x_data = x_scraper.search_posts(args.keyword, args.max, args.include_comments)
            all_data.extend(x_data)
            print()
        except Exception as e:
            print(f"[ERROR] X scraper failed: {str(e)}")
            print()
    
    if args.platform in ['tiktok', 'both']:
        print("[STARTING] TikTok scraper...")
        try:
            tiktok_scraper = TikTokScraper(headless=args.headless)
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
        
        filename = args.output or generate_filename(args.keyword, args.platform)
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
